import copy
from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QSizePolicy, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from handing.config.schema import CONTROL_HANDS, STICK_MODES, ArmSize, Config
from handing.config.lint import new_warnings
from handing.config.validate import validate
from handing.gui.confirm import confirm_warnings
from handing.recognition.samples import SampleSet
from handing.recognition.similarity import confusable

def int_box(low: int, high: int) -> QSpinBox:
    box = QSpinBox()
    box.setRange(low, high)

    return box

def float_box(low: float, high: float, step: float, decimals: int = 2) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)
    box.setDecimals(decimals)

    return box

def choice(*options) -> QComboBox:
    box = QComboBox()
    box.addItems([str(o) for o in options])

    return box

def get_value(widget, old):
    """read a widget back as the type of the old config value"""
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        return widget.value()
    if isinstance(widget, QComboBox):
        return type(old)(widget.currentText())

    return widget.text().strip()

def set_value(widget, value) -> None:
    if isinstance(widget, QCheckBox):
        widget.setChecked(value)
    elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        widget.setValue(value)
    elif isinstance(widget, QComboBox):
        widget.setCurrentText(str(value))
    else:
        widget.setText(str(value))

def read_field(cfg: Config, section: str, name: str):
    """section.name, vr.arms rows are 'left.upper' and read 0 before calibration"""
    if section == "vr.arms":
        side, part = name.split(".")
        arm = cfg.vr.arms.get(side)
        return getattr(arm, part) if arm else 0.0

    return getattr(getattr(cfg, section), name)

def write_field(cfg: Config, section: str, name: str, value) -> None:
    if section == "vr.arms":
        side, part = name.split(".")
        cfg.vr.arms[side] = replace(cfg.vr.arms.get(side) or ArmSize(0.0, 0.0), **{part: value})
        return

    setattr(getattr(cfg, section), name, value)

def group_title(text: str, first: bool) -> QLabel:
    title = QLabel(text)
    title.setProperty("role", "title")
    if not first:
        title.setContentsMargins(0, 14, 0, 2)

    return title

def pages(gesture_names: list[str]) -> list:
    """tab title, note, rows of (section, field, label, tooltip, widget), a list of two such rows sharing a line, or a group title string"""
    return [
        ("camera", "reopens the camera", [
            ("camera", "index", "camera", "camera index, 0 is the first one", int_box(0, 9)),
            ("camera", "flip", "flip", "flip the picture left to right, like looking in a mirror", QCheckBox()),
            ("camera", "idle_fps", "idle fps", "frames per second while no hand is seen, 0 = never slow down", int_box(0, 30)),
            ("detection", "hands", "hands", "how many hands to detect", choice(1, 2)),
            ("detection", "control_hand", "control hand", "only this hand controls, the other is ignored", choice(*CONTROL_HANDS)),
            ("detection", "min_confidence", "confidence", "minimum detection confidence", float_box(0.1, 0.95, 0.05)),
        ]),
        ("gestures", "", [
            ("recognition", "max_distance", "max distance", "farther than this from every sample counts as unknown", float_box(0.5, 5, 0.1)),
            ("recognition", "k", "k", "neighbors that vote", int_box(1, 15)),
            ("recognition", "align_rotation", "ignore rotation", "turn hands upright before comparing, a tilted hand still matches but gestures that differ only by direction merge", QCheckBox()),
            ("stability", "enter_frames", "enter frames", "frames a gesture must hold before it switches", int_box(1, 30)),
            ("stability", "exit_frames", "exit frames", "frames a gesture may be missing before it ends", int_box(1, 60)),
            ("stability", "min_confidence", "min confidence", "share of neighbor votes needed to switch", float_box(0.2, 1, 0.05)),
            ("keyboard", "repeat_ms", "repeat ms", "interval of repeated actions while a gesture is held", int_box(50, 3000)),
        ]),
        ("standard", "", [
            "GENERAL",
            ("mouse", "sensitivity", "sensitivity", "1 = moving across the whole frame crosses the whole screen", float_box(0.2, 10, 0.1)),
            ("mouse", "deadzone", "deadzone", "camera px per frame ignored, stops jitter", float_box(0, 5, 0.1)),
            ("cursor", "min_cutoff", "smoothing", "one euro min cutoff, lower is smoother but laggier", float_box(0.05, 5, 0.05)),
            ("cursor", "beta", "speed boost", "one euro beta, higher follows fast moves better", float_box(0, 0.2, 0.005, 3)),
            "JOYSTICK",
            ("cursor", "joystick_deadzone", "deadzone", "share of the stick radius around the center that does nothing", float_box(0, 0.5, 0.01)),
            ("cursor", "joystick_speed", "speed", "cursor speed in screen px per second at full push", float_box(100, 6000, 100, 0)),
            ("cursor", "joystick_curve", "curve", "1 = linear, higher = slower and finer near the center", float_box(1, 4, 0.1)),
            ("cursor", "joystick_center_x", "center x", "stick center as seen in the preview, 0 = left edge, 1 = right edge", float_box(0, 1, 0.05)),
            ("cursor", "joystick_center_y", "center y", "stick center, 0 = top edge, 1 = bottom edge", float_box(0, 1, 0.05)),
            ("cursor", "joystick_radius", "radius", "full push distance, share of the frame height", float_box(0.1, 1, 0.05)),
        ]),
        ("gamepad", "buttons and stick gestures are picked per gesture with edit in the main window", [
            "STICKS",
            [
                ("gamepad", "sticks", "sticks", "always: a palm in view drives its stick / gesture: only while a gesture with stick checked is held / off: buttons only", choice(*STICK_MODES)),
                ("gamepad", "swap", "swap", "the left hand drives the right stick and the right hand the left one", QCheckBox()),
            ],
            [
                ("gamepad", "left_center_x", "left x", "left stick center, 0 = your left edge, 1 = your right edge", float_box(0, 1, 0.05)),
                ("gamepad", "right_center_x", "right x", "right stick center, 0 = your left edge, 1 = your right edge", float_box(0, 1, 0.05)),
            ],
            [
                ("gamepad", "center_y", "center y", "both stick centers, 0 = top edge, 1 = bottom edge", float_box(0, 1, 0.05)),
                ("gamepad", "radius", "radius", "full push distance, share of the frame height", float_box(0.05, 1, 0.05)),
            ],
            [
                ("gamepad", "deadzone", "deadzone", "share of the radius around the center that does nothing", float_box(0, 0.9, 0.01)),
                ("gamepad", "curve", "curve", "1 = linear, higher = finer near the center", float_box(1, 4, 0.1)),
            ],
        ]),
        ("vr", "calibrate in the main window fills arms and head, or type them here", [
            "BODY",
            [
                ("vr", "shoulder_width", "shoulders", "your shoulder width in meters, sets the scale of every move", float_box(0.2, 0.8, 0.01)),
                ("vr", "shoulder_height", "height", "your shoulders above the floor in meters", float_box(0.5, 2.2, 0.01)),
            ],
            "ARMS",
            [
                ("vr.arms", "left.upper", "left upper", "shoulder to elbow in shoulder widths, all 0 = not calibrated", float_box(0, 3, 0.01, 3)),
                ("vr.arms", "left.fore", "fore", "elbow to wrist in shoulder widths", float_box(0, 3, 0.01, 3)),
            ],
            [
                ("vr.arms", "right.upper", "right upper", "shoulder to elbow in shoulder widths", float_box(0, 3, 0.01, 3)),
                ("vr.arms", "right.fore", "fore", "elbow to wrist in shoulder widths", float_box(0, 3, 0.01, 3)),
            ],
            "HEAD TURN",
            [
                ("vr", "head_center", "center", "head turn while facing the screen", float_box(-1, 1, 0.005, 3)),
                ("vr", "turn_curve", "curve", "1 = linear, higher = finer near the center", float_box(1, 4, 0.1)),
            ],
            [
                ("vr", "turn_deadzone", "deadzone", "head turn before the view starts turning", float_box(0, 0.5, 0.005, 3)),
                ("vr", "turn_full", "full", "head turn for full turning speed", float_box(0.01, 1, 0.005, 3)),
            ],
            "VMT",
            ("vr", "port", "port", "where the vmt driver listens, 39570 unless changed in vmt manager", int_box(1, 65535)),
        ]),
        ("safety", "stop key applies after restart", [
            ("safety", "lock", "lock", "start locked, hold the unlock gesture to begin, lock again when the hand leaves", QCheckBox()),
            ("safety", "unlock_gesture", "unlock", "hold this gesture to unlock control", choice(*gesture_names)),
            ("safety", "unlock_frames", "unlock frames", "frames the unlock gesture must hold", int_box(1, 90)),
            ("safety", "lock_after", "lock after (s)", "seconds without a hand before locking again, 0 = right away", float_box(0, 300, 1, 1)),
            ("safety", "estop_hotkey", "stop key", "turns output on / off from anywhere, like <ctrl>+<alt>+q", QLineEdit()),
            ("ui", "overlay", "overlay", "status pill while the window is hidden", QCheckBox()),
        ]),
    ]

class SettingsDialog(QDialog):
    """edits a copy of the config, validated before it is accepted"""

    def __init__(self, cfg: Config, gesture_names: list[str], parent = None, samples: SampleSet | None = None):
        super().__init__(parent)
        self.setWindowTitle("settings")
        self.cfg = cfg
        self.gesture_names = gesture_names
        self.samples = samples
        self.rows = []
        self.opened = {}  # (section, name) -> value when the dialog opened
        self.reset_all = False  # the defaults button was used, gestures and gamepad buttons go back too
        self.labels = {}

        tabs = QTabWidget()
        for title, note, rows in pages(gesture_names):
            page = QWidget()
            form = QFormLayout(page)
            form.setContentsMargins(18, 16, 18, 16)
            form.setHorizontalSpacing(16)
            form.setVerticalSpacing(10)
            for row in rows:
                if isinstance(row, str):
                    form.addRow(group_title(row, first = form.rowCount() == 0))
                elif isinstance(row, list):
                    self._add_pair(form, *row)
                else:
                    section, name, label, tip, widget = row
                    self._add_field(section, name, tip, widget)
                    form.addRow(label, widget)
                    self._label(widget, form.labelForField(widget))
            if note:
                form.addRow(QLabel(note))
            filler = QWidget()
            filler.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)  # short tabs keep their rows packed at the top
            form.addRow(filler)
            tabs.addTab(page, title)

        self.setMinimumWidth(520)  # every tab title fits without scroll arrows
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        defaults = buttons.addButton("defaults", QDialogButtonBox.ButtonRole.ResetRole)
        defaults.clicked.connect(self._restore_defaults)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)

        widgets = {(section, name): widget for section, name, widget in self.rows}
        self._hands = widgets["detection", "hands"]
        self._control = widgets["detection", "control_hand"]
        self._control.currentTextChanged.connect(self._sync_hands)
        self._sync_hands(self._control.currentText())

        lock = widgets["safety", "lock"]
        unlock_rows = [widgets["safety", "unlock_gesture"], widgets["safety", "unlock_frames"], widgets["safety", "lock_after"]]
        lock.toggled.connect(lambda on: [self._enable(w, on) for w in unlock_rows])
        lock.toggled.emit(lock.isChecked())

    def _add_field(self, section: str, name: str, tip: str, widget) -> None:
        old = read_field(self.cfg, section, name)
        set_value(widget, old)
        widget.setToolTip(tip)
        self.rows.append((section, name, widget))
        self.opened[section, name] = get_value(widget, old)  # as the widget shows it, rounding included

    def _label(self, widget, label: QLabel) -> None:
        label.setToolTip(widget.toolTip())
        self.labels[widget] = label

    def _add_pair(self, form: QFormLayout, first, second) -> None:
        """two short fields on one line, the first label stays in the form's label column"""
        line = QHBoxLayout()
        line.setContentsMargins(0, 0, 0, 0)
        for i, (section, name, label, tip, widget) in enumerate((first, second)):
            self._add_field(section, name, tip, widget)
            if i:
                text = QLabel(label)
                text.setMinimumWidth(56)  # second boxes line up across lines
                line.addSpacing(24)
                line.addWidget(text)
                self._label(widget, text)
            line.addWidget(widget, 1)

        holder = QWidget()
        holder.setLayout(line)
        holder.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)  # a short tab must not stretch it
        form.addRow(first[2], holder)
        self._label(first[4], form.labelForField(holder))

    def _sync_hands(self, control: str) -> None:
        """one hand controls; the runner still detects two internally to find it"""
        locked = control != "any"
        if locked:
            self._hands.setCurrentText("1")

        self._enable(self._hands, not locked)
        self._hands.setToolTip(f"only the {control} hand controls" if locked else "how many hands to detect")

    def _enable(self, widget, on: bool) -> None:
        """grey out the label too, so the row clearly reads as off"""
        widget.setEnabled(on)
        self.labels[widget].setEnabled(on)

    def _restore_defaults(self) -> None:
        """fill every field with its default, nothing changes until OK"""
        text = (
            "Put every setting back to its default?\n\n"
            "Gesture modes, gamepad buttons and vr inputs go back too, vr calibration is cleared and the mode switches to standard. "
            "Recorded gestures and macros stay. Nothing changes until you press OK."
        )
        if QMessageBox.question(self, "defaults", text) != QMessageBox.StandardButton.Yes:
            return

        fresh = Config()
        for section, name, widget in self.rows:
            set_value(widget, read_field(fresh, section, name))

        self.reset_all = True

    def result_config(self) -> Config:
        """the config as it is now, with only the fields the user changed; a vr calibration that finished meanwhile stays"""
        new = copy.deepcopy(self.cfg)
        if self.reset_all:
            new = Config(macros = copy.deepcopy(self.cfg.macros))

        for section, name, widget in self.rows:
            value = get_value(widget, read_field(new, section, name))
            if self.reset_all or value != self.opened[section, name]:
                write_field(new, section, name, value)

        if not any(v for arm in new.vr.arms.values() for v in (arm.upper, arm.fore)):
            new.vr.arms = {}  # all zero means not calibrated

        return new

    def _rotation_warnings(self, new: Config) -> list[str]:
        """turning alignment on can make gestures that differ only by direction look the same"""
        if self.samples is None or not new.recognition.align_rotation or self.cfg.recognition.align_rotation:
            return []

        rec = new.recognition
        before = {name for name, _ in confusable(self.samples, rec.k, rec.max_distance, align = False)}

        return [
            f"{name} looks like {found.name} once rotation is ignored ({found.ratio:.0%} of its samples)"
            for name, found in confusable(self.samples, rec.k, rec.max_distance, align = True)
            if name not in before
        ]

    def accept(self) -> None:
        new = self.result_config()
        try:
            validate(new)
        except ValueError as e:
            QMessageBox.warning(self, "settings", str(e))
            return

        warnings = new_warnings(self.cfg, new, self.gesture_names) + self._rotation_warnings(new)
        if confirm_warnings(self, "settings", warnings):
            super().accept()
