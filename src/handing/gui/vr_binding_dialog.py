from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QLabel, QVBoxLayout

from handing.config.keys import SIDES, resolve
from handing.config.schema import VR_INPUTS, Config, VrBinding
from handing.gui.style import caps, fill, pick

NONE = "-"

class VrBindingDialog(QDialog):
    """what each hand's controller holds while that hand shows one gesture"""

    def __init__(self, cfg: Config, name: str, parent = None):
        super().__init__(parent)
        self.setWindowTitle(f"VR: {name}")
        self.inputs: dict[str, QComboBox] = {}
        self.repeats: dict[str, QCheckBox] = {}
        bindings = cfg.vr.bindings

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        for col, text in ((1, "input"), (2, "repeat")):
            head = QLabel(caps(text))
            head.setProperty("role", "muted")
            grid.addWidget(head, 0, col)

        for row, side in enumerate(SIDES, 1):
            binding = bindings.get(resolve(bindings, name, side))
            box = QComboBox()
            fill(box, [NONE, *VR_INPUTS])
            pick(box, binding.input if binding and binding.input else NONE)
            box.setMinimumWidth(120)
            box.setToolTip(f"Input this hand's controller holds while it shows '{name}'; turning the head drives the right thumbstick")
            repeat = QCheckBox()
            repeat.setChecked(bool(binding and binding.repeat))
            repeat.setToolTip(f"Press and release every {cfg.keyboard.repeat_ms} ms while held, set in Settings > Gestures > Repeat ms")
            box.currentIndexChanged.connect(lambda _, b = box, r = repeat: r.setEnabled(b.currentData() != NONE))
            repeat.setEnabled(box.currentData() != NONE)

            grid.addWidget(QLabel(caps(side)), row, 0)
            grid.addWidget(box, row, 1)
            grid.addWidget(repeat, row, 2, Qt.AlignmentFlag.AlignCenter)
            self.inputs[side], self.repeats[side] = box, repeat


        ok = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        ok.accepted.connect(self.accept)
        ok.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(14)
        layout.addLayout(grid)
        layout.addWidget(ok)

    def result_bindings(self) -> dict[str, VrBinding | None]:
        """side -> binding, None where the hand does nothing"""
        out = {}
        for side in SIDES:
            text = self.inputs[side].currentData()
            out[side] = VrBinding(text, self.repeats[side].isChecked()) if text != NONE else None

        return out
