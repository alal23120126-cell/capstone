"""Virtual Controller - Automatic Virtual Keyboard."""
import cv2
import pyautogui
try:
    import uiautomation as auto
except ImportError:
    auto = None

class VirtualKeyboard:
    ROWS = [[(c, 1) for c in 'QWERTYUIOP'], [(c, 1) for c in 'ASDFGHJKL'], [(c, 1) for c in 'ZXCVBNM'] + [('BACK', 2)], [('SPACE', 5), ('ENTER', 2), ('CLOSE', 2)]]
    def __init__(self):
        self.visible = False
        self.pinch_held = False
        self.last_key = ''
        self.note = ''
        self.keys = []
    def detect_text_field(self):
        if auto is None:
            self.note = 'Auto detection unavailable. Press K.'
            return False
        try:
            control = auto.GetFocusedControl()
            if not control:
                return False
            kind = str(control.ControlTypeName or '')
            if 'EditControl' not in kind and 'DocumentControl' not in kind:
                return False
            try:
                if control.IsPassword:
                    return False
            except Exception:
                pass
            self.note = 'Text field selected: keyboard opened'
            return True
        except Exception as error:
            self.note = 'Auto detection unavailable. Press K.'
            print('UI Automation check:', error)
            return False
    def toggle(self):
        self.visible = not self.visible
        self.pinch_held = False
        self.note = 'Keyboard ON' if self.visible else 'Keyboard OFF'
    def layout(self, width, height):
        padding = 6
        gap = 4
        key_height = max(34, min(49, int(height * 0.094)))
        top = max(95, height - 4 * (key_height + gap) - 6)
        keys = []
        for row_index, row in enumerate(self.ROWS):
            units = sum(weight for _, weight in row)
            available = width - 2 * padding - gap * (len(row) - 1)
            unit_width = available / units
            x = float(padding)
            y = top + row_index * (key_height + gap)
            for label, weight in row:
                next_x = x + unit_width * weight
                keys.append((int(x), y, int(next_x), y + key_height, label))
                x = next_x + gap
        self.keys = keys
        return keys
    def hovered_key(self, x, y):
        for x1, y1, x2, y2, label in self.keys:
            if x1 <= x <= x2 and y1 <= y <= y2:
                return label
        return None
    def select(self, label):
        if label == 'CLOSE':
            self.visible = False
        elif label == 'SPACE':
            pyautogui.press('space')
        elif label == 'BACK':
            pyautogui.press('backspace')
        elif label == 'ENTER':
            pyautogui.press('enter')
        elif label and len(label) == 1:
            pyautogui.write(label.lower(), interval=0)
        self.last_key = label or ''
        self.note = 'Typed: ' + label if label != 'CLOSE' else 'Keyboard closed'
        print(self.note)
    def draw(self, frame, hovering=None):
        for x1, y1, x2, y2, label in self.keys:
            active = label == hovering
            color = (54, 135, 195) if active else (35, 50, 75)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, -1)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (130, 220, 255), 1)
            font_scale = 0.39 if len(label) > 3 else 0.54
            (text_w, text_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
            text_x = x1 + max(0, (x2 - x1 - text_w) // 2)
            text_y = y1 + (y2 - y1 + text_h) // 2
            cv2.putText(frame, label, (text_x, text_y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), 1, cv2.LINE_AA)
