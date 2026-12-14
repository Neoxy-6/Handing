from pathlib import Path

import numpy as np

from handing.config import loader
from handing.config.keys import SEP, SIDES, make_key, split_key, variants
from handing.config.schema import Config, GestureConfig, PadBinding, VrBinding
from handing.recognition.classifier import UNKNOWN
from handing.recognition.samples import SampleSet

def check_name(name: str, existing: list[str]) -> str | None:
    """return an error message, or None when the name is usable"""
    if not name.strip():
        return "Name is empty"
    if SEP in name:
        return f"'{SEP}' is not allowed in names"
    if name == UNKNOWN:
        return f"'{UNKNOWN}' is reserved"
    if name in existing:
        return f"'{name}' already exists"

    return None

def _renamed(mapping: dict, old: str, new: str) -> dict:
    """every key of one gesture renamed, order kept"""
    return {make_key(new, split_key(k)[1]) if split_key(k)[0] == old else k: v for k, v in mapping.items()}

def _set_per_hand(mapping: dict, name: str, bindings: dict) -> None:
    mapping.pop(name, None)  # a plain key would also apply to the hand that was just cleared
    for side in SIDES:
        mapping.pop(make_key(name, side), None)
        if bindings.get(side):
            mapping[make_key(name, side)] = bindings[side]

class GestureEditor:
    """keeps samples and config in sync, saves both after every change"""

    def __init__(self, samples: SampleSet, cfg: Config, samples_path: Path):
        self.samples = samples
        self.cfg = cfg
        self.samples_path = samples_path

    def counts(self) -> dict[str, int]:
        return {name: self.samples.count(name) for name in self.samples.names}

    def add(self, name: str, poses: np.ndarray) -> None:
        self.samples.add(name, poses)
        self.samples.save(self.samples_path)

    def reorder(self, names: list[str]) -> None:
        self.samples.reorder(names)
        self.samples.save(self.samples_path)

    def delete(self, name: str) -> None:
        self.samples.delete(name)
        for key in variants(self.cfg.gestures, name):
            self.cfg.gestures.pop(key)
        for bindings in (self.cfg.gamepad.bindings, self.cfg.vr.bindings):
            for key in variants(bindings, name):
                bindings.pop(key)
        self._save()

    def rename(self, old: str, new: str) -> None:
        self.samples.rename(old, new)
        self.cfg.gestures = _renamed(self.cfg.gestures, old, new)
        self.cfg.gamepad.bindings = _renamed(self.cfg.gamepad.bindings, old, new)
        self.cfg.vr.bindings = _renamed(self.cfg.vr.bindings, old, new)

        if self.cfg.safety.unlock_gesture == old:
            self.cfg.safety.unlock_gesture = new

        self._save()

    def set_gesture(self, key: str, gesture: GestureConfig | None) -> None:
        """key is name or name@hand; None removes that mapping"""
        if gesture is None:
            self.cfg.gestures.pop(key, None)
        else:
            self.cfg.gestures[key] = gesture

        loader.save(self.cfg)

    def set_bindings(self, name: str, bindings: dict[str, PadBinding | None]) -> None:
        """side -> gamepad binding of one gesture, None clears that hand; always stored per hand"""
        _set_per_hand(self.cfg.gamepad.bindings, name, bindings)
        loader.save(self.cfg)

    def set_vr_bindings(self, name: str, bindings: dict[str, VrBinding | None]) -> None:
        """side -> vr binding of one gesture, like set_bindings"""
        _set_per_hand(self.cfg.vr.bindings, name, bindings)
        loader.save(self.cfg)

    def _save(self) -> None:
        self.samples.save(self.samples_path)
        loader.save(self.cfg)
