"""Virtual Controller - EXTRA SMOOTH Edition."""

import math
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import pyautogui

from Virtual_Controller_Auto_Keyboard import VirtualKeyboard


# ==========================================
# 1. EXTRA SMOOTH SETTINGS
# ==========================================

# Smaller values = smoother but slower.
CURSOR_SLOW_ALPHA = 0.16

# Faster movement for large hand motions.
CURSOR_FAST_ALPHA = 0.65

# Distance where maximum speed is reached.
CURSOR_FAST_DISTANCE = 150

# Ignore tiny cursor movements.
CURSOR_DEADZONE_PX = 3.5

# Reduce hand tracking jitter.
FINGER_SMOOTH_ALPHA = 0.38

# Camera movement area.
CAMERA_MARGIN = 0.08

# Pinch sensitivity.
PINCH_START = 0.30
PINCH_RELEASE = 0.45

# Smooth scrolling.
SCROLL_PIXELS_PER_STEP = 17
SCROLL_CONFIRM_FRAMES = 5
SCROLL_DEADZONE = 1.6


# ==========================================
# 2. MEDIAPIPE HAND MODEL
# ==========================================

MODEL = Path(__file__).with_name(
    "hand_landmarker.task"
)

MODEL_URL = (
    "https://storage.googleapis.com/"
    "mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/"
    "hand_landmarker.task"
)

LINES = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]


# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================

def clamp(value, minimum, maximum):
    return max(minimum, min(value, maximum))


def distance(a, b):
    return math.hypot(
        a.x - b.x,
        a.y - b.y
    )


def finger_up(hand, tip, pip, base):
    return (
        distance(hand[tip], hand[base])
        > 1.55 * max(
            distance(hand[pip], hand[base]),
            0.00001
        )
    )


def draw_text(
    frame,
    message,
    y,
    color=(220, 255, 220)
):
    cv2.putText(
        frame,
        message,
        (10, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.53,
        color,
        2,
        cv2.LINE_AA
    )


def open_camera():

    for number in (0, 1, 2):

        for backend in (
            cv2.CAP_DSHOW,
            cv2.CAP_ANY
        ):

            camera = cv2.VideoCapture(
                number,
                backend
            )

            if camera.isOpened():

                camera.set(
                    cv2.CAP_PROP_FRAME_WIDTH,
                    640
                )

                camera.set(
                    cv2.CAP_PROP_FRAME_HEIGHT,
                    480
                )

                for _ in range(12):

                    ok, frame = camera.read()

                    if (
                        ok
                        and frame is not None
                        and frame.size
                    ):

                        print(
                            "Camera connected:", number
                        )

                        return camera

            camera.release()

    raise RuntimeError(
        "Cannot connect to webcam."
    )


# ==========================================
# 4. SMOOTH CURSOR CONTROLLER
# ==========================================

class SmoothCursor:

    def __init__(self):

        self.screen_w, self.screen_h = (
            pyautogui.size()
        )

        self.x, self.y = map(
            float,
            pyautogui.position()
        )

        self.finger_x = None
        self.finger_y = None

    def reset(self):

        self.x, self.y = map(
            float,
            pyautogui.position()
        )

        self.finger_x = None
        self.finger_y = None

    def move(self, finger_x, finger_y):

        # ----------------------------------
        # Step A: Smooth fingertip detection
        # ----------------------------------

        if self.finger_x is None:

            self.finger_x = finger_x
            self.finger_y = finger_y

        else:

            self.finger_x += (
                FINGER_SMOOTH_ALPHA
                * (finger_x - self.finger_x)
            )

            self.finger_y += (
                FINGER_SMOOTH_ALPHA
                * (finger_y - self.finger_y)
            )

        # ----------------------------------
        # Step B: Map finger to full screen
        # ----------------------------------

        nx = clamp(
            (
                self.finger_x - CAMERA_MARGIN
            ) / (
                1 - 2 * CAMERA_MARGIN
            ),
            0,
            1
        )

        ny = clamp(
            (
                self.finger_y - CAMERA_MARGIN
            ) / (
                1 - 2 * CAMERA_MARGIN
            ),
            0,
            1
        )

        target_x = (
            10
            + nx * max(
                self.screen_w - 21,
                1
            )
        )

        target_y = (
            10
            + ny * max(
                self.screen_h - 21,
                1
            )
        )

        # ----------------------------------
        # Step C: Calculate cursor distance
        # ----------------------------------

        dx = target_x - self.x
        dy = target_y - self.y

        movement = math.hypot(dx, dy)

        # Ignore tiny tracking movements.
        if movement < CURSOR_DEADZONE_PX:
            return

        # ----------------------------------
        # Step D: Adaptive cursor smoothing
        # ----------------------------------

        speed_ratio = clamp(
            movement / CURSOR_FAST_DISTANCE,
            0,
            1
        )

        smooth_factor = (
            CURSOR_SLOW_ALPHA
            + (
                CURSOR_FAST_ALPHA
                - CURSOR_SLOW_ALPHA
            ) * speed_ratio
        )

        self.x += dx * smooth_factor
        self.y += dy * smooth_factor

        # ----------------------------------
        # Step E: Move real Windows cursor
        # ----------------------------------

        pyautogui.moveTo(
            int(self.x),
            int(self.y)
        )


# ==========================================
# 5. MAIN APPLICATION
# ==========================================

def main():

    # Download MediaPipe model if missing.
    if (
        not MODEL.exists()
        or MODEL.stat().st_size < 100000
    ):

        print(
            "Downloading hand tracking model..."
        )

        urllib.request.urlretrieve(
            MODEL_URL,
            str(MODEL)
        )

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0

    cursor = SmoothCursor()

    # Import the keyboard from the other file.
    keyboard = VirtualKeyboard()

    camera = open_camera()

    options = (
        mp.tasks.vision.HandLandmarkerOptions(

            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(MODEL)
            ),

            running_mode=(
                mp.tasks.vision.RunningMode.VIDEO
            ),

            num_hands=1,

            min_hand_detection_confidence=0.5,

            min_hand_presence_confidence=0.5,

            min_tracking_confidence=0.5
        )
    )

    # --------------------------------------
    # Gesture states
    # --------------------------------------

    click_held = None

    scroll_count = 0
    previous_scroll_y = None
    scroll_accumulator = 0.0

    check_field_at = None

    last_action = ""
    last_action_at = 0.0

    start_time = time.monotonic()
    previous_time = start_time
    last_timestamp = -1

    bad_frames = 0

    print()
    print("=================================")
    print("VIRTUAL CONTROLLER - EXTRA SMOOTH")
    print("=================================")
    print("Index finger = Smooth cursor")
    print("Thumb + index pinch = Left click")
    print("Thumb + middle pinch = Right click")
    print("V sign = Scroll")
    print("Click text field = Virtual keyboard")
    print("K = Manual keyboard")
    print("T = Test cursor")
    print("Q = Quit")
    print("=================================")

    try:

        with (
            mp.tasks.vision.HandLandmarker
            .create_from_options(options)
        ) as detector:

            while True:

                success, frame = camera.read()

                if (
                    not success
                    or frame is None
                ):

                    bad_frames += 1

                    if bad_frames > 25:

                        print(
                            "Webcam stopped sending frames."
                        )

                        break

                    continue

                bad_frames = 0

                # Mirror webcam.
                frame = cv2.flip(
                    frame,
                    1
                )

                height, width = (
                    frame.shape[:2]
                )

                now = time.monotonic()

                fps = (
                    1.0
                    / max(
                        now - previous_time,
                        0.000001
                    )
                )

                previous_time = now

                # ----------------------------------
                # MediaPipe hand tracking
                # ----------------------------------

                rgb = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb
                )

                timestamp = max(
                    int(
                        (now - start_time) * 1000
                    ),
                    last_timestamp + 1
                )

                last_timestamp = timestamp

                detection = (
                    detector.detect_for_video(
                        image,
                        timestamp
                    )
                )

                # ----------------------------------
                # Open keyboard after text-field click
                # ----------------------------------

                if (
                    check_field_at is not None
                    and now >= check_field_at
                ):

                    check_field_at = None

                    if keyboard.detect_text_field():

                        keyboard.visible = True
                        keyboard.pinch_held = False

                        last_action = (
                            "VIRTUAL KEYBOARD OPENED"
                        )

                        last_action_at = now

                mode = "SHOW YOUR HAND"

                hovered = None

                if keyboard.visible:

                    keyboard.layout(
                        width,
                        height
                    )

                # ==================================
                # HAND FOUND
                # ==================================

                if detection.hand_landmarks:

                    hand = (
                        detection.hand_landmarks[0]
                    )

                    points = [
                        (
                            int(p.x * width),
                            int(p.y * height)
                        )
                        for p in hand
                    ]

                    # Draw connections.
                    for a, b in LINES:

                        cv2.line(
                            frame,
                            points[a],
                            points[b],
                            (50, 200, 130),
                            2
                        )

                    # Draw landmark dots.
                    for point in points:

                        cv2.circle(
                            frame,
                            point,
                            3,
                            (0, 90, 255),
                            -1
                        )

                    # Index fingertip indicator.
                    cv2.circle(
                        frame,
                        points[8],
                        9,
                        (255, 255, 0),
                        2
                    )

                    # ----------------------------------
                    # Pinch detection
                    # ----------------------------------

                    palm_width = max(
                        distance(
                            hand[5],
                            hand[17]
                        ),
                        0.001
                    )

                    left_pinch = (
                        distance(
                            hand[4],
                            hand[8]
                        )
                        / palm_width
                    )

                    right_pinch = (
                        distance(
                            hand[4],
                            hand[12]
                        )
                        / palm_width
                    )

                    index_up = finger_up(
                        hand, 8, 6, 5
                    )

                    middle_up = finger_up(
                        hand, 12, 10, 9
                    )

                    ring_up = finger_up(
                        hand, 16, 14, 13
                    )

                    pinky_up = finger_up(
                        hand, 20, 18, 17
                    )

                    # ----------------------------------
                    # Detect V sign for scrolling
                    # ----------------------------------

                    v_sign = (
                        index_up
                        and middle_up
                        and not ring_up
                        and not pinky_up
                        and left_pinch > PINCH_RELEASE
                        and right_pinch > PINCH_RELEASE
                    )

                    if (
                        v_sign
                        and not keyboard.visible
                    ):

                        scroll_count += 1

                    else:

                        scroll_count = 0

                    scrolling = (
                        scroll_count
                        >= SCROLL_CONFIRM_FRAMES
                    )

                    # ==================================
                    # VIRTUAL KEYBOARD MODE
                    # ==================================

                    if keyboard.visible:

                        mode = (
                            "KEYBOARD: POINT AND PINCH"
                        )

                        click_held = None

                        previous_scroll_y = None
                        scroll_accumulator = 0.0

                        hovered = (
                            keyboard.hovered_key(
                                *points[8]
                            )
                        )

                        if (
                            left_pinch
                            > PINCH_RELEASE
                        ):

                            keyboard.pinch_held = False

                        elif (
                            left_pinch < PINCH_START
                            and not keyboard.pinch_held
                        ):

                            keyboard.pinch_held = True

                            if hovered:

                                keyboard.select(
                                    hovered
                                )

                                last_action = (
                                    keyboard.note
                                )

                                last_action_at = now

                    # ==================================
                    # SMOOTH SCROLLING MODE
                    # ==================================

                    elif scrolling:

                        mode = (
                            "SMOOTH SCROLL MODE"
                        )

                        click_held = None

                        current_scroll_y = (
                            sum(
                                hand[i].y
                                for i in (
                                    5,
                                    9,
                                    13,
                                    17
                                )
                            )
                            * height / 4
                        )

                        if (
                            previous_scroll_y
                            is not None
                        ):

                            delta = (
                                current_scroll_y
                                - previous_scroll_y
                            )

                            # Ignore small noise.
                            if (
                                SCROLL_DEADZONE
                                < abs(delta)
                                < 80
                            ):

                                scroll_accumulator -= delta

                            steps = math.trunc(
                                scroll_accumulator
                                / SCROLL_PIXELS_PER_STEP
                            )

                            steps = int(
                                clamp(
                                    steps,
                                    -3,
                                    3
                                )
                            )

                            if steps:

                                pyautogui.scroll(
                                    steps
                                )

                                scroll_accumulator -= (
                                    steps
                                    * SCROLL_PIXELS_PER_STEP
                                )

                                last_action = (
                                    "SCROLL UP"
                                    if steps > 0
                                    else "SCROLL DOWN"
                                )

                                last_action_at = now

                        previous_scroll_y = (
                            current_scroll_y
                        )

                    elif v_sign:

                        mode = (
                            "HOLD V SIGN TO SCROLL"
                        )

                        click_held = None

                        previous_scroll_y = None
                        scroll_accumulator = 0.0

                    # ==================================
                    # EXTRA SMOOTH CURSOR MODE
                    # ==================================

                    else:

                        mode = (
                            "EXTRA SMOOTH CURSOR"
                        )

                        previous_scroll_y = None
                        scroll_accumulator = 0.0

                        # Move real cursor.
                        cursor.move(
                            hand[8].x,
                            hand[8].y
                        )

                        # ------------------------------
                        # Release previous click gesture
                        # ------------------------------

                        if (
                            click_held == "left"
                            and left_pinch
                            > PINCH_RELEASE
                        ):

                            click_held = None

                        elif (
                            click_held == "right"
                            and right_pinch
                            > PINCH_RELEASE
                        ):

                            click_held = None

                        # ------------------------------
                        # Left and right clicking
                        # ------------------------------

                        if click_held is None:

                            if (
                                left_pinch < PINCH_START
                                and left_pinch
                                < right_pinch * 0.82
                            ):

                                pyautogui.click()

                                click_held = "left"

                                check_field_at = (
                                    now + 0.25
                                )

                                last_action = (
                                    "LEFT CLICK"
                                )

                                last_action_at = now

                            elif (
                                right_pinch < PINCH_START
                                and right_pinch
                                < left_pinch * 0.82
                            ):

                                pyautogui.rightClick()

                                click_held = "right"

                                last_action = (
                                    "RIGHT CLICK"
                                )

                                last_action_at = now

                # ==================================
                # NO HAND DETECTED
                # ==================================

                else:

                    click_held = None

                    scroll_count = 0

                    previous_scroll_y = None
                    scroll_accumulator = 0.0

                    keyboard.pinch_held = False

                    cursor.reset()

                # ==================================
                # DRAW VIRTUAL KEYBOARD
                # ==================================

                if keyboard.visible:

                    keyboard.draw(
                        frame,
                        hovered
                    )

                # ==================================
                # DRAW APPLICATION HUD
                # ==================================

                overlay = frame.copy()

                cv2.rectangle(
                    overlay,
                    (0, 0),
                    (width, 95),
                    (10, 20, 35),
                    -1
                )

                cv2.addWeighted(
                    overlay,
                    0.65,
                    frame,
                    0.35,
                    0,
                    frame
                )

                draw_text(
                    frame,
                    "VIRTUAL CONTROLLER - EXTRA SMOOTH",
                    24,
                    (90, 255, 170)
                )

                draw_text(
                    frame,
                    mode,
                    49
                )

                draw_text(
                    frame,
                    f"FPS {fps:.0f} | K Keyboard | T Test | Q Quit",
                    74
                )

                if (
                    last_action
                    and now - last_action_at < 1.6
                ):

                    draw_text(
                        frame,
                        last_action,
                        112,
                        (0, 255, 255)
                    )

                cv2.imshow(
                    "Virtual Controller - Extra Smooth",
                    frame
                )

                # ==================================
                # KEYBOARD SHORTCUTS
                # ==================================

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):
                    break

                if key == ord("k"):

                    keyboard.toggle()

                    check_field_at = None

                if key == ord("t"):

                    screen_w, screen_h = (
                        pyautogui.size()
                    )

                    pyautogui.moveTo(
                        screen_w // 2,
                        screen_h // 2,
                        duration=0.2
                    )

                    cursor.reset()

                    print(
                        "Cursor test:",
                        pyautogui.position()
                    )

    except pyautogui.FailSafeException:

        print(
            "Emergency stop: cursor reached "
            "the top-left corner."
        )

    except KeyboardInterrupt:

        print("Program stopped.")

    finally:

        camera.release()

        cv2.destroyAllWindows()

        print(
            "Virtual Controller closed successfully."
        )


if __name__ == "__main__":
    main()