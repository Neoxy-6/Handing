import time

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from handing.config.schema import Config
from handing.control.states import State
from handing.gamepad.runner import GamepadTick
from handing.gui.style import STATE_COLORS, caps, set_role
from handing.vr.runner import VrTick

def pad_text(tick: GamepadTick, swap: bool) -> str:
    """'L fist (+0.4,-0.1)  ·  R -' per hand, the values of the stick that hand drives"""
    parts = []
    for side, s in tick.sides.items():
        stick = ("right" if side == "left" else "left") if swap else side
        x, y = tick.pad.sticks[stick]
        parts.append(f"{side[0].upper()} {s.gesture} ({x:+.1f},{y:+.1f})" if s.hand else f"{side[0].upper()} -")

    return "  ·  ".join(parts)

def vr_text(tick: VrTick) -> str:
    """'L grip · R - · turn +0.3', or what the user must do first"""
    if tick.hint or tick.poses is None:
        return tick.hint[:1].upper() + tick.hint[1:] if tick.hint else "-"  # runner hints are lower case sentences

    parts = [f"{side[0].upper()} {' '.join(sorted(held)) or '-'}" for side, held in tick.state.held.items()]

    return "  ·  ".join(parts + [f"turn {tick.state.turn:+.1f}"])

class StatusCard(QFrame):
    """state dot and name, the running gesture in large type, raw prediction and fps underneath"""

    def __init__(self, cfg: Config):
        super().__init__()
        self.cfg = cfg  # the worker's, so a stick swap shows up without rebuilding the card
        self.setObjectName("card")

        self.dot = QLabel()
        self.dot.setFixedSize(10, 10)
        self.state = QLabel()
        self.state.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.gesture = QLabel("-")
        self.gesture.setStyleSheet("font-size: 26px; font-weight: 700;")
        self.raw = QLabel("No hand")
        self.raw.setProperty("role", "muted")
        self.raw.setWordWrap(True)  # vr hints are long
        self.fps = QLabel("- FPS")
        self.fps.setProperty("role", "muted")
        self._last_tick = time.perf_counter()

        title = QHBoxLayout()
        title.addWidget(self.dot)
        title.addWidget(self.state)
        title.addStretch()
        title.addWidget(self.fps)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.addLayout(title)
        layout.addWidget(self.gesture)
        layout.addWidget(self.raw)

        self._state = None
        self.set_state(State.STANDBY)

    def set_state(self, state: State) -> None:
        if state == self._state:
            return

        self._state = state
        self.state.setText(caps(state.value))
        self.dot.setStyleSheet(f"background: {STATE_COLORS[state]}; border-radius: 5px;")

    def _hint(self, on: bool) -> None:
        """vr hints are instructions, they stand out from the muted readout and take the big gesture line's room"""
        role = "hint" if on else "muted"
        if self.raw.property("role") != role:
            set_role(self.raw, role)
            self.gesture.setVisible(not on)

        # word wrapped labels do not grow the card on their own
        rect = QRect(0, 0, max(self.raw.width(), 100), 1000)
        self.raw.setMinimumHeight(self.raw.fontMetrics().boundingRect(rect, Qt.TextFlag.TextWordWrap, self.raw.text()).height())

    def update_tick(self, tick) -> None:
        self.set_state(tick.status.state)
        self.gesture.setText(tick.status.gesture or "-")

        if isinstance(tick, GamepadTick):
            self.raw.setText(pad_text(tick, self.cfg.gamepad.swap))
        elif isinstance(tick, VrTick):
            self.raw.setText(vr_text(tick))
        else:
            pred = tick.prediction
            self.raw.setText(f"{pred.name}  ·  {pred.confidence:.0%}  ·  {pred.distance:.2f}" if pred else "No hand")
        self._hint(isinstance(tick, VrTick) and bool(tick.hint))

        now = time.perf_counter()
        self.fps.setText(f"{1 / max(now - self._last_tick, 1e-6):.0f} FPS")
        self._last_tick = now
