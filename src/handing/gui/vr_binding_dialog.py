from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QLabel, QVBoxLayout

from handing.config.keys import SIDES, resolve
from handing.config.schema import VR_INPUTS, Config, VrBinding

NONE = "-"

class VrBindingDialog(QDialog):
    """what each hand's controller holds while that hand shows one gesture"""

    def __init__(self, cfg: Config, name: str, parent = None):
        super().__init__(parent)
        self.setWindowTitle(f"vr: {name}")
        self.inputs: dict[str, QComboBox] = {}
        self.repeats: dict[str, QCheckBox] = {}
        bindings = cfg.vr.bindings

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        for col, text in ((1, "input"), (2, "repeat")):
            head = QLabel(text)
            head.setProperty("role", "muted")
            grid.addWidget(head, 0, col)

        for row, side in enumerate(SIDES, 1):
            binding = bindings.get(resolve(bindings, name, side))
            box = QComboBox()
            box.addItems([NONE, *VR_INPUTS])
            box.setCurrentText(binding.input if binding and binding.input else NONE)
            box.setMinimumWidth(120)
            repeat = QCheckBox()
            repeat.setChecked(bool(binding and binding.repeat))
            repeat.setToolTip(f"press and release every {cfg.keyboard.repeat_ms} ms while held, set in settings > gestures > repeat ms")
            box.currentTextChanged.connect(lambda text, r = repeat: r.setEnabled(text != NONE))
            repeat.setEnabled(box.currentText() != NONE)

            grid.addWidget(QLabel(side), row, 0)
            grid.addWidget(box, row, 1)
            grid.addWidget(repeat, row, 2, Qt.AlignmentFlag.AlignCenter)
            self.inputs[side], self.repeats[side] = box, repeat

        hint = QLabel("each hand presses on its own controller, turning the head drives the right thumbstick")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)

        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        ok.accepted.connect(self.accept)
        ok.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(14)
        layout.addLayout(grid)
        layout.addWidget(hint)
        layout.addWidget(ok)

    def result_bindings(self) -> dict[str, VrBinding | None]:
        """side -> binding, None where the hand does nothing"""
        out = {}
        for side in SIDES:
            text = self.inputs[side].currentText()
            out[side] = VrBinding(text, self.repeats[side].isChecked()) if text != NONE else None

        return out
