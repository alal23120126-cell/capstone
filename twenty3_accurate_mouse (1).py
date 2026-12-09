"""Twenty3: desktop hand mouse with stabilized gestures (Windows, Python 3.11).

Gestures: point to move; thumb-index pinch = left click; thumb-middle
pinch = right click; V sign + hand travel = scroll up/down.
Keys in webcam preview: P pause/resume, T move-test, U/D scroll-test, Q quit.
"""

import math
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import pyautogui

# ------------------------- EASY ADJUSTMENTS --------------------------
CAMERA_INDEX = 0
CURSOR_SPEED = 1.0               # 1.0 = full camera maps to whole screen
CAMERA_MARGIN = 0.08             # 0.04 for a wider active camera area
CURSOR_FILTER = 0.55             # 0.3 smoother; 0.8 more responsive
CURSOR_DEADZONE_PX = 2           # Ignore tiny screen jitter
PINCH_CLOSE = 0.30               # Distances relative to palm width
PINCH_OPEN = 0.47                # Must be larger than PINCH_CLOSE
PINCH_CONFIRM_FRAMES = 2
CLICK_COOLDOWN = 0.30
SCROLL_CONFIRM_FRAMES = 5
SCROLL_RELEASE_FRAMES = 5
SCROLL_PIXELS_PER_NOTCH = 16     # Lower means faster scrolling
SCROLL_MAX_NOTCHES = 4
SCROLL_DEADZONE_PX = 1.0
SCROLL_EXIT_COOLDOWN = 0.30
# ---------------------------------------------------------------------

MODEL = Path(__file__).with_name("hand_landmarker.task")
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
)
CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)
)


def dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def clamp(n, low, high):
    return min(high, max(low, n))


def joint_angle(a, b, c):
    """Angle at b, in degrees; 180 = straight."""
    ax, ay = a.x - b.x, a.y - b.y
    cx, cy = c.x - b.x, c.y - b.y
    denom = math.hypot(ax, ay) * math.hypot(cx, cy)
    if denom < 1e-8:
        return 0.0
    cosine = clamp((ax * cx + ay * cy) / denom, -1.0, 1.0)
    return math.degrees(math.acos(cosine))


def straight(h, mcp, pip, tip):
    return joint_angle(h[mcp], h[pip], h[tip]) >= 157


def curled(h, mcp, pip, tip):
    return joint_angle(h[mcp], h[pip], h[tip]) <= 140


def draw_text(frame, msg, row, color=(255, 255, 255)):
    cv2.putText(frame, msg, (12, 28 + row * 27),
                cv2.FONT_HERSHEY_SIMPLEX, 0.54, color, 2, cv2.LINE_AA)


def open_camera():
    for index in dict.fromkeys((CAMERA_INDEX, 0, 1, 2)):
        for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
            cam = cv2.VideoCapture(index, backend)
            if cam.isOpened():
                for _ in range(12):
                    ok, frame = cam.read()
                    if ok and frame is not None and frame.size:
                        print(f"Camera working: #{index}, backend={backend}")
                        return cam
            cam.release()
    raise RuntimeError("Cannot read webcam. Close Camera/Zoom, then retry.")


def main():
    if not MODEL.is_file() or MODEL.stat().st_size < 100_000:
        print("Downloading MediaPipe hand_landmarker.task ...")
        try:
            urllib.request.urlretrieve(MODEL_URL, str(MODEL))
        except Exception as exc:
            raise RuntimeError("Save hand_landmarker.task beside this script.") from exc

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0
    screen_w, screen_h = pyautogui.size()
    mx, my = map(float, pyautogui.position())
    cam = open_camera()
    opts = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    # Separate state for click, scrolling, and cursor.
    pinch_mode = None
    pinch_candidate = None
    pinch_frames = 0
    last_click = -100.0
    scroll_ready = 0
    scroll_lost = 0
    scrolling = False
    scroll_y = None
    scroll_remainder = 0.0
    scroll_exited_at = -100.0
    last_action, last_action_at = "", -100.0
    paused = False
    last_stamp = -1
    start = time.monotonic()
    last_frame_time = start
    bad_frames = 0

    print(f"TWENTY3 | Windows primary monitor: {screen_w}x{screen_h}")
    print("Point = move | Thumb+index = left | Thumb+middle = right")
    print("V sign = scroll up/down | P = pause | T = move test | U/D = scroll test | Q = quit")

    try:
        with mp.tasks.vision.HandLandmarker.create_from_options(opts) as detector:
            while True:
                ok, frame = cam.read()
                if not ok or frame is None:
                    bad_frames += 1
                    if bad_frames > 20:
                        print("Camera stopped sending video frames.")
                        break
                    continue
                bad_frames = 0
                frame = cv2.flip(frame, 1)
                h_px, w_px = frame.shape[:2]
                now = time.monotonic()
                fps = 1.0 / max(now - last_frame_time, 1e-6)
                last_frame_time = now
                image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                )
                stamp = max(int((now - start) * 1000), last_stamp + 1)
                last_stamp = stamp
                detected = detector.detect_for_video(image, stamp)
                status = "SHOW YOUR HAND"
                detail = ""

                if detected.hand_landmarks:
                    hand = detected.hand_landmarks[0]
                    pts = [(int(p.x * w_px), int(p.y * h_px)) for p in hand]
                    for a, b in CONNECTIONS:
                        cv2.line(frame, pts[a], pts[b], (40, 190, 90), 2)
                    for pt in pts:
                        cv2.circle(frame, pt, 3, (0, 80, 240), -1)

                    palm = max(dist(hand[5], hand[17]), 0.001)
                    ldist = dist(hand[4], hand[8]) / palm
                    rdist = dist(hand[4], hand[12]) / palm
                    index_up = straight(hand, 5, 6, 8)
                    middle_up = straight(hand, 9, 10, 12)
                    ring_down = curled(hand, 13, 14, 16)
                    pinky_down = curled(hand, 17, 18, 20)

                    # The V sign cannot pinch either finger.
                    v_pose = (index_up and middle_up and ring_down and pinky_down
                              and ldist > PINCH_OPEN and rdist > PINCH_OPEN)
                    detail = (f"L:{ldist:.2f} R:{rdist:.2f} "
                              f"V:{'YES' if v_pose else 'NO'}")

                    if v_pose:
                        scroll_ready += 1
                        scroll_lost = 0
                    else:
                        scroll_ready = 0
                        scroll_lost += 1

                    if not scrolling and scroll_ready >= SCROLL_CONFIRM_FRAMES:
                        scrolling = True
                        scroll_y = None
                        scroll_remainder = 0.0
                        pinch_mode = None
                        pinch_candidate = None
                        pinch_frames = 0

                    if scrolling and scroll_lost >= SCROLL_RELEASE_FRAMES:
                        scrolling = False
                        scroll_y = None
                        scroll_remainder = 0.0
                        scroll_exited_at = now
                        pinch_mode = None
                        pinch_candidate = None
                        pinch_frames = 0
                        mx, my = map(float, pyautogui.position())

                    if paused:
                        status = "PAUSED (P TO RESUME)"
                        pinch_mode = None
                        pinch_candidate = None
                        pinch_frames = 0
                        scroll_y = None
                    elif scrolling:
                        status = "SCROLL MODE - MOVE HAND UP/DOWN"
                        pinch_mode = None
                        pinch_candidate = None
                        pinch_frames = 0
                        if v_pose:
                            current_y = sum(hand[i].y for i in (5, 9, 13, 17)) * h_px / 4
                            if scroll_y is not None:
                                change = current_y - scroll_y
                                if SCROLL_DEADZONE_PX < abs(change) < 100:
                                    scroll_remainder -= change
                                steps = math.trunc(scroll_remainder / SCROLL_PIXELS_PER_NOTCH)
                                steps = int(clamp(steps, -SCROLL_MAX_NOTCHES, SCROLL_MAX_NOTCHES))
                                if steps:
                                    pyautogui.scroll(steps)
                                    scroll_remainder -= steps * SCROLL_PIXELS_PER_NOTCH
                                    last_action = "SCROLL UP" if steps > 0 else "SCROLL DOWN"
                                    last_action_at = now
                            scroll_y = current_y
                        else:
                            scroll_y = None
                    elif v_pose:
                        status = "V SIGN READY - HOLD STILL"
                        pinch_mode = None
                        pinch_candidate = None
                        pinch_frames = 0
                    elif now - scroll_exited_at < SCROLL_EXIT_COOLDOWN:
                        status = "SCROLL RELEASE - WAIT"
                    else:
                        # Pinch arbitration: choose the closer pinch, and wait
                        # a couple of frames before clicking. Do not repeat until release.
                        if pinch_mode == "left" and ldist >= PINCH_OPEN:
                            pinch_mode = None
                        elif pinch_mode == "right" and rdist >= PINCH_OPEN:
                            pinch_mode = None
                        if pinch_mode is None:
                            candidate = None
                            if ldist <= PINCH_CLOSE and ldist < rdist * 0.8:
                                candidate = "left"
                            elif rdist <= PINCH_CLOSE and rdist < ldist * 0.8:
                                candidate = "right"
                            if candidate == pinch_candidate and candidate is not None:
                                pinch_frames += 1
                            else:
                                pinch_candidate = candidate
                                pinch_frames = 1 if candidate else 0
                            if (candidate and pinch_frames >= PINCH_CONFIRM_FRAMES
                                    and now - last_click > CLICK_COOLDOWN):
                                if candidate == "left":
                                    pyautogui.click()
                                    last_action = "LEFT CLICK"
                                else:
                                    pyautogui.rightClick()
                                    last_action = "RIGHT CLICK"
                                pinch_mode = candidate
                                last_click = now
                                last_action_at = now
                                print(last_action)
                        else:
                            pinch_candidate = None
                            pinch_frames = 0

                        if pinch_mode:
                            status = f"{pinch_mode.upper()} PINCH - RELEASE"
                        elif pinch_candidate:
                            status = f"{pinch_candidate.upper()} PINCH READY"
                        else:
                            # Index fingertip moves real Windows cursor.
                            raw_x = clamp((hand[8].x - CAMERA_MARGIN) /
                                          (1 - 2 * CAMERA_MARGIN), 0, 1)
                            raw_y = clamp((hand[8].y - CAMERA_MARGIN) /
                                          (1 - 2 * CAMERA_MARGIN), 0, 1)
                            tx = raw_x * (screen_w - 1) * CURSOR_SPEED
                            ty = raw_y * (screen_h - 1) * CURSOR_SPEED
                            tx = clamp(tx, 1, screen_w - 2)
                            ty = clamp(ty, 1, screen_h - 2)
                            # Faster on large movements, smoother on small movements.
                            movement = math.hypot(tx - mx, ty - my)
                            alpha = clamp(CURSOR_FILTER + movement / 1600, 0.20, 0.95)
                            mx += alpha * (tx - mx)
                            my += alpha * (ty - my)
                            cx, cy = pyautogui.position()
                            if math.hypot(mx - cx, my - cy) >= CURSOR_DEADZONE_PX:
                                pyautogui.moveTo(round(mx), round(my))
                            status = "MOVING REAL WINDOWS CURSOR"
                else:
                    pinch_mode = None
                    pinch_candidate = None
                    pinch_frames = 0
                    scroll_ready = 0
                    scroll_lost = 0
                    scrolling = False
                    scroll_y = None
                    scroll_remainder = 0.0
                    mx, my = map(float, pyautogui.position())

                draw_text(frame, status, 0, (60, 250, 100))
                if detail:
                    draw_text(frame, detail, 1)
                if last_action and now - last_action_at < 1.2:
                    draw_text(frame, last_action, 2, (0, 230, 255))
                elapsed = int(now - start)
                draw_text(frame, f"FPS:{fps:.0f}  TIME:{elapsed//60:02d}:{elapsed%60:02d}", 3)
                draw_text(frame, "P=PAUSE T=MOUSE U/D=SCROLL Q=QUIT", 4)
                draw_text(frame, f"WINDOWS PRIMARY SCREEN: {screen_w} x {screen_h}", 5)
                cv2.imshow("Twenty3 - Accurate Desktop Mouse", frame)

                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                if key == ord('p'):
                    paused = not paused
                    print("PAUSED" if paused else "RESUMED")
                if key == ord('t'):
                    pyautogui.moveTo(screen_w // 2, screen_h // 2, duration=0.25)
                    mx, my = map(float, pyautogui.position())
                    print("MOUSE TEST:", pyautogui.position())
                if key == ord('u'):
                    pyautogui.scroll(4)
                    print("SCROLL TEST: UP")
                if key == ord('d'):
                    pyautogui.scroll(-4)
                    print("SCROLL TEST: DOWN")

    except pyautogui.FailSafeException:
        print("Safety stop: pointer touched the top-left corner.")
    except KeyboardInterrupt:
        print("Stopped using Ctrl+C.")
    finally:
        cam.release()
        cv2.destroyAllWindows()
        print("Twenty3 stopped.")


if __name__ == "__main__":
    main()
