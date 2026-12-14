from dataclasses import dataclass

import numpy as np

from handing.config import loader
from handing.config.schema import ArmSize, Config
from handing.control.states import State, Status
from handing.core import paths
from handing.core.types import Body, Hand, HandFrame
from handing.detection.body import BodyLandmarker
from handing.input.preprocess import to_rgb
from handing.pipeline.capture import Capture
from handing.pipeline.dual import DualTracker, Side
from handing.recognition.classifier import Classifier
from handing.recognition.samples import SampleSet
from handing.vr.arm import Calibration, Reach
from handing.vr.head import HeadTurn, TurnCalibration, turn
from handing.vr.mapping import VrMapper, VrState
from handing.vr.pose import ControllerPose, PoseTracker
from handing.vr.space import Space

CALIBRATION_WAIT_MS = 10_000  # a calibrate request not started by then is dropped

def framing_hint(body: Body) -> str:
    """what the user must change before vr can track, empty when ready"""
    if not body.arms:
        return "no body: head and shoulders must be in view"

    hidden = [side for side, arm in body.arms.items() if not arm.seen()]
    if hidden:
        return f"{' and '.join(hidden)} arm not fully seen: move back until elbows are in view"

    return ""

@dataclass(frozen = True)
class VrTick:
    frame: np.ndarray  # bgr, resized to camera.width
    hands: HandFrame
    sides: dict[str, Side]
    body: Body
    hint: str  # what to do now, empty while tracking
    poses: dict[str, ControllerPose] | None  # None until calibrated or while calibrating
    reach: dict[str, float] | None
    state: VrState  # what was sent, before the emergency stop
    head_raw: float  # head turn from straight ahead, for tuning
    notice: str = ""  # one frame message, like where the calibration was saved

    @property
    def hand(self) -> Hand | None:
        """first hand in view, recording uses it"""
        return next((s.hand for s in self.sides.values() if s.hand), None)

    @property
    def status(self) -> Status:
        """standby until tracking, active while an input is held or the head turns"""
        if self.poses is None or not self.body.arms:
            return Status(State.STANDBY)

        parts = sorted(set().union(*self.state.held.values())) + (["turn"] if self.state.turn else [])
        if parts:
            return Status(State.ACTIVE, " + ".join(parts))

        return Status(State.IDLE)

class VrRunner:
    """capture -> body and hands -> controller poses and inputs -> vmt, one frame per step()"""

    def __init__(self, cfg: Config, out, samples: SampleSet):
        self.cfg = cfg
        self.out = out  # vmt.VmtSender or vmt.DryVr
        self.capture = Capture(cfg, 2)
        self.mirrored = cfg.camera.frame_mirrored
        self.body = BodyLandmarker(paths.model_path("pose_landmarker_lite.task"), cfg.detection.min_confidence, self.mirrored)

        rec = cfg.recognition
        self.classifier = Classifier(samples, rec.k, rec.max_distance, rec.align_rotation)
        self.tracker = DualTracker(cfg, self.classifier)
        self.arms_cal: Calibration | None = None
        self.turn_cal: TurnCalibration | None = None
        self.turns: list[float] = []  # head while the arms calibrate, straight ahead
        self._want_calibration: int | None = None  # when calibrate() was asked, 0 until the next frame
        self.rebuild_control()

    def rebuild_control(self) -> None:
        """apply changed vr settings or bindings"""
        vr = self.cfg.vr
        self.mapper = VrMapper(vr.bindings, self.cfg.keyboard.repeat_ms)
        self.space = Space(vr.shoulder_width, vr.shoulder_height, self.mirrored)
        self.reach, self.poses, self.head = None, None, None
        if vr.arms:
            self.reach, self.poses = Reach(vr.arms), PoseTracker(self.space, vr.arms)
            self.head = HeadTurn(vr.head_center, self.mirrored, vr.turn_deadzone, vr.turn_full, vr.turn_curve)

    def calibrate(self) -> None:
        """starts as soon as the whole upper body is in view, gives up after CALIBRATION_WAIT_MS"""
        self._want_calibration = 0

    def step(self) -> VrTick | None:
        """None when the camera gave no frame"""
        read = self.capture.read()
        if read is None:
            return None

        frame, hands = read
        self.capture.saw_hand()  # pose needs every frame, never idle
        body = self.body.detect(to_rgb(frame), hands.timestamp_ms)
        sides = self.tracker.update(hands)
        hint = framing_hint(body)
        notice = ""

        if self._want_calibration is not None:
            waited = hands.timestamp_ms - (self._want_calibration or hands.timestamp_ms)
            self._want_calibration = self._want_calibration or hands.timestamp_ms
            if not hint:
                self._want_calibration = None
                self.arms_cal, self.turn_cal, self.turns = Calibration(), None, []
            elif waited > CALIBRATION_WAIT_MS:
                self._want_calibration = None
                notice = "calibration canceled: the whole upper body was not in view"
            else:
                hint = f"waiting to calibrate, {hint}"

        if self.arms_cal or self.turn_cal:
            hint, notice = self._calibrate(body, hint)
        elif self.reach is None and not hint:
            hint = "calibrate first"

        if self.reach is None or self.arms_cal or self.turn_cal:
            self.out.send_inputs(VrState())
            return VrTick(frame, hands, sides, body, hint, None, None, VrState(), 0.0, notice)

        reach = self.reach.update(body)
        poses = self.poses.update(body, {side: s.hand for side, s in sides.items()}, reach)
        state = self.mapper.update(sides, self.head.update(body), body.timestamp_ms)
        self.out.send(poses)
        self.out.send_inputs(state)

        return VrTick(frame, hands, sides, body, hint, poses, reach, state, self.head.raw, notice)

    def _calibrate(self, body: Body, hint: str) -> tuple[str, str]:
        """arms out sideways, then the head right and left; saved to the config when done"""
        vr = self.cfg.vr
        if self.arms_cal:
            self.arms_cal.add(body)
            t = turn(body, self.mirrored)
            if t is not None:
                self.turns.append(t)
            if self.arms_cal.done:
                vr.arms = {side: ArmSize(round(a.upper, 3), round(a.fore, 3)) for side, a in self.arms_cal.result().items()}
                vr.head_center = round(float(np.median(self.turns)), 3) if self.turns else 0.0
                self.arms_cal, self.turn_cal = None, TurnCalibration(vr.head_center, self.mirrored)

            return hint or f"face the screen, hold both arms straight out sideways {self.arms_cal.progress if self.arms_cal else 1:.0%}", ""

        if not self.turn_cal.add(body):
            return hint or "face the camera with head and shoulders in view, the timer waits", ""
        if not self.turn_cal.done:
            return f"turn your head slowly right, then left, as far as you still see the screen {self.turn_cal.progress:.0%}", ""

        turn_range = self.turn_cal.result()
        if turn_range:
            vr.turn_deadzone, vr.turn_full = (round(v, 3) for v in turn_range)
        self.turn_cal = None
        loader.save(self.cfg)
        self.rebuild_control()
        head = f"turn {vr.turn_deadzone} .. {vr.turn_full}" if turn_range else "head hardly turned, turn range kept"

        return hint, f"saved to {paths.config_path()}: arms {vr.arms}, head center {vr.head_center:+.3f}, {head}"

    def open(self) -> None:
        self.capture.open()

    def close(self) -> None:
        self.out.close()
        self.body.close()
        self.capture.close()

    def __enter__(self) -> "VrRunner":
        self.open()
        return self

    def __exit__(self, *_) -> None:
        self.close()