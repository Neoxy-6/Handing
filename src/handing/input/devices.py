import ctypes
import sys
import uuid
from ctypes import POINTER, WINFUNCTYPE, Structure, byref, c_long, c_ubyte, c_uint16, c_ulong, c_void_p, c_wchar_p

class _Guid(Structure):
    _fields_ = [("data", c_ubyte * 16)]

    @classmethod
    def of(cls, text: str) -> "_Guid":
        g = cls()
        ctypes.memmove(g.data, uuid.UUID(text).bytes_le, 16)
        return g

class _Variant(Structure):
    _fields_ = [("vt", c_uint16), ("r1", c_uint16), ("r2", c_uint16), ("r3", c_uint16), ("val", c_void_p), ("pad", c_void_p)]

SYSTEM_DEVICE_ENUM = "62BE5D10-60EB-11d0-BD3B-00A0C911CE86"
CREATE_DEV_ENUM = "29840822-5B84-11D0-BD3B-00A0C911CE86"
VIDEO_INPUT_CATEGORY = "860BB310-5D01-11d0-BD3B-00A0C911CE86"
PROPERTY_BAG = "55272A00-42CB-11CE-8135-00AA004BB851"
VT_BSTR = 8

def _call(obj: c_void_p, slot: int, *argtypes):
    """com method by vtable slot, the object goes in as the first argument"""
    vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
    fn = WINFUNCTYPE(c_long, c_void_p, *argtypes)(vtable[slot])

    return lambda *args: fn(obj, *args)

def _release(obj: c_void_p) -> None:
    if obj:
        _call(obj, 2)()

def _name(moniker: c_void_p) -> str:
    bag, var = c_void_p(), _Variant()
    _call(moniker, 9, c_void_p, c_void_p, POINTER(_Guid), POINTER(c_void_p))(None, None, byref(_Guid.of(PROPERTY_BAG)), byref(bag))  # BindToStorage
    try:
        ok = bag and _call(bag, 3, c_wchar_p, POINTER(_Variant), c_void_p)("FriendlyName", byref(var), None) == 0
        return ctypes.wstring_at(var.val) if ok and var.vt == VT_BSTR else "unknown camera"
    finally:
        ctypes.windll.oleaut32.VariantClear(byref(var))
        _release(bag)

def camera_names() -> list[str]:
    """directshow video devices in the order cv2.CAP_DSHOW numbers them, empty when they can't be listed"""
    if sys.platform != "win32":
        return []

    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(None, 0)  # already initialized by qt is fine
    dev_enum, monikers, names = c_void_p(), c_void_p(), []
    try:
        if ole32.CoCreateInstance(byref(_Guid.of(SYSTEM_DEVICE_ENUM)), None, 1, byref(_Guid.of(CREATE_DEV_ENUM)), byref(dev_enum)) != 0:
            return []
        if _call(dev_enum, 3, POINTER(_Guid), POINTER(c_void_p), c_ulong)(byref(_Guid.of(VIDEO_INPUT_CATEGORY)), byref(monikers), 0) != 0 or not monikers:
            return []  # s_false: no camera at all

        step = _call(monikers, 3, c_ulong, POINTER(c_void_p), POINTER(c_ulong))
        while True:
            moniker, got = c_void_p(), c_ulong()
            if step(1, byref(moniker), byref(got)) != 0 or not got.value:
                return names
            try:
                names.append(_name(moniker))
            finally:
                _release(moniker)
    except OSError:
        return names
    finally:
        _release(monikers)
        _release(dev_enum)
