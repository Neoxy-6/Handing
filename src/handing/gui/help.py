from PySide6.QtCore import QEvent, QObject

ALWAYS = "always_tip"  # widget property: tooltip shows even with help off, for errors and cut off text

class HelpTips(QObject):
    """app wide event filter, tooltips only show while help is on"""

    def __init__(self, on: bool):
        super().__init__()
        self.on = on

    def eventFilter(self, obj, event) -> bool:
        if event.type() != QEvent.Type.ToolTip or self.on:
            return False

        widget = obj
        while widget is not None:
            if widget.property(ALWAYS):
                return False
            widget = widget.parent() if hasattr(widget, "parent") else None

        return True
