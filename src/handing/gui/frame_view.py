import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

from handing.gui.style import MUTED

RADIUS = 6  # px corners of the picture inside the framed view

class FrameView(QLabel):
    """shows bgr frames filling the widget, keeping aspect and cropping the overflow"""

    def __init__(self):
        super().__init__("Starting camera...")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setObjectName("view")  # framed like the cards, see style.SHEET
        self.setStyleSheet(f"color: {MUTED};")

    def show_frame(self, bgr: np.ndarray) -> None:
        rgb = np.ascontiguousarray(bgr[:, :, ::-1])
        h, w = rgb.shape[:2]
        image = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()

        size = self.contentsRect().size()  # inside the frame and its padding
        scaled = QPixmap.fromImage(image).scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)

        x = (scaled.width() - size.width()) // 2
        y = (scaled.height() - size.height()) // 2
        self.setPixmap(rounded(scaled.copy(x, y, size.width(), size.height())))

def rounded(pixmap: QPixmap) -> QPixmap:
    out = QPixmap(pixmap.size())
    out.fill(Qt.GlobalColor.transparent)

    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(out.rect()), RADIUS, RADIUS)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, pixmap)
    painter.end()

    return out
