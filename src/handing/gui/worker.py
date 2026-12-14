import copy
import queue
from dataclasses import fields

from PySide6.QtCore import QThread, Signal

from handing.config import loader
from handing.config.schema import Config, GestureConfig
from handing.features.normalize import normalize
from handing.output.estop import EmergencyStop
from handing.output.keyboard import Keyboard
from handing.output.mouse import Mouse
from handing.pipeline.gesture_editor import GestureEditor
from handing.pipeline.runner import Runner, Tick
from handing.recognition.similarity import find_similar

class Worker(QThread):
    """runs the pipeline off the ui thread, output starts disabled; gesture edits are queued and applied here"""

    tick = Signal(object)  # pipeline.runner.Tick, gamepad.runner.GamepadTick or vr.runner.VrTick
    output_changed = Signal(bool)  # True when output is live
    mode_changed = Signal(str)  # app.mode, as soon as a switch is asked for
    samples_changed = Signal(object)  # dict gesture name -> sample count
    record_progress = Signal(int)
    record_finished = Signal(str, object, object)  # name, poses, recognition.similarity.Similar | None
    failed = Signal(str)
    notice = Signal(str)  # something worth telling once, like a stand-in camera

    def __init__(self, editor: GestureEditor):
        super().__init__()
        self.editor = editor
        self.cfg = editor.cfg
        self.estop = EmergencyStop(self.cfg.safety.estop_hotkey, on_change = lambda s: self.output_changed.emit(not s))
        self.estop.set_stopped(True)

        self._jobs: queue.Queue = queue.Queue()
        self._record_name: str | None = None
        self._record_count = 0
        self._poses: list = []
        self._restart = False
        self._notice = ""

    def set_output(self, live: bool) -> None:
        self.estop.set_stopped(not live)

    def set_mode(self, mode: str) -> None:
        """output goes off first so nothing moves the moment the other pipeline starts"""
        if mode == self.cfg.app.mode:
            return

        self.set_output(False)
        self.cfg.app.mode = mode  # right away, a settings dialog opened before the restart must not switch it back
        self.apply_config(copy.deepcopy(self.cfg))
        self.mode_changed.emit(mode)

    def record(self, name: str, count: int) -> None:
        self._jobs.put(lambda runner: self._start_record(name, count))

    def cancel_record(self) -> None:
        self._jobs.put(lambda runner: self._start_record(None, 0))

    def add_samples(self, name: str, poses: list) -> None:
        """called after the user reviewed a finished recording"""
        self._jobs.put(lambda runner: self._add(runner, name, poses))

    def reorder(self, names: list[str]) -> None:
        self._jobs.put(lambda runner: self.editor.reorder(names))

    def delete(self, name: str) -> None:
        self._jobs.put(lambda runner: self._edit(runner, self.editor.delete, name))

    def rename(self, old: str, new: str) -> None:
        self._jobs.put(lambda runner: self._edit(runner, self.editor.rename, old, new))

    def configure(self, name: str, gesture: GestureConfig | None) -> None:
        self._jobs.put(lambda runner: self._edit(runner, self.editor.set_gesture, name, gesture))

    def set_bindings(self, name: str, bindings: dict) -> None:
        """gamepad buttons of one gesture, side -> PadBinding or None"""
        self._jobs.put(lambda runner: self._edit(runner, self.editor.set_bindings, name, bindings))

    def set_vr_bindings(self, name: str, bindings: dict) -> None:
        """vr inputs of one gesture, side -> VrBinding or None"""
        self._jobs.put(lambda runner: self._edit(runner, self.editor.set_vr_bindings, name, bindings))

    def calibrate(self) -> None:
        """vr only, the runner asks the user to hold still in the preview"""
        self._jobs.put(lambda runner: getattr(runner, "calibrate", lambda: None)())

    def apply_config(self, new: Config) -> None:
        """global settings, the pipeline restarts so camera and detection changes apply too"""
        self._jobs.put(lambda runner: self._apply(new))

    def run(self) -> None:
        keyboard, mouse = Keyboard(self.estop), Mouse(self.estop)

        try:
            with self.estop:
                while not self.isInterruptionRequested():
                    self._restart = False
                    with self._runner(keyboard, mouse) as runner:
                        self._loop(runner)
        except Exception as e:
            self.failed.emit(str(e))

    def _runner(self, keyboard, mouse):
        """app.mode picks the pipeline, a restart picks again"""
        if self.cfg.app.mode == "gamepad":
            from handing.gamepad.pad import XboxPad
            from handing.gamepad.runner import GamepadRunner

            return GamepadRunner(self.cfg, XboxPad(self.estop), self.editor.samples)

        if self.cfg.app.mode == "vr":
            from handing.vr.runner import VrRunner
            from handing.vr.vmt import VmtSender

            return VrRunner(self.cfg, VmtSender(port = self.cfg.vr.port, estop = self.estop), self.editor.samples)

        return Runner(self.cfg, keyboard, mouse, self.editor.samples)

    def _loop(self, runner: Runner) -> None:
        self.samples_changed.emit(self.editor.counts())
        notice = runner.capture.camera.notice
        if notice and notice != self._notice:
            self.notice.emit(notice)  # once, not again on every settings restart
        self._notice = notice

        while not (self.isInterruptionRequested() or self._restart):
            while not self._jobs.empty():
                self._jobs.get()(runner)

            tick = runner.step()
            if tick:
                self._collect(runner, tick)
                self.tick.emit(tick)

    def stop(self) -> None:
        self.requestInterruption()
        self.wait(3000)

    def _start_record(self, name: str | None, count: int) -> None:
        self._record_name, self._record_count, self._poses = name, count, []

    def _collect(self, runner: Runner, tick: Tick) -> None:
        if self._record_name is None or tick.hand is None:
            return

        self._poses.append(normalize(tick.hand, tick.hands.width, tick.hands.height))
        self.record_progress.emit(len(self._poses))

        if len(self._poses) >= self._record_count:
            name, self._record_name = self._record_name, None
            rec = self.cfg.recognition
            similar = find_similar(self.editor.samples, name, self._poses, rec.k, rec.max_distance, align = rec.align_rotation)
            self.record_finished.emit(name, self._poses, similar)

    def _add(self, runner: Runner, name: str, poses: list) -> None:
        self.editor.add(name, poses)
        self._refresh(runner)

    def reset_config(self, new: Config) -> None:
        """everything but macros, gesture modes and gamepad buttons included; output goes off since the mode may change"""
        self.set_output(False)
        self._jobs.put(lambda runner: self._apply(new, keep = ("macros",)))
        self.mode_changed.emit(new.app.mode)

    def _apply(self, new: Config, keep: tuple[str, ...] = ("gestures", "macros")) -> None:
        for f in fields(Config):
            if f.name not in keep:
                setattr(self.cfg, f.name, getattr(new, f.name))

        loader.save(self.cfg)
        self._restart = True

    def _edit(self, runner: Runner, change, *args) -> None:
        change(*args)
        runner.rebuild_control()
        self._refresh(runner)

    def _refresh(self, runner: Runner) -> None:
        runner.classifier.update(self.editor.samples)
        self.samples_changed.emit(self.editor.counts())
