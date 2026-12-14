import sys

import cv2
import numpy as np

from handing.input.devices import camera_names

BACKEND = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY

class Camera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480, mirror = False):
        self.index = index
        self.width = width
        self.height = height
        self.mirror = mirror
        self._cap: cv2.VideoCapture | None = None
        self.notice = ""  # set when another camera had to stand in for the chosen one

    def open(self) -> None:
        """the chosen camera, or the first other one that opens; the config keeps the chosen index"""
        names = camera_names()
        name = lambda i: names[i] if i < len(names) else f"#{i}"
        others = [i for i in range(len(names) or 4) if i != self.index]  # without names, probe a few indices

        for index in [self.index, *others]:
            cap = cv2.VideoCapture(index, BACKEND)
            if cap.isOpened():
                break
            cap.release()
        else:
            raise RuntimeError(f"Cannot open camera {name(self.index)}.\nNo other camera could be opened either.")

        self.notice = "" if index == self.index else f"Cannot open camera {name(self.index)}.\nUsing {name(index)} instead."
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self._cap = cap

    def read(self) -> np.ndarray | None:
        """return bgr frame, or None on failure"""
        if self._cap is None:
            return None
        
        ok, frame = self._cap.read()

        if ok and self.mirror:
            return cv2.flip(frame, 1)

        return frame if ok else None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "Camera":
        self.open()
        return self

    def __exit__(self, *_) -> None:
        self.close()
