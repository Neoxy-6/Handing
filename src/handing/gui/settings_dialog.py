import copy
from dataclasses import replace

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QScrollArea, QSizePolicy, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from handing.config.schema import CONTROL_HANDS, STICK_MODES, ArmSize, Config
from handing.config.lint import new_warnings
from handing.config.validate import validate
from handing.gui.confirm import confirm_warnings
from handing.input.devices import camera_names
from handing.recognition.samples import SampleSet
from handing.recognition.similarity import confusable
from handing.gui.style import caps, fill, pick

INDENT = 12  # px row labels sit in from the card and group headings
WIDTH = 440  # at least this wide, wider when the font or windows scaling needs it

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

def choice(*options, names: bool = False) -> QComboBox:
    """names: user gesture names, shown as written instead of capitalized"""
    box = QComboBox()
    if names:
        for o in options:
            box.addItem(o, o)
    else:
        fill(box, options)

    return box

def camera_box() -> QComboBox:
    """camera devices by name, the item data is the index the camera opens with"""
    box = QComboBox()
    box.setProperty("devices", True)
    names = camera_names()
    for i, name in enumerate(names or [f"camera {i}" for i in range(10)]):
        box.addItem(name, i)

    return box

def get_value(widget, old):
    """read a widget back as the type of the old config value"""
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        return widget.value()
    if isinstance(widget, QComboBox):
        data = widget.currentData()
        return data if data is not None else type(old)(widget.currentText())

    return widget.text().strip()

def set_value(widget, value) -> None:
    if isinstance(widget, QCheckBox):
        widget.setChecked(value)
    elif isinstance(widget, (QSpinBox, QDoubleSpinBox)):
        widget.setValue(value)
    elif isinstance(widget, QComboBox):
        if widget.findData(value) < 0 and widget.property("devices"):
            widget.addItem(f"Camera {value} (not found)", value)  # unplugged, keep it instead of quietly switching
        pick(widget, value)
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

def pages(gesture_names: list[str]) -> list:
    """tab title, tab tooltip, rows: (section, field, label, tooltip, widget), a list of two rows sharing a line,
    or a heading string, '# ' starts a card and '## ' a group inside it"""
    return [
        ("general", "Camera, detection, tutorial and overlay; camera changes reopen the camera", [
            "# CAMERA",
            ("camera", "index", "device", "Which camera to use; the list is read when settings open, so plug a camera in first", camera_box()),
            ("camera", "flip", "flip", "Flip the picture left to right, like looking in a mirror", QCheckBox()),
            ("camera", "idle_fps", "idle fps", "Frames per second while no hand is seen, 0 = never slow down", int_box(0, 30)),
            "# DETECTION",
            ("detection", "hands", "hands", "How many hands to detect", choice(1, 2)),
            ("detection", "control_hand", "control hand", "Only this hand controls, the other is ignored", choice(*CONTROL_HANDS)),
            ("detection", "min_confidence", "confidence", "Minimum detection confidence", float_box(0.1, 0.95, 0.05)),
            "# HELP",
            ("ui", "help", "tutorial", "Tips like this one when hovering buttons, options and inputs", QCheckBox()),
            "# DISPLAY",
            ("ui", "overlay", "overlay", "Status pill while the window is hidden", QCheckBox()),
        ]),
        ("modes", "Settings of each mode, switched in the main window", [
            "# STANDARD",
            "## CURSOR",
            ("mouse", "sensitivity", "sensitivity", "1 = moving across the whole frame crosses the whole screen", float_box(0.2, 10, 0.1)),
            ("mouse", "deadzone", "deadzone", "Camera px per frame ignored, stops jitter", float_box(0, 5, 0.1)),
            ("cursor", "min_cutoff", "smoothing", "One euro min cutoff, lower is smoother but laggier", float_box(0.05, 5, 0.05)),
            ("cursor", "beta", "speed boost", "One euro beta, higher follows fast moves better", float_box(0, 0.2, 0.005, 3)),
            "## JOYSTICK",
            ("cursor", "joystick_deadzone", "deadzone", "Share of the stick radius around the center that does nothing", float_box(0, 0.5, 0.01)),
            ("cursor", "joystick_speed", "speed", "Cursor speed in screen px per second at full push", float_box(100, 6000, 100, 0)),
            ("cursor", "joystick_curve", "curve", "1 = linear, higher = slower and finer near the center", float_box(1, 4, 0.1)),
            ("cursor", "joystick_center_x", "center x", "Stick center as seen in the preview, 0 = left edge, 1 = right edge", float_box(0, 1, 0.05)),
            ("cursor", "joystick_center_y", "center y", "Stick center, 0 = top edge, 1 = bottom edge", float_box(0, 1, 0.05)),
            ("cursor", "joystick_radius", "radius", "Full push distance, share of the frame height", float_box(0.1, 1, 0.05)),
            "# GAMEPAD",
            [
                ("gamepad", "sticks", "sticks", "Always: a palm in view drives its stick / gesture: only while a gesture with stick checked is held / off: buttons only", choice(*STICK_MODES)),
                ("gamepad", "swap", "swap", "The left hand drives the right stick and the right hand the left one", QCheckBox()),
            ],
            [
                ("gamepad", "left_center_x", "left x", "Left stick center, 0 = your left edge, 1 = your right edge", float_box(0, 1, 0.05)),
                ("gamepad", "right_center_x", "right x", "Right stick center, 0 = your left edge, 1 = your right edge", float_box(0, 1, 0.05)),
            ],
            [
                ("gamepad", "center_y", "center y", "Both stick centers, 0 = top edge, 1 = bottom edge", float_box(0, 1, 0.05)),
                ("gamepad", "radius", "radius", "Full push distance, share of the frame height", float_box(0.05, 1, 0.05)),
            ],
            [
                ("gamepad", "deadzone", "deadzone", "Share of the radius around the center that does nothing", float_box(0, 0.9, 0.01)),
                ("gamepad", "curve", "curve", "1 = linear, higher = finer near the center", float_box(1, 4, 0.1)),
            ],
            "# VR",
            "## BODY",
            [
                ("vr", "shoulder_width", "shoulders", "Your shoulder width in meters, sets the scale of every move", float_box(0.2, 0.8, 0.01)),
                ("vr", "shoulder_height", "height", "Your shoulders above the floor in meters", float_box(0.5, 2.2, 0.01)),
            ],
            "## ARMS",
            [
                ("vr.arms", "left.upper", "left upper", "Shoulder to elbow in shoulder widths, all 0 = not calibrated", float_box(0, 3, 0.01, 3)),
                ("vr.arms", "left.fore", "fore", "Elbow to wrist in shoulder widths", float_box(0, 3, 0.01, 3)),
            ],
            [
                ("vr.arms", "right.upper", "right upper", "Shoulder to elbow in shoulder widths", float_box(0, 3, 0.01, 3)),
                ("vr.arms", "right.fore", "fore", "Elbow to wrist in shoulder widths", float_box(0, 3, 0.01, 3)),
            ],
            "## HEAD TURN",
            [
                ("vr", "head_center", "center", "Head turn while facing the screen", float_box(-1, 1, 0.005, 3)),
                ("vr", "turn_curve", "curve", "1 = linear, higher = finer near the center", float_box(1, 4, 0.1)),
            ],
            [
                ("vr", "turn_deadzone", "deadzone", "Head turn before the view starts turning", float_box(0, 0.5, 0.005, 3)),
                ("vr", "turn_full", "full", "Head turn for full turning speed", float_box(0.01, 1, 0.005, 3)),
            ],
            "## VMT",
            ("vr", "port", "port", "Where the vmt driver listens, 39570 unless changed in vmt manager", int_box(1, 65535)),
        ]),
        ("gestures", "How gestures are recognized and how steady they must be", [
            "# RECOGNITION",
            ("recognition", "max_distance", "max distance", "Farther than this from every sample counts as unknown", float_box(0.5, 5, 0.1)),
            ("recognition", "k", "k", "Neighbors that vote", int_box(1, 15)),
            ("recognition", "align_rotation", "ignore rotation", "Turn hands upright before comparing, a tilted hand still matches but gestures that differ only by direction merge", QCheckBox()),
            "# STABILITY",
            ("stability", "enter_frames", "enter frames", "Frames a gesture must hold before it switches", int_box(1, 30)),
            ("stability", "exit_frames", "exit frames", "Frames a gesture may be missing before it ends", int_box(1, 60)),
            ("stability", "min_confidence", "min confidence", "Share of neighbor votes needed to switch", float_box(0.2, 1, 0.05)),
            "# REPEAT",
            ("keyboard", "repeat_ms", "repeat ms", "Interval of repeated actions while a gesture is held", int_box(50, 3000)),
        ]),
        ("safety", "Locking and the stop key", [
            "# LOCK",
            ("safety", "lock", "enable lock", "Start locked, hold the unlock gesture to begin, lock again when the hand leaves", QCheckBox()),
            ("safety", "unlock_gesture", "unlock", "Hold this gesture to unlock control", choice(*gesture_names, names = True)),
            ("safety", "unlock_frames", "unlock frames", "Frames the unlock gesture must hold", int_box(1, 90)),
            ("safety", "lock_after", "lock after (s)", "Seconds without a hand before locking again, 0 = right away", float_box(0, 300, 1, 1)),
            "# STOP KEY",
            ("safety", "estop_hotkey", "stop key", "Turns output on / off from anywhere, like <ctrl>+<alt>+q; applies after restart", QLineEdit()),
        ]),
    ]

class WheelGuard(QObject):
    """the wheel scrolls the page unless the box under it was clicked first"""

    def eventFilter(self, obj, event) -> bool:
        if event.type() != QEvent.Type.Wheel or obj.hasFocus():
            return False

        area = obj.parent()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parent()
        if area is not None:
            QApplication.sendEvent(area.viewport(), event)  # the bar is hidden, the viewport still scrolls

        return True

class SettingsDialog(QDialog):
    """edits a copy of the config, validated before it is accepted"""

    def __init__(self, cfg: Config, gesture_names: list[str], parent = None, samples: SampleSet | None = None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.cfg = cfg
        self.gesture_names = gesture_names
        self.samples = samples
        self.rows = []
        self.opened = {}  # (section, name) -> value when the dialog opened
        self.reset_all = False  # the defaults button was used, gestures and gamepad buttons go back too
        self.labels = {}
        self._mode_card: QFrame | None = None  # the '# VR' card and the like for the running mode

        tabs = self._tabs(pages(gesture_names))
        self._wheel = WheelGuard(self)
        for box in tabs.findChildren(QAbstractSpinBox) + tabs.findChildren(QComboBox):
            box.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # the wheel alone never focuses it
            box.installEventFilter(self._wheel)
        self.resize(WIDTH, 620)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        defaults = buttons.addButton("Defaults", QDialogButtonBox.ButtonRole.ResetRole)
        defaults.clicked.connect(self._restore_defaults)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)

        widgets = {(section, name): widget for section, name, widget in self.rows}
        self._hands = widgets["detection", "hands"]
        self._control = widgets["detection", "control_hand"]
        self._control.currentIndexChanged.connect(lambda _: self._sync_hands(self._control.currentData()))
        self._sync_hands(self._control.currentData())

        lock = widgets["safety", "lock"]
        unlock_rows = [widgets["safety", "unlock_gesture"], widgets["safety", "unlock_frames"], widgets["safety", "lock_after"]]
        lock.toggled.connect(lambda on: [self._enable(w, on) for w in unlock_rows])
        lock.toggled.emit(lock.isChecked())

    def showEvent(self, event) -> None:
        """width is measured once shown, the style sheet and system font only size the boxes then"""
        for scroll in self.findChildren(QScrollArea):
            scroll.setMinimumWidth(scroll.widget().minimumSizeHint().width())
        self.setFixedWidth(max(WIDTH, self.minimumSizeHint().width()))  # only the height can be dragged
        super().showEvent(event)

    def _tabs(self, entries: list) -> QTabWidget:
        tabs = QTabWidget()
        for title, note, rows in entries:
            tabs.addTab(self._form(rows), caps(title))
            tabs.setTabToolTip(tabs.count() - 1, note)

        return tabs

    def _form(self, rows: list) -> QWidget:
        """each '# ' section is a card like the main window's, '## ' groups inside it sit under a divider"""
        page = QWidget()
        cards = QVBoxLayout(page)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(12)
        form = None
        for row in rows:
            if form is None or (isinstance(row, str) and row.startswith("# ")):
                card, form = self._card(row[2:] if isinstance(row, str) and row.startswith("# ") else "")
                cards.addWidget(card)
                if isinstance(row, str) and row[2:].lower() == self.cfg.app.mode:
                    self._mode_card = card
                if isinstance(row, str) and row.startswith("# "):
                    continue

            if isinstance(row, str):
                self._group(form, row[3:])
            elif isinstance(row, list):
                self._add_pair(form, *row)
            else:
                section, name, label, tip, widget = row
                self._add_field(section, name, tip, widget)
                form.addRow(caps(label), widget)
                self._label(widget, form.labelForField(widget), indent = True)
        cards.addStretch(1)  # short tabs keep their cards packed at the top

        scroll = QScrollArea()  # modes holds three sections, taller than the dialog; the wheel scrolls, no bar
        scroll.setWidget(page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        if self._mode_card is not None and self._mode_card.parent() is page:
            card = self._mode_card
            QTimer.singleShot(0, lambda: scroll.verticalScrollBar().setValue(card.y()))  # modes opens at the running mode, once laid out

        return scroll

    def _card(self, title: str) -> tuple[QFrame, QFormLayout]:
        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        form.setContentsMargins(14, 12, 14, 14)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)
        if title:
            label = QLabel(title)
            label.setProperty("role", "section")
            form.addRow(label)

        return card, form

    def _group(self, form: QFormLayout, title: str) -> None:
        """a divider unless the group opens the card, then its name"""
        if form.rowCount() > 1:
            line = QFrame()
            line.setObjectName("divider")
            line.setFixedHeight(1)
            form.addRow(line)

        label = QLabel(title)
        label.setProperty("role", "group")
        if title == "ARMS" and not self.cfg.vr.arms:
            label.setText("ARMS  ·  NOT CALIBRATED")
            label.setToolTip("Calibrate in the main window measures both arms; all 0 = not calibrated")
        form.addRow(label)

    def _add_field(self, section: str, name: str, tip: str, widget) -> None:
        old = read_field(self.cfg, section, name)
        set_value(widget, old)
        widget.setToolTip(tip)
        self.rows.append((section, name, widget))
        self.opened[section, name] = get_value(widget, old)  # as the widget shows it, rounding included

    def _label(self, widget, label: QLabel, indent: bool = False) -> None:
        """indent: a row label in the first column, set in from the headings above it"""
        if indent:
            label.setIndent(INDENT)
        label.setToolTip(widget.toolTip())
        self.labels[widget] = label

    def _add_pair(self, form: QFormLayout, first, second) -> None:
        """two short fields on one line, the first label stays in the form's label column"""
        line = QHBoxLayout()
        line.setContentsMargins(0, 0, 0, 0)
        for i, (section, name, label, tip, widget) in enumerate((first, second)):
            self._add_field(section, name, tip, widget)
            if i:
                text = QLabel(caps(label))
                text.setMinimumWidth(44)  # second boxes line up across lines
                line.addSpacing(12)
                line.addWidget(text)
                self._label(widget, text)
            line.addWidget(widget, 1)

        holder = QWidget()
        holder.setObjectName("pair")
        holder.setLayout(line)
        holder.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)  # a short tab must not stretch it
        form.addRow(caps(first[2]), holder)
        self._label(first[4], form.labelForField(holder), indent = True)

    def _sync_hands(self, control: str) -> None:
        """one hand controls; the runner still detects two internally to find it"""
        locked = control != "any"
        if locked:
            pick(self._hands, 1)

        self._enable(self._hands, not locked)
        self._hands.setToolTip(f"Only the {control} hand controls" if locked else "How many hands to detect")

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
        if QMessageBox.question(self, "Defaults", text) != QMessageBox.StandardButton.Yes:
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
            QMessageBox.warning(self, "Settings", str(e))
            return

        warnings = new_warnings(self.cfg, new, self.gesture_names) + self._rotation_warnings(new)
        if confirm_warnings(self, "Settings", warnings):
            super().accept()
