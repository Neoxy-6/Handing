import numpy as np

from handing.control.modes.joystick import joystick_speed
from handing.core.types import Body
from handing.filtering.one_euro import OneEuro

def turn(body: Body, mirrored: bool) -> float | None:
    """nose offset from the ear midpoint in shoulder widths, + toward the user's right, None without head and shoulders"""
    head = body.head
    if head is None or len(body.arms) < 2 or not head.seen(0.3):
        return None

    scale = np.array([body.width, body.height], np.float32)
    nose, left_ear, right_ear = head.points * scale
    shoulders = [body.arms[s].points[0] * scale for s in ("left", "right")]
    width = float(np.linalg.norm(shoulders[0] - shoulders[1]))
    if width < 1:
        return None

    offset = float(nose[0] - (left_ear[0] + right_ear[0]) / 2) / width

    return offset if mirrored else -offset

class HeadTurn:
    """head turned away from straight ahead -> stick x like a gamepad stick, back to center stops"""

    def __init__(self, neutral: float, mirrored: bool, deadzone: float = 0.03, full: float = 0.12, curve: float = 1.5):
        self.neutral = neutral  # turn() while facing the screen
        self.mirrored = mirrored
        self.deadzone = deadzone  # shoulder widths, smaller turns do nothing
        self.full = full  # shoulder widths, full stick from here on
        self.curve = curve
        self.filter = OneEuro(min_cutoff = 1.0, beta = 0.5)
        self.raw = 0.0  # last offset from neutral, for tuning
        self.value = 0.0

    def update(self, body: Body) -> float:
        t = turn(body, self.mirrored)
        if t is None:
            self.filter.reset()
            self.value = 0.0
            return 0.0

        smooth = float(self.filter.update(np.array([t - self.neutral]), body.timestamp_ms)[0])
        self.raw = smooth
        x, _ = joystick_speed(np.array([smooth / self.full, 0.0]), self.deadzone / self.full, self.curve)
        self.value = float(x) + 0.0

        return self.value
