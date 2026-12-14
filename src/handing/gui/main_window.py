from PySide6.QtCore import QEvent, QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget

from handing.gui.frame_view import FrameView
from handing.gui.gesture_panel import GesturePanel
from handing.gui.mode_switch import ModeSwitch
from handing.control.modes.build import control_center, stick_area
from handing.config.schema import STYLED
from handing.control.states import State
from handing.features import anchor
from handing.gamepad.mapping import Mapper
from handing.gamepad.runner import GamepadTick
from handing.drawing.render import IDLE_STICK_COLOR, STICK_COLOR, draw_hands, draw_stick, draw_vr
from handing.gui.settings_dialog import SettingsDialog
from handing.gui.status_card import StatusCard
from handing.gui.style import set_role
from handing.gui.worker import Worker
from handing.vr.runner import VrTick

def pretty_hotkey(hotkey: str) -> str:
    """'<ctrl>+<alt>+q' -> 'Ctrl+Alt+Q'"""
    return "+".join(k.strip("<>").capitalize() for k in hotkey.split("+"))

class MainWindow(QMainWindow):
    visibility_changed = Signal(bool)
    quit_requested = Signal()

    def __init__(self, worker: Worker):
        super().__init__()
        self.setWindowTitle("Handing")
        self.resize(960, 540)

        self.worker = worker
        self.quitting = False  # set before QApplication.quit so close really closes
        self.view = FrameView()
        self.mode = ModeSwitch(worker.cfg.app.mode)
        self.mode.picked.connect(worker.set_mode)
        self.status = StatusCard(worker.cfg)
        self.output = QPushButton()
        self.output.setCheckable(True)
        self.output.setMinimumHeight(36)

        self.calibrate = QPushButton("calibrate")
        self.calibrate.setMinimumHeight(36)
        self.calibrate.setToolTip("stand back so head, shoulders and elbows are in view, then follow the text in the preview")
        self.calibrate.clicked.connect(worker.calibrate)

        settings = QPushButton("settings")
        settings.setMinimumHeight(36)
        settings.clicked.connect(self.open_settings)
        hint = QLabel(f"{pretty_hotkey(worker.cfg.safety.estop_hotkey)}  on / off")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)

        bottom = QHBoxLayout()
        bottom.addWidget(settings, 1)
        bottom.addWidget(self.output, 1)

        side = QVBoxLayout()
        side.setSpacing(10)
        side.addWidget(self.mode)
        side.addWidget(self.status)
        side.addWidget(GesturePanel(worker), 1)
        side.addWidget(hint)
        side.addWidget(self.calibrate)
        side.addLayout(bottom)

        panel = QWidget()
        panel.setFixedWidth(300)
        panel.setLayout(side)

        root = QHBoxLayout()
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        root.addWidget(self.view, 1)
        root.addWidget(panel)

        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

        self.output.toggled.connect(worker.set_output)
        worker.output_changed.connect(self.on_output_changed)
        worker.mode_changed.connect(self.mode.show_mode)
        worker.mode_changed.connect(self.on_mode_changed)
        self.on_mode_changed(worker.cfg.app.mode)
        worker.tick.connect(self.on_tick)
        worker.failed.connect(self.on_failed)
        self.on_output_changed(False)

    def on_tick(self, tick) -> None:
        if not self.isVisible():
            return

        frame = draw_hands(tick.frame.copy(), tick.hands)
        if isinstance(tick, GamepadTick):
            self._draw_pad(frame, tick)
        elif isinstance(tick, VrTick):
            draw_vr(frame, tick, self.worker.cfg.camera.frame_mirrored)
        else:
            self._draw_stick(frame, tick)
        self.view.show_frame(frame)
        self.status.update_tick(tick)

    def _draw_stick(self, frame, tick) -> None:
        """show the joystick guide while a joystick gesture runs"""
        cfg = self.worker.cfg
        g = cfg.gestures.get(tick.status.gesture or "")
        if tick.status.state != State.ACTIVE or g is None or g.style != "joystick" or g.mode not in STYLED:
            return

        center, radius = stick_area(cfg)
        point = anchor.of(tick.hand, g.point) * (tick.hands.width, tick.hands.height) if tick.hand else None
        draw_stick(frame, center, radius, cfg.cursor.joystick_deadzone, point)

    def _draw_pad(self, frame, tick: GamepadTick) -> None:
        """a ring per hand, dim while that hand is not driving its stick; mapper centers are control px so they flip back like the cursor stick"""
        cfg = self.worker.cfg
        if cfg.gamepad.sticks == "off":
            return

        mapper = Mapper(cfg)
        for side, center in mapper.centers.items():
            point = tick.sides[side].point
            driving = side in tick.pad.driving
            point = control_center(cfg, point) if point is not None and driving else None
            draw_stick(frame, control_center(cfg, center), mapper.radius, cfg.gamepad.deadzone, point, STICK_COLOR if driving else IDLE_STICK_COLOR)

    def on_mode_changed(self, mode: str) -> None:
        self.calibrate.setVisible(mode == "vr")

    def on_output_changed(self, live: bool) -> None:
        self.output.blockSignals(True)
        self.output.setChecked(live)
        self.output.blockSignals(False)

        self.output.setText("ON" if live else "OFF")
        set_role(self.output, "danger" if live else "")

    def open_settings(self) -> None:
        samples = self.worker.editor.samples
        dialog = SettingsDialog(self.worker.cfg, samples.names, self, samples)
        if dialog.exec():
            apply = self.worker.reset_config if dialog.reset_all else self.worker.apply_config
            apply(dialog.result_config())

    def on_failed(self, message: str) -> None:
        QMessageBox.critical(self, "Handing", message)

    def showEvent(self, event) -> None:
        self.visibility_changed.emit(True)
        super().showEvent(event)

    def hideEvent(self, event) -> None:
        if not self.quitting:
            self.visibility_changed.emit(False)
        super().hideEvent(event)

    def changeEvent(self, event) -> None:
        """minimize hides to the tray"""
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            QTimer.singleShot(0, self.hide)

        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        """x quits the whole app, the tray does the cleanup"""
        if self.quitting:
            super().closeEvent(event)
            return

        event.ignore()
        self.quit_requested.emit()
