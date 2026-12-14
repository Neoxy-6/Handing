import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QMessageBox, QStackedWidget, QVBoxLayout, QWidget,
)

from handing.config.keys import make_key
from handing.config.lint import new_warnings
from handing.config.schema import CONTROL_HANDS, DIRECTIONS, MODES, POINTED, POINTS, STYLES_FOR, Config, GestureConfig
from handing.config.validate import validate
from handing.gui.action_edit import ActionEdit
from handing.gui.confirm import confirm_warnings
from handing.gui.style import caps, fill, pick
from handing.output.macro import parse_macro

NONE = "(none)"
NONE_TIPS = {
    "any": "Recognized, but does nothing",
    "side": "No override, this hand uses the 'any' setting",
}
MODE_TIPS = {
    "mouse": "Moves the cursor; speed and stick settings are in Settings > Modes > STANDARD",
    "drag": "Moves the cursor with the left button held, lets go when the gesture ends",
    "scroll": "Moving the hand up or down scrolls",
    "lock": "Locks control until the unlock gesture is held",
    "trigger": "Moving the hand left, right, up or down from where the gesture started runs that direction's action once",
    "action": "Runs a key, a key combo or a macro when the gesture starts",
}
STYLE_TIPS = {
    "mouse": "Relative: follows hand movement / joystick: distance from the stick center sets the speed",
}

def form_page(*rows) -> QWidget:
    page = QWidget()
    form = QFormLayout(page)
    for label, widget in rows:
        form.addRow(caps(label), widget)

    return page

def spin(low: float, high: float, step: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)

    return box

class GestureSettings(QDialog):
    """choose a mode and its options for one gesture"""

    def __init__(self, cfg: Config, name: str, gesture_names: list[str], parent = None):
        super().__init__(parent)
        self.setWindowTitle(f"Settings: {name}")
        self.cfg = cfg
        self.name = name
        self.gesture_names = gesture_names
        macros = {n: parse_macro(steps) for n, steps in cfg.macros.items()}

        self.hand = QComboBox()
        fill(self.hand, CONTROL_HANDS)
        control = cfg.detection.control_hand
        for i, hand in enumerate(CONTROL_HANDS):
            if control != "any" and hand not in ("any", control):
                self.hand.model().item(i).setEnabled(False)  # that hand never controls

        self.hand.setToolTip("Any: both hands; left / right: only that hand, overrides 'any'")
        self.mode = QComboBox()
        self.style = QComboBox()
        self.point = QComboBox()
        fill(self.point, POINTS)
        self.point.setToolTip("Palm: center of the palm, steady / index: index finger tip, finer but shakier")
        fill(self.mode, [NONE, *MODES])
        for i, mode in enumerate(MODES, 1):
            self.mode.setItemData(i, MODE_TIPS[mode], Qt.ItemDataRole.ToolTipRole)
        if not cfg.safety.lock:
            self.mode.model().item(1 + MODES.index("lock")).setEnabled(False)  # locking is off in settings
        self.pages = QStackedWidget()
        self.sensitivity = spin(0.1, 10, 0.1)
        self.threshold = spin(0.05, 0.5, 0.01)
        self.directions = {d: ActionEdit(macros) for d in DIRECTIONS}
        self.action = ActionEdit(macros, optional = False)
        self.repeat = QCheckBox("Repeat")
        self.sensitivity.setToolTip("Scroll speed, higher scrolls farther per move")
        self.threshold.setToolTip("How far the hand must move, share of the frame width")
        self.repeat.setToolTip("Run again every repeat ms while held, set in Settings > Gestures > Repeat ms")

        for mode in (NONE, *MODES):
            if mode == "scroll":
                page = form_page(("sensitivity", self.sensitivity))
            elif mode == "trigger":
                page = form_page(("threshold", self.threshold), *self.directions.items())
            elif mode == "action":
                page = form_page(("action", self.action), ("", self.repeat))
            else:
                page = form_page()  # nothing to set, the mode tooltip explains it
            self.pages.addWidget(page)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(form_page(("hand", self.hand), ("mode", self.mode), ("style", self.style), ("point", self.point)))
        layout.addWidget(self.pages)
        layout.addWidget(buttons)

        self.mode.currentIndexChanged.connect(self.pages.setCurrentIndex)
        self.mode.currentIndexChanged.connect(lambda _: self._mode_tip(self.mode.currentData()))
        self.mode.currentIndexChanged.connect(lambda _: self._sync_style(self.mode.currentData()))
        self.mode.currentIndexChanged.connect(lambda _: self.point.setEnabled(self.mode.currentData() in POINTED))
        self.hand.currentIndexChanged.connect(lambda _: self._load_hand(self.hand.currentData()))
        self._load_hand("any")

    def key(self) -> str:
        return make_key(self.name, self.hand.currentData())

    def _mode_tip(self, mode: str) -> None:
        self.mode.setToolTip(MODE_TIPS.get(mode) or NONE_TIPS["any" if self.hand.currentData() == "any" else "side"])

    def _load_hand(self, hand: str) -> None:
        self.mode.setItemData(0, NONE_TIPS["any" if hand == "any" else "side"], Qt.ItemDataRole.ToolTipRole)
        self._load(self.cfg.gestures.get(self.key()) or GestureConfig(NONE))

    def _sync_style(self, mode: str, keep: str | None = None) -> None:
        """offer the styles this mode supports, keep the choice when it still fits"""
        styles = STYLES_FOR.get(mode, ())
        current = keep or self.style.currentData()

        self.style.blockSignals(True)
        self.style.clear()
        fill(self.style, styles)
        if styles:
            pick(self.style, current if current in styles else styles[0])
        self.style.blockSignals(False)

        self.style.setEnabled(bool(styles))
        self.style.setToolTip(STYLE_TIPS.get(mode, ""))

    def _load(self, g: GestureConfig) -> None:
        pick(self.mode, g.mode)
        self._mode_tip(g.mode)
        self._sync_style(g.mode, g.style)
        pick(self.point, g.point)
        self.point.setEnabled(g.mode in POINTED)
        self.pages.setCurrentIndex(self.mode.currentIndex())
        self.sensitivity.setValue(g.sensitivity)
        self.threshold.setValue(g.threshold)
        for d, edit in self.directions.items():
            edit.set_action(getattr(g, d))
        self.action.set_action(g.action)
        self.repeat.setChecked(g.repeat)

    def result_gesture(self) -> GestureConfig | None:
        mode = self.mode.currentData()
        if mode == NONE:
            return None

        g = GestureConfig(mode)
        if mode in STYLES_FOR:
            g.style = self.style.currentData()
        if mode in POINTED:
            g.point = self.point.currentData()
        if mode == "scroll":
            g.sensitivity = self.sensitivity.value()
        elif mode == "trigger":
            g.threshold = self.threshold.value()
            for d, edit in self.directions.items():
                setattr(g, d, edit.action())
        elif mode == "action":
            g.action = self.action.action()
            g.repeat = self.repeat.isChecked()

        return g

    def _error(self) -> str | None:
        mode = self.mode.currentData()
        if mode == "action":
            return self.action.error()

        if mode == "trigger":
            errors = [e.error() for e in self.directions.values()]
            if not any(e.action() for e in self.directions.values()):
                return "Set at least one direction"
            return next((e for e in errors if e), None)

        return None

    def accept(self) -> None:
        error = self._error()
        candidate = copy.deepcopy(self.cfg)
        gesture = self.result_gesture()
        if gesture is None:
            candidate.gestures.pop(self.key(), None)
        else:
            candidate.gestures[self.key()] = gesture

        if not error:
            try:
                validate(candidate)
            except ValueError as e:
                error = str(e)

        if error:
            QMessageBox.warning(self, self.windowTitle(), error)
            return

        if confirm_warnings(self, self.windowTitle(), new_warnings(self.cfg, candidate, self.gesture_names)):
            super().accept()
