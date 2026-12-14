from dataclasses import asdict, fields
from pathlib import Path

import yaml

from handing.config.schema import ArmSize, Config, CursorConfig, GamepadConfig, GestureConfig, MouseConfig, PadBinding, VrBinding, VrConfig
from handing.config.validate import validate
from handing.core import paths

def _section(cls, raw: dict | None, where: str):
    """build a dataclass from a dict, missing keys keep defaults, unknown keys are errors"""
    raw = raw or {}
    raw = _migrate(cls, raw)
    known = {f.name for f in fields(cls)}
    unknown = set(raw) - known

    if unknown:
        raise ValueError(f"Unknown key(s) in {where}: {', '.join(sorted(unknown))}")

    for f in fields(cls):
        if f.name in raw and isinstance(f.type, type) and not _fits(raw[f.name], f.type):
            raise ValueError(f"{where}.{f.name} must be {f.type.__name__}, got {raw[f.name]!r}")

    return cls(**raw)

def _migrate(cls, raw: dict) -> dict:
    """read configs written by older versions"""
    if cls is GestureConfig and raw.get("mode") == "joystick":
        raw = {**raw, "mode": "mouse", "style": "joystick"}  # joystick used to be its own mode

    if cls is GestureConfig and raw.get("mode") in ("scroll", "drag"):
        raw = {k: v for k, v in raw.items() if k != "style"}  # these modes have no styles any more

    if cls is MouseConfig:
        raw = {k: v for k, v in raw.items() if k != "mode"}  # mouse.mode was never used, styles live on gestures

    if cls is GamepadConfig and isinstance(raw.get("sticks"), bool):
        raw = {**raw, "sticks": "always" if raw["sticks"] else "off"}  # sticks used to be on / off

    if cls is CursorConfig:
        dropped = ("joystick_scroll_speed", "point")  # joystick scrolling was dropped, point moved to each gesture
        raw = {k: v for k, v in raw.items() if k not in dropped}

    return raw

def _fits(value, kind: type) -> bool:
    if kind is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    return isinstance(value, kind)

def _with_point(raw: dict | None, point: str | None) -> dict | None:
    if not point or not raw or "point" in raw:
        return raw

    return {**raw, "point": point}

def _bindings(raw) -> dict:
    """'RT' or {button: A, repeat: true, stick: true} per gesture key, anything else is left for validate to reject"""
    if not isinstance(raw, dict):
        return raw

    out = {}
    for key, value in raw.items():
        where = f"gamepad.bindings.{key}"
        if isinstance(value, str):
            out[str(key)] = PadBinding(value)
        elif isinstance(value, dict):
            out[str(key)] = _section(PadBinding, value, where)
        else:
            raise ValueError(f"{where} must be a button like RT or {{button: A, repeat: true, stick: true}}, got {value!r}")

    return out

def _gamepad(raw: dict | None) -> GamepadConfig:
    raw = dict(raw or {})
    bindings = raw.pop("bindings", None)
    pad = _section(GamepadConfig, raw, "gamepad")
    if bindings is not None:  # missing or empty keeps the defaults
        pad.bindings = _bindings(bindings)

    return pad

def _vr_bindings(raw) -> dict:
    """'grip' or {input: A, repeat: true} per gesture key"""
    if not isinstance(raw, dict):
        return raw

    out = {}
    for key, value in raw.items():
        where = f"vr.bindings.{key}"
        if isinstance(value, str):
            out[str(key)] = VrBinding(value)
        elif isinstance(value, dict):
            out[str(key)] = _section(VrBinding, value, where)
        else:
            raise ValueError(f"{where} must be an input like grip or {{input: A, repeat: true}}, got {value!r}")

    return out

def _vr(raw: dict | None) -> VrConfig:
    raw = dict(raw or {})
    bindings, arms = raw.pop("bindings", None), raw.pop("arms", None)
    vr = _section(VrConfig, raw, "vr")
    if bindings is not None:
        vr.bindings = _vr_bindings(bindings)
    if not isinstance(arms or {}, dict):
        raise ValueError(f"vr.arms must be left and right with upper and fore, got {arms!r}")
    for side, a in (arms or {}).items():
        if not isinstance(a, dict) or set(a) != {"upper", "fore"}:
            raise ValueError(f"vr.arms.{side} needs upper and fore, got {a!r}")
    vr.arms = {str(side): _section(ArmSize, a, f"vr.arms.{side}") for side, a in (arms or {}).items()}

    return vr

def from_dict(raw: dict) -> Config:
    config = Config()

    for f in fields(Config):
        if f.name not in raw:
            continue

        if f.name == "macros":
            config.macros = dict(raw["macros"] or {})
        elif f.name == "gamepad":
            config.gamepad = _gamepad(raw["gamepad"])
        elif f.name == "vr":
            config.vr = _vr(raw["vr"])
        elif f.name == "gestures":
            old_point = (raw.get("cursor") or {}).get("point")  # used to be one setting for every gesture
            config.gestures = {
                str(name): _section(GestureConfig, _with_point(g, old_point), f"gestures.{name}")
                for name, g in (raw["gestures"] or {}).items()
            }
        else:
            setattr(config, f.name, _section(f.type, raw[f.name], f.name))

    unknown = set(raw) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown section(s): {', '.join(sorted(unknown))}")

    return config

def _short(binding: dict):
    """a plain button name when nothing else is set, otherwise only the fields in use"""
    if binding["button"] and not binding["repeat"] and not binding["stick"]:
        return binding["button"]

    return {k: v for k, v in binding.items() if v}

def to_dict(config: Config) -> dict:
    data = asdict(config)
    defaults = {f.name: f.default for f in fields(GestureConfig)}
    data["gestures"] = {
        name: {k: v for k, v in g.items() if k == "mode" or v != defaults[k]}
        for name, g in data["gestures"].items()
    }
    data["gamepad"]["bindings"] = {key: _short(b) for key, b in data["gamepad"]["bindings"].items()}
    data["vr"]["bindings"] = {key: b["input"] if b["input"] and not b["repeat"] else {k: v for k, v in b.items() if v} for key, b in data["vr"]["bindings"].items()}

    return data

def load(path: Path | None = None) -> Config:
    """create the file with defaults on first run"""
    path = path or paths.config_path()

    if not path.exists():
        config = Config()
        save(config, path)
        return config

    raw = yaml.safe_load(path.read_text(encoding = "utf-8")) or {}
    config = from_dict(raw)
    validate(config)

    return config

def save(config: Config, path: Path | None = None) -> None:
    path = path or paths.config_path()
    path.parent.mkdir(parents = True, exist_ok = True)
    text = yaml.safe_dump(to_dict(config), sort_keys = False, allow_unicode = True)

    path.write_text(text, encoding = "utf-8")
