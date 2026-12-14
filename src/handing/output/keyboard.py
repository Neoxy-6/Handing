from pynput.keyboard import Controller, Key, KeyCode

from handing.output.estop import EmergencyStop

ALIASES = {
    "win": "cmd",
    "pgup": "page_up",
    "pgdn": "page_down",
    "plus": "+",
    "volume_up": "media_volume_up",
    "volume_down": "media_volume_down",
    "mute": "media_volume_mute",
    "play_pause": "media_play_pause",
    "next_track": "media_next",
    "prev_track": "media_previous",
}

def parse(combo: str) -> list[Key | KeyCode]:
    """'ctrl+win+right' -> [Key.ctrl, Key.cmd, Key.right]"""
    keys = []

    for name in combo.lower().split("+"):
        name = ALIASES.get(name.strip(), name.strip())
        if len(name) == 1:
            keys.append(KeyCode.from_char(name))
        elif name in Key.__members__:
            keys.append(Key[name])
        else:
            raise ValueError(f"Unknown key '{name}' in '{combo}'")

    return keys

class Keyboard:
    """every action is skipped while the emergency stop is on (in theory)"""

    def __init__(self, estop: EmergencyStop | None = None):
        self._ctl = Controller()
        self._estop = estop
        self._held: list[Key | KeyCode] = []  # pressed by hold, in order
        if estop is not None:
            estop.subscribe(self._on_stop)

    def _on_stop(self, stopped: bool) -> None:
        """held keys let go the moment stop is hit, not when the macro ends"""
        if stopped:
            self.release_all()

    @property
    def blocked(self) -> bool:
        return self._estop is not None and self._estop.stopped

    def tap(self, combo: str) -> None:
        if self.blocked:
            return

        keys = parse(combo)
        for key in keys:
            self._ctl.press(key)
        for key in reversed(keys):
            self._ctl.release(key)

    def hold(self, combo: str) -> None:
        if not self.blocked:
            for key in parse(combo):
                self._ctl.press(key)
                self._held.append(key)

    def release(self, combo: str) -> None:
        """always allowed, so keys never get stuck when stop is pressed"""
        for key in reversed(parse(combo)):
            self._ctl.release(key)
            if key in self._held:
                self._held.remove(key)

    def release_all(self) -> None:
        for key in reversed(list(self._held)):
            self._ctl.release(key)
        self._held.clear()

    def type(self, text: str) -> None:
        if not self.blocked:
            self._ctl.type(text)
