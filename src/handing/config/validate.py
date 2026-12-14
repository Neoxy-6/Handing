from pynput.keyboard import HotKey

from handing.config.keys import SIDES, split_key
from handing.config.schema import APP_MODES, CONTROL_HANDS, DIRECTIONS, MODES, PAD_BUTTONS, PAD_TRIGGERS, POINTS, STICK_MODES, STYLES_FOR, VR_INPUTS, Config
from handing.output.macro import check_action, parse_macro

def _one_of(value, options, where: str) -> None:
    if value not in options:
        raise ValueError(f"{where} must be one of {', '.join(map(str, options))}, got {value!r}")

def _positive(value, where: str) -> None:
    if value <= 0:
        raise ValueError(f"{where} must be > 0, got {value!r}")

def _share(value, where: str) -> None:
    if not 0 <= value <= 1:
        raise ValueError(f"{where} must be in [0, 1], got {value!r}")

def validate(config: Config) -> None:
    """raise ValueError with the config path of the first problem"""
    _one_of(config.app.mode, APP_MODES, "app.mode")
    _one_of(config.detection.hands, (1, 2), "detection.hands")
    _one_of(config.detection.control_hand, CONTROL_HANDS, "detection.control_hand")

    _positive(config.recognition.k, "recognition.k")
    _positive(config.recognition.max_distance, "recognition.max_distance")
    _positive(config.stability.enter_frames, "stability.enter_frames")
    _positive(config.stability.exit_frames, "stability.exit_frames")
    _positive(config.safety.unlock_frames, "safety.unlock_frames")
    if config.safety.lock_after < 0:
        raise ValueError(f"safety.lock_after must be >= 0, got {config.safety.lock_after!r}")
    _positive(config.keyboard.repeat_ms, "keyboard.repeat_ms")
    _positive(config.cursor.joystick_speed, "cursor.joystick_speed")
    _positive(config.cursor.joystick_curve, "cursor.joystick_curve")
    _positive(config.cursor.joystick_radius, "cursor.joystick_radius")
    for axis in ("x", "y"):
        value = getattr(config.cursor, f"joystick_center_{axis}")
        if not 0 <= value <= 1:
            raise ValueError(f"cursor.joystick_center_{axis} must be in [0, 1], got {value!r}")
    if not 0 <= config.cursor.joystick_deadzone < 1:
        raise ValueError(f"cursor.joystick_deadzone must be in [0, 1), got {config.cursor.joystick_deadzone!r}")

    try:
        HotKey.parse(config.safety.estop_hotkey)
    except ValueError as e:
        raise ValueError(f"safety.estop_hotkey: bad key '{e}', write it like <ctrl>+<alt>+q") from None

    macros = {}
    for name, steps in config.macros.items():
        try:
            macros[name] = parse_macro(steps)
        except ValueError as e:
            raise ValueError(f"macros.{name}: {e}") from None

    unlock = config.gestures.get(config.safety.unlock_gesture)
    if config.safety.lock and unlock and unlock.mode == "lock":
        raise ValueError(f"safety.unlock_gesture '{config.safety.unlock_gesture}' is set to lock mode, it could never unlock")

    for name, g in config.gestures.items():
        where = f"gestures.{name}"
        if "@" in name and split_key(name)[1] not in SIDES:
            raise ValueError(f"{where}: the part after @ must be left or right")

        _one_of(g.mode, MODES, f"{where}.mode")
        _one_of(g.point, POINTS, f"{where}.point")
        if g.mode in STYLES_FOR:
            _one_of(g.style, STYLES_FOR[g.mode], f"{where}.style")

        if g.mode == "action" and not g.action:
            raise ValueError(f"{where}.action is required for action mode")

        if g.mode == "trigger" and not any(getattr(g, d) for d in DIRECTIONS):
            raise ValueError(f"{where} needs at least one of {', '.join(DIRECTIONS)}")

        actions = [g.action] + [getattr(g, d) for d in DIRECTIONS]
        for action in filter(None, actions):
            try:
                check_action(action, macros)
            except ValueError as e:
                raise ValueError(f"{where}: {e}") from None

    _gamepad(config)
    _vr(config)

def _gamepad(config: Config) -> None:
    pad = config.gamepad
    _one_of(pad.sticks, STICK_MODES, "gamepad.sticks")
    for name in ("left_center_x", "right_center_x", "center_y"):
        _share(getattr(pad, name), f"gamepad.{name}")
    _positive(pad.radius, "gamepad.radius")
    _positive(pad.curve, "gamepad.curve")
    if not 0 <= pad.deadzone < 1:
        raise ValueError(f"gamepad.deadzone must be in [0, 1), got {pad.deadzone!r}")

    if not isinstance(pad.bindings, dict):
        raise ValueError("gamepad.bindings must map gestures to buttons, like fist@right: RT")

    for key, binding in pad.bindings.items():
        where = f"gamepad.bindings.{key}"
        if "@" in str(key) and split_key(str(key))[1] not in SIDES:
            raise ValueError(f"{where}: the part after @ must be left or right")

        if binding.button is None and not binding.stick:
            raise ValueError(f"{where} needs a button or stick: true")
        if binding.button is not None:
            _one_of(binding.button, PAD_BUTTONS + PAD_TRIGGERS, f"{where}.button" if binding.repeat or binding.stick else where)

def _vr(config: Config) -> None:
    vr = config.vr
    if not 0 < vr.port < 65536:
        raise ValueError(f"vr.port must be 1..65535, got {vr.port!r}")
    for name in ("shoulder_width", "shoulder_height", "turn_full", "turn_curve"):
        _positive(getattr(vr, name), f"vr.{name}")
    if not 0 <= vr.turn_deadzone < vr.turn_full:
        raise ValueError(f"vr.turn_deadzone must be in [0, turn_full), got {vr.turn_deadzone!r}")

    for side, arm in vr.arms.items():
        _one_of(side, SIDES, "vr.arms")
        _positive(arm.upper, f"vr.arms.{side}.upper")
        _positive(arm.fore, f"vr.arms.{side}.fore")
    if vr.arms and set(vr.arms) != set(SIDES):
        raise ValueError("vr.arms needs both left and right, or neither to calibrate again")

    if not isinstance(vr.bindings, dict):
        raise ValueError("vr.bindings must map gestures to inputs, like fist: grip")

    for key, binding in vr.bindings.items():
        where = f"vr.bindings.{key}"
        if "@" in str(key) and split_key(str(key))[1] not in SIDES:
            raise ValueError(f"{where}: the part after @ must be left or right")
        _one_of(binding.input, VR_INPUTS, f"{where}.input" if binding.repeat else where)
