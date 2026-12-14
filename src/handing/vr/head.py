import numpy as np

from handing.control.modes.joystick import joystick_speed
from handing.core.types import Body
from handing.filtering.one_euro import OneEuro
from handing.vr.space import shoulders

def turn(body: Body, mirrored: bool) -> float | None:
    """nose offset from the ear midpoint in shoulder widths, + toward the user's right, None without nose and shoulders;
    the far ear is hidden on big turns, its estimated position is still used so the turn does not drop out"""
    head = body.head
    span = shoulders(body)
    if head is None or span is None or head.visibility[0] < 0.3:
        return None

    nose, left_ear, right_ear = head.points * np.array([body.width, body.height], np.float32)
    offset = float(nose[0] - (left_ear[0] + right_ear[0]) / 2) / span[1]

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
            self.value = self.raw = 0.0
            return 0.0

        smooth = float(self.filter.update(np.array([t - self.neutral]), body.timestamp_ms)[0])
        self.raw = smooth
        x, _ = joystick_speed(np.array([smooth / self.full, 0.0]), self.deadzone / self.full, self.curve)
        self.value = float(x) + 0.0

        return self.value

class TurnCalibration:
    """the user turns the head right and left as far as is comfortable, the smaller side sets full speed"""

    def __init__(self, center: float, mirrored: bool, duration_ms: int = 5000):
        self.center = center
        self.mirrored = mirrored
        self.duration_ms = duration_ms
        self.extremes = [0.0, 0.0]  # furthest left, furthest right from center
        self.seen_ms = 0  # time with the head in view, the clock stops while it is not
        self.last_ms: int | None = None

    def add(self, body: Body) -> bool:
        """False while the head or shoulders are not seen"""
        t = turn(body, self.mirrored)
        if t is None:
            self.last_ms = None
            return False

        if self.last_ms is not None:
            self.seen_ms += body.timestamp_ms - self.last_ms
        self.last_ms = body.timestamp_ms
        self.extremes = [min(self.extremes[0], t - self.center), max(self.extremes[1], t - self.center)]

        return True

    @property
    def progress(self) -> float:
        return min(self.seen_ms / self.duration_ms, 1.0)

    @property
    def done(self) -> bool:
        return self.progress >= 1

    def result(self) -> tuple[float, float] | None:
        """deadzone, full; None when the head hardly turned"""
        reach = min(-self.extremes[0], self.extremes[1])
        if reach < 0.02:
            return None

        full = reach * 0.8

        return full * 0.25, full
