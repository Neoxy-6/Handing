from dataclasses import dataclass, field

from handing.config.keys import SIDES, resolve
from handing.config.schema import VrBinding
from handing.pipeline.dual import Side

@dataclass(frozen = True)
class VrState:
    held: dict[str, frozenset[str]] = field(default_factory = lambda: {side: frozenset() for side in SIDES})  # inputs per controller
    turn: float = 0.0  # right thumbstick x, -1..1

class VrMapper:
    """each hand's gesture holds the bound input on its own controller"""

    def __init__(self, bindings: dict[str, VrBinding], repeat_ms: int):
        self.bindings = bindings
        self.repeat_ms = repeat_ms
        self._held: dict[str, tuple[str, int]] = {}  # side -> (binding key, when it started)

    def update(self, sides: dict[str, Side], turn: float, timestamp_ms: int) -> VrState:
        held = {}
        for side in SIDES:
            pressed = self._input(side, sides[side], timestamp_ms)
            held[side] = frozenset([pressed] if pressed else [])

        return VrState(held, turn)

    def _input(self, side: str, s: Side, timestamp_ms: int) -> str | None:
        key = resolve(self.bindings, s.gesture, side) if s.hand is not None else None
        binding = self.bindings.get(key) if key else None
        if binding is None or binding.input is None:
            self._held.pop(side, None)
            return None

        if self._held.get(side, (None,))[0] != key:
            self._held[side] = (key, timestamp_ms)

        if not binding.repeat:
            return binding.input

        elapsed = timestamp_ms - self._held[side][1]

        return binding.input if elapsed % self.repeat_ms < self.repeat_ms / 2 else None
