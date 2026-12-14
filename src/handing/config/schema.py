from dataclasses import dataclass, field

MODES = ("mouse", "drag", "scroll", "lock", "trigger", "action")
STYLES_FOR = {  # modes that take a style, first one is the default
    "mouse": ("joystick", "relative"),
}
STYLED = tuple(STYLES_FOR)
POINTS = ("palm", "index")
POINTED = ("mouse", "drag", "scroll", "trigger")  # modes that follow a point on the hand
CONTROL_HANDS = ("any", "left", "right")
DIRECTIONS = ("left", "right", "up", "down")
APP_MODES = ("standard", "gamepad", "vr")
PAD_BUTTONS = ("A", "B", "X", "Y", "LB", "RB", "BACK", "START", "LS", "RS", "UP", "DOWN", "LEFT", "RIGHT")
PAD_TRIGGERS = ("LT", "RT")
STICK_MODES = ("always", "gesture", "off")
VR_INPUTS = ("trigger", "grip", "A", "B", "system")

@dataclass
class AppConfig:
    mode: str = "standard"  # standard: mouse and keyboard, gamepad: a virtual xbox controller, vr: steamvr controllers through vmt

@dataclass
class CameraConfig:
    index: int = 0
    width: int = 640
    idle_fps: int = 8  # frames per second while no hand is seen, 0 = never slow down
    mirrored: bool = False  # the driver already flips the frame like a mirror
    flip: bool = True  # flip the frame ourselves, so the preview reads like a mirror

    @property
    def frame_mirrored(self) -> bool:
        """whether the frame the pipeline sees is a mirror image"""
        return self.mirrored != self.flip

@dataclass
class DetectionConfig:
    hands: int = 1
    min_confidence: float = 0.5
    control_hand: str = "any"  # left / right ignores the other hand, detection then always looks for two

@dataclass
class RecognitionConfig:
    k: int = 5
    max_distance: float = 2.0
    align_rotation: bool = True  # turn poses upright before comparing, gestures that differ only by direction merge

@dataclass
class StabilityConfig:
    enter_frames: int = 4
    exit_frames: int = 6
    min_confidence: float = 0.8

@dataclass
class CursorConfig:
    min_cutoff: float = 0.5
    beta: float = 0.015
    joystick_deadzone: float = 0.1  # share of the stick radius that does nothing
    joystick_speed: float = 600.0  # screen px per second at full push
    joystick_curve: float = 1.5  # 1 = linear, higher = finer near the center
    joystick_center_x: float = 0.5  # as seen in the preview, 0 = left edge
    joystick_center_y: float = 0.3  # 0 = top edge
    joystick_radius: float = 0.2  # share of the frame height for full push

@dataclass
class SafetyConfig:
    estop_hotkey: str = "<ctrl>+<alt>+q"
    lock: bool = False  # start locked, need the unlock gesture, lock again after the hand leaves
    lock_after: float = 5.0  # seconds without a hand before locking again
    unlock_gesture: str = "point"
    unlock_frames: int = 15

@dataclass
class MouseConfig:
    sensitivity: float = 1.5
    deadzone: float = 0.2  # camera px per frame, after smoothing

@dataclass
class KeyboardConfig:
    repeat_ms: int = 300

@dataclass
class UiConfig:
    overlay: bool = True  # status pill while the main window is hidden
    help: bool = True  # tooltips explain every control, the ? button in the main window

@dataclass
class GestureConfig:
    mode: str
    style: str = "relative"  # mouse: relative or joystick, see STYLES_FOR
    point: str = "palm"  # part of the hand the mode follows, see POINTED
    sensitivity: float = 1.0  # scroll
    threshold: float = 0.15  # trigger, fraction of frame width
    left: str | None = None
    right: str | None = None
    up: str | None = None
    down: str | None = None
    action: str | None = None  # action mode
    repeat: bool = False  # action mode, re-run while held

@dataclass
class PadBinding:
    button: str | None = None  # see PAD_BUTTONS and PAD_TRIGGERS
    repeat: bool = False  # press and release every keyboard.repeat_ms while the gesture is held
    stick: bool = False  # with sticks: gesture, the palm drives the stick only while this gesture is held

def default_bindings() -> dict[str, PadBinding]:
    """no buttons, every game wants its own; point marks the stick gestures for when sticks is switched to gesture"""
    return {
        "point@left": PadBinding(stick = True),
        "point@right": PadBinding(stick = True),
    }

@dataclass
class VrBinding:
    input: str | None = None  # see VR_INPUTS, sent to the controller of the hand that makes the gesture
    repeat: bool = False  # press and release every keyboard.repeat_ms while the gesture is held

def default_vr_bindings() -> dict[str, VrBinding]:
    return {
        "fist": VrBinding("grip"),
        "point": VrBinding("trigger"),
        "peace": VrBinding("A"),
    }

@dataclass(frozen = True)
class ArmSize:
    upper: float  # shoulder -> elbow, in shoulder widths
    fore: float  # elbow -> wrist, in shoulder widths

@dataclass
class VrConfig:
    port: int = 39570  # vmt driver
    shoulder_width: float = 0.40  # meters, sets the scale of everything
    shoulder_height: float = 1.45  # meters above the floor
    arms: dict[str, ArmSize] = field(default_factory = dict)  # left / right, from calibration or typed in, empty = calibrate first
    head_center: float = 0.0  # head turn while facing the screen, from calibration
    turn_deadzone: float = 0.03  # head turn (shoulder widths) before the view starts turning
    turn_full: float = 0.12  # head turn for full speed
    turn_curve: float = 1.5  # 1 = linear, higher = finer near the center
    bindings: dict[str, VrBinding] = field(default_factory = default_vr_bindings)  # gesture key -> input held on that hand's controller

@dataclass
class GamepadConfig:
    sticks: str = "always"  # always: a palm in view drives its stick / gesture: only during gestures bound with stick / off
    swap: bool = False  # the left hand drives the right stick and the right hand the left one
    left_center_x: float = 0.3  # stick centers, 0 = the user's left edge whether or not the frame is flipped, about shoulder width apart
    right_center_x: float = 0.7
    center_y: float = 0.5  # 0 = top edge
    radius: float = 0.15  # share of the frame height for full push, small so the wrist does the work
    deadzone: float = 0.25  # share of the radius, hands drift more than thumbs
    curve: float = 1.5  # 1 = linear, higher = finer near the center
    bindings: dict[str, PadBinding] = field(default_factory = default_bindings)  # gesture key -> what that hand does while the gesture is held

def default_gestures() -> dict[str, GestureConfig]:
    return {
        "point": GestureConfig("mouse", style = "joystick", point = "index"),
        "fist": GestureConfig("scroll"),
        "peace": GestureConfig("action", action = "click:left"),
    }

@dataclass
class Config:
    app: AppConfig = field(default_factory = AppConfig)
    camera: CameraConfig = field(default_factory = CameraConfig)
    detection: DetectionConfig = field(default_factory = DetectionConfig)
    recognition: RecognitionConfig = field(default_factory = RecognitionConfig)
    stability: StabilityConfig = field(default_factory = StabilityConfig)
    cursor: CursorConfig = field(default_factory = CursorConfig)
    safety: SafetyConfig = field(default_factory = SafetyConfig)
    mouse: MouseConfig = field(default_factory = MouseConfig)
    keyboard: KeyboardConfig = field(default_factory = KeyboardConfig)
    ui: UiConfig = field(default_factory = UiConfig)
    macros: dict[str, list] = field(default_factory = dict)  # raw steps, see output/macro.py
    gestures: dict[str, GestureConfig] = field(default_factory = default_gestures)
    gamepad: GamepadConfig = field(default_factory = GamepadConfig)
    vr: VrConfig = field(default_factory = VrConfig)
