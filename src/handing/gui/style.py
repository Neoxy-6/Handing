from pathlib import Path

from handing.control.states import State

ICONS = (Path(__file__).parent / "icons").as_posix()

# palette from the osu! skin WhiteCat by cyperdark: warm grey-brown, cream text, rose beige accent
BG = "#2e2a2b"
SURFACE = "#3b3536"
FIELD = "#4a4240"
HOVER = "#554b49"
BORDER = "#5a5150"
TEXT = "#f3efe6"
MUTED = "#a49c97"
FADED = "#776d6a"  # disabled text
ACCENT = "#c6ad9f"
ACCENT_HOVER = "#d6c1b4"
ON_ACCENT = "#2e2a2b"  # text on accent, go and danger fills
SUBTLE = "#968b88"  # second combo color of the skin
GO = "#b7c8b4"
GO_HOVER = "#c9d8c6"
DANGER = "#d98c86"
HINT = "#e8b86d"
GLOW = "#79c5fb"  # the skin's cursor glow

STATE_COLORS = {
    State.STANDBY: FADED,
    State.LOCKED: FADED,
    State.IDLE: ACCENT,
    State.ACTIVE: GO,
}

ACRONYMS = {"fps": "FPS", "vr": "VR", "vmt": "VMT", "ms": "ms", "(s)": "(s)", "(none)": "(None)"}

def caps(text: str) -> str:
    """'idle fps' -> 'Idle FPS', every word of a ui label starts upper case"""
    return " ".join(ACRONYMS.get(w, w[:1].upper() + w[1:]) for w in text.split(" "))

def fill(box, values) -> None:
    """combo options shown capitalized, the config value rides along as item data"""
    for value in values:
        box.addItem(caps(str(value)), value)

def pick(box, value) -> None:
    """select the option holding this config value, nothing changes when there is none"""
    i = box.findData(value)
    if i >= 0:
        box.setCurrentIndex(i)

# buttons pick a look with setProperty("role", "primary" | "go" | "danger" | "segment")
SHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QLabel {{ background: transparent; }}
QLabel:disabled {{ color: {FADED}; }}
QLabel[role="muted"] {{ color: {MUTED}; font-size: 12px; }}
QLabel[role="hint"] {{ color: {HINT}; font-size: 13px; font-weight: 600; }}
QLabel[role="section"] {{ color: {ACCENT}; font-size: 16px; font-weight: 700; padding-bottom: 2px; }}
QLabel[role="group"] {{ color: {SUBTLE}; font-size: 13px; font-weight: 700; letter-spacing: 1px; padding-top: 4px; }}
QLabel[role="title"] {{ color: {MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
QFrame#divider {{ background: {BORDER}; border: none; }}
QWidget#pair {{ background: transparent; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#view {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; padding: 6px; }}
QToolTip {{ background: {FIELD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 6px; }}

QPushButton {{ background: {FIELD}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover {{ background: {HOVER}; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton[role="primary"] {{ background: {ACCENT}; border-color: {ACCENT}; color: {ON_ACCENT}; font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[role="go"] {{ background: {GO}; border-color: {GO}; color: {ON_ACCENT}; font-weight: 600; }}
QPushButton[role="go"]:hover {{ background: {GO_HOVER}; }}
QPushButton[role="danger"] {{ background: {DANGER}; border-color: {DANGER}; color: {ON_ACCENT}; font-weight: 600; }}
QPushButton:disabled {{ background: transparent; color: {FADED}; border: 1px solid {BORDER}; }}
QFrame#segments {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; }}
QPushButton[role="segment"] {{ background: transparent; border: none; border-radius: 6px; color: {MUTED}; padding: 6px 4px; }}
QPushButton[role="segment"]:hover {{ background: {HOVER}; color: {TEXT}; }}
QPushButton[role="segment"]:checked {{ background: {ACCENT}; color: {ON_ACCENT}; font-weight: 600; }}

QTreeWidget {{ background: transparent; border: none; outline: none; show-decoration-selected: 1; }}
QTreeWidget::item {{ padding: 6px 2px; border: none; }}
QTreeWidget::item:hover {{ background: {FIELD}; }}
QTreeWidget::item:selected {{ background: {HOVER}; color: {TEXT}; }}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{ background: transparent; color: {MUTED}; border: none; padding: 2px; font-size: 11px; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {SUBTLE}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
    background: {FIELD}; border: 1px solid {BORDER}; border-radius: 5px; padding: 4px 6px;
}}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {{ border-color: {ACCENT}; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QLineEdit:disabled {{
    background: {SURFACE}; color: {FADED}; border-color: {SURFACE};
}}
QCheckBox:disabled {{ color: {FADED}; }}
QCheckBox::indicator:disabled {{ background: {SURFACE}; border-color: {BORDER}; }}
QComboBox {{ padding-right: 24px; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox::down-arrow {{ image: url({ICONS}/down.svg); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {BORDER}; outline: none;
    selection-background-color: {HOVER}; selection-color: {TEXT};
}}
QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border; width: 20px; border: none; background: transparent;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-position: top right; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-position: bottom right; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({ICONS}/up.svg); width: 9px; height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({ICONS}/down.svg); width: 9px; height: 9px; }}

QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {SUBTLE}; border-radius: 4px; background: {FIELD}; }}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url({ICONS}/check.svg); }}
QTabWidget::pane {{ border: none; top: 8px; }}
QTabBar::tab {{ background: transparent; color: {MUTED}; padding: 6px 14px; margin-right: 4px; border-radius: 6px; }}
QTabBar::tab:hover {{ background: {FIELD}; color: {TEXT}; }}
QTabBar::tab:selected {{ background: {ACCENT}; color: {ON_ACCENT}; font-weight: 600; }}
QProgressBar {{ background: {FIELD}; border: none; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {GLOW}; border-radius: 4px; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 5px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {HOVER}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 6px; }}
"""

def set_role(widget, role: str) -> None:
    """switch a styled role at runtime, qss needs a re-polish to notice"""
    widget.setProperty("role", role)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
