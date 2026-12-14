import socket
import struct

from handing.output.estop import EmergencyStop
from handing.vr.mapping import VrState
from handing.vr.pose import ControllerPose

PORT = 39570  # vmt driver listens here
DEVICES = {"left": (0, 5), "right": (1, 6)}  # vmt index, enable: 5 / 6 are index compatible controllers
BUTTONS = {"system": 0, "A": 1, "B": 3}  # /VMT/Input/Button ids
TRIGGERS = {"trigger": 0, "grip": 1}  # /VMT/Input/Trigger ids
THUMBSTICK = 1  # /VMT/Input/Joystick id, 0 is the trackpad

def _padded(b: bytes) -> bytes:
    """osc strings end with a null and fill up to 4 bytes"""
    return b + b"\0" * (4 - len(b) % 4)

def osc(address: str, *args: int | float) -> bytes:
    """one osc message, ints as i and floats as f"""
    tags = "," + "".join("i" if isinstance(a, int) else "f" for a in args)
    body = b"".join(struct.pack(">i", a) if isinstance(a, int) else struct.pack(">f", a) for a in args)

    return _padded(address.encode()) + _padded(tags.encode()) + body

def pose_message(index: int, enable: int, pose: ControllerPose) -> bytes:
    """unity space (x right, y up, z forward) matches the room space of vr/space.py"""
    x, y, z = (float(v) for v in pose.position)
    qx, qy, qz, qw = (float(v) for v in pose.rotation)

    return osc("/VMT/Room/Unity", index, enable, 0.0, x, y, z, qx, qy, qz, qw)

def input_messages(index: int, held: frozenset[str], stick: tuple[float, float]) -> list[bytes]:
    """every input of one controller, released ones too so nothing sticks"""
    msgs = [osc("/VMT/Input/Button", index, b, 0.0, int(name in held)) for name, b in BUTTONS.items()]
    msgs += [osc("/VMT/Input/Trigger", index, t, 0.0, float(name in held)) for name, t in TRIGGERS.items()]
    msgs += [osc("/VMT/Input/Trigger/Click", index, t, 0.0, int(name in held)) for name, t in TRIGGERS.items()]  # games bound to click ignore the value
    msgs.append(osc("/VMT/Input/Joystick", index, THUMBSTICK, 0.0, float(stick[0]), float(stick[1])))

    return msgs

class VmtSender:
    """two controllers through the vmt steamvr driver over udp"""

    def __init__(self, host: str = "127.0.0.1", port: int = PORT, estop: EmergencyStop | None = None):
        self.target = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._estop = estop
        self._released = True  # inputs were already let go while stopped

    @property
    def blocked(self) -> bool:
        return self._estop is not None and self._estop.stopped

    def send(self, poses: dict[str, ControllerPose]) -> None:
        """every frame, untracked arms resend their last pose so the controller stays put; stopped freezes them"""
        if self.blocked:
            return

        for side, (index, enable) in DEVICES.items():
            self.sock.sendto(pose_message(index, enable, poses[side]), self.target)

    def send_inputs(self, state: VrState) -> None:
        """stopped lets go of everything once, then sends nothing"""
        if self.blocked:
            if not self._released:
                self._send_inputs(VrState())
                self._released = True
            return

        self._released = False
        self._send_inputs(state)

    def _send_inputs(self, state: VrState) -> None:
        """head turn goes to the right thumbstick"""
        for side, (index, _) in DEVICES.items():
            stick = (state.turn, 0.0) if side == "right" else (0.0, 0.0)
            for msg in input_messages(index, state.held[side], stick):
                self.sock.sendto(msg, self.target)

    def close(self) -> None:
        """release everything, then hide both controllers"""
        self._send_inputs(VrState())
        for index, _ in DEVICES.values():
            self.sock.sendto(osc("/VMT/Room/Unity", index, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0), self.target)

        self.sock.close()

class DryVr:
    """keeps the last poses instead of sending them"""

    def __init__(self):
        self.poses: dict[str, ControllerPose] = {}
        self.state = VrState()

    def send(self, poses: dict[str, ControllerPose]) -> None:
        self.poses = dict(poses)

    def send_inputs(self, state: VrState) -> None:
        self.state = state

    def close(self) -> None:
        self.poses = {}
        self.state = VrState()