from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QLabel, QVBoxLayout

from handing.config.keys import SIDES, resolve
from handing.config.schema import PAD_BUTTONS, PAD_TRIGGERS, Config, PadBinding
from handing.gui.style import caps, fill, pick

NONE = "-"

class PadBindingDialog(QDialog):
    """what each hand does while it shows one gesture: hold a button, repeat it, drive its stick"""

    def __init__(self, cfg: Config, name: str, parent = None):
        super().__init__(parent)
        self.setWindowTitle(f"Gamepad: {name}")
        self.buttons: dict[str, QComboBox] = {}
        self.repeats: dict[str, QCheckBox] = {}
        self.sticks: dict[str, QCheckBox] = {}
        bindings = cfg.gamepad.bindings

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        for col, text in ((1, "button"), (2, "repeat"), (3, "stick")):
            head = QLabel(caps(text))
            head.setProperty("role", "muted")
            grid.addWidget(head, 0, col)

        for row, side in enumerate(SIDES, 1):
            binding = bindings.get(resolve(bindings, name, side))
            button = QComboBox()
            fill(button, [NONE, *PAD_TRIGGERS, *PAD_BUTTONS])
            pick(button, binding.button if binding and binding.button else NONE)
            button.setMinimumWidth(120)
            button.setToolTip(f"Gamepad button this hand holds while it shows '{name}'")
            repeat = QCheckBox()
            repeat.setChecked(bool(binding and binding.repeat))
            repeat.setToolTip(f"Press and release every {cfg.keyboard.repeat_ms} ms while held, set in Settings > Gestures > Repeat ms")
            button.currentIndexChanged.connect(lambda _, b = button, r = repeat: r.setEnabled(b.currentData() != NONE))
            repeat.setEnabled(button.currentData() != NONE)
            stick = QCheckBox()
            stick.setChecked(bool(binding and binding.stick))
            stick.setToolTip("This hand drives its stick while the gesture is held" + ("" if cfg.gamepad.sticks == "gesture" else "; only counts while Settings > Modes > GAMEPAD > Sticks is gesture"))

            grid.addWidget(QLabel(caps(side)), row, 0)
            grid.addWidget(button, row, 1)
            grid.addWidget(repeat, row, 2, Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(stick, row, 3, Qt.AlignmentFlag.AlignCenter)
            self.buttons[side], self.repeats[side], self.sticks[side] = button, repeat, stick


        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        ok.accepted.connect(self.accept)
        ok.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(14)
        layout.addLayout(grid)
        layout.addWidget(ok)

    def result_bindings(self) -> dict[str, PadBinding | None]:
        """side -> binding, None where the hand does nothing"""
        out = {}
        for side in SIDES:
            text = self.buttons[side].currentData()
            button = text if text != NONE else None
            stick = self.sticks[side].isChecked()
            out[side] = PadBinding(button, bool(button) and self.repeats[side].isChecked(), stick) if button or stick else None

        return out
