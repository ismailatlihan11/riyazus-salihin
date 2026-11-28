"""Dark SOC palette and application stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QFontDatabase

COLORS = {
    "bg": "#0B1220",
    "sidebar": "#111B2D",
    "panel": "#172337",
    "panel_alt": "#1D2B40",
    "table": "#172337",
    "table_alt": "#1B2A3E",
    "border": "#2B3B52",
    "accent": "#3987E8",
    "accent_2": "#52A7F8",
    "text": "#F1F5F9",
    "text_secondary": "#A5B4C7",
    "muted": "#71839B",
    "critical": "#EF4444",
    "high": "#F97316",
    "medium": "#EAB308",
    "low": "#3B82F6",
    "success": "#22C55E",
    "neutral": "#94A3B8",
    "hover": "#1A2940",
    "active": "#1B3F6B",
    "select": "#1E4B7A",
}

RISK_COLORS = {
    "Critical": COLORS["critical"],
    "Kritik": COLORS["critical"],
    "High": COLORS["high"],
    "Yüksek": COLORS["high"],
    "Medium": COLORS["medium"],
    "Orta": COLORS["medium"],
    "Low": COLORS["low"],
    "Düşük": COLORS["low"],
    "No Risk": COLORS["success"],
    "Risk Yok": COLORS["success"],
    "Unrated": COLORS["neutral"],
    "Unavailable": COLORS["neutral"],
    "Veri mevcut değil": COLORS["neutral"],
}

STATUS_COLORS = {
    "detected_delivered": COLORS["high"],
    "delivered": COLORS["success"],
    "detected_stripped": COLORS["medium"],
    "stripped": COLORS["medium"],
    "detected_quarantined": COLORS["low"],
    "quarantined": COLORS["low"],
    "detected_deleted": COLORS["critical"],
    "deleted": COLORS["critical"],
    "blocked": COLORS["critical"],
    "rejected": COLORS["critical"],
    "failed": COLORS["high"],
    "pending": COLORS["neutral"],
    "unknown": COLORS["neutral"],
}


def font_family() -> str:
    families = set(QFontDatabase.families())
    for name in ("Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"):
        if name in families:
            return name
    return "Sans Serif"


def stylesheet() -> str:
    font = font_family()
    c = COLORS
    return f"""
    * {{
        font-family: "{font}";
        color: {c["text"]};
    }}
    QMainWindow, QWidget#AppRoot {{
        background: {c["bg"]};
    }}
    QWidget {{
        background: transparent;
        font-size: 13px;
    }}
    QFrame#Sidebar {{
        background: {c["sidebar"]};
        border-right: 1px solid {c["border"]};
    }}
    QFrame#Header {{
        background: {c["sidebar"]};
        border-bottom: 1px solid {c["border"]};
    }}
    QFrame#Panel, QFrame#Card {{
        background: {c["panel"]};
        border: 1px solid {c["border"]};
        border-radius: 10px;
    }}
    QFrame#Card[tone="critical"] {{ border-left: 3px solid {c["critical"]}; }}
    QFrame#Card[tone="high"] {{ border-left: 3px solid {c["high"]}; }}
    QFrame#Card[tone="medium"] {{ border-left: 3px solid {c["medium"]}; }}
    QFrame#Card[tone="success"] {{ border-left: 3px solid {c["success"]}; }}
    QLabel#PageTitle {{ font-size: 24px; font-weight: 600; }}
    QLabel#SectionTitle {{ font-size: 16px; font-weight: 600; }}
    QLabel#Muted, QLabel#Caption {{ color: {c["muted"]}; font-size: 12px; }}
    QLabel#Secondary {{ color: {c["text_secondary"]}; font-size: 12px; }}
    QLabel#KpiValue {{ font-size: 28px; font-weight: 600; }}
    QLabel#GroupLabel {{
        color: {c["muted"]};
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.6px;
    }}
    QPushButton {{
        background: {c["panel_alt"]};
        border: 1px solid {c["border"]};
        border-radius: 6px;
        padding: 6px 12px;
        font-size: 13px;
        color: {c["text"]};
    }}
    QPushButton:hover {{ background: {c["hover"]}; border-color: {c["accent"]}; }}
    QPushButton:disabled {{ color: {c["muted"]}; }}
    QPushButton#Primary {{
        background: {c["accent"]};
        border-color: {c["accent"]};
        color: #F8FBFF;
        font-weight: 600;
    }}
    QPushButton#Primary:hover {{ background: {c["accent_2"]}; }}
    QPushButton#NavButton {{
        text-align: left;
        background: transparent;
        border: none;
        border-radius: 6px;
        padding: 8px 10px 8px 12px;
        color: {c["text_secondary"]};
        font-size: 13px;
    }}
    QPushButton#NavButton:hover {{ background: {c["hover"]}; color: {c["text"]}; }}
    QPushButton#NavButton:checked {{
        background: {c["active"]};
        color: {c["text"]};
        border-left: 3px solid {c["accent"]};
        font-weight: 600;
    }}
    QLineEdit, QComboBox, QDateEdit, QSpinBox, QPlainTextEdit, QTextEdit {{
        background: {c["bg"]};
        border: 1px solid {c["border"]};
        border-radius: 6px;
        padding: 6px 8px;
        selection-background-color: {c["select"]};
        min-height: 18px;
    }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {c["panel"]};
        border: 1px solid {c["border"]};
        selection-background-color: {c["select"]};
    }}
    QTabWidget::pane {{ border: 1px solid {c["border"]}; border-radius: 8px; background: {c["panel"]}; }}
    QTabBar::tab {{
        background: transparent;
        color: {c["text_secondary"]};
        padding: 8px 14px;
        border: none;
        border-bottom: 2px solid transparent;
        font-size: 13px;
    }}
    QTabBar::tab:selected {{ color: {c["text"]}; border-bottom: 2px solid {c["accent"]}; }}
    QTableView {{
        background: {c["table"]};
        alternate-background-color: {c["table_alt"]};
        color: {c["text"]};
        gridline-color: {c["border"]};
        border: 1px solid {c["border"]};
        border-radius: 8px;
        selection-background-color: {c["select"]};
        selection-color: {c["text"]};
        font-size: 12px;
    }}
    QHeaderView::section {{
        background: {c["panel_alt"]};
        color: {c["text_secondary"]};
        border: none;
        border-right: 1px solid {c["border"]};
        border-bottom: 1px solid {c["border"]};
        padding: 8px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QTableView::item {{ padding: 4px 8px; }}
    QScrollBar:vertical {{ background: {c["bg"]}; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {c["border"]}; border-radius: 4px; min-height: 24px; }}
    QScrollBar:horizontal {{ background: {c["bg"]}; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: {c["border"]}; border-radius: 4px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QProgressBar {{
        background: {c["bg"]};
        border: 1px solid {c["border"]};
        border-radius: 5px;
        text-align: center;
        color: {c["text"]};
        min-height: 14px;
    }}
    QProgressBar::chunk {{ background: {c["accent"]}; border-radius: 4px; }}
    QCheckBox, QRadioButton {{ color: {c["text_secondary"]}; spacing: 6px; }}
    QSplitter::handle {{ background: {c["border"]}; }}
    QToolTip {{
        background: {c["panel_alt"]};
        color: {c["text"]};
        border: 1px solid {c["border"]};
        padding: 4px 6px;
    }}
    QMessageBox {{ background: {c["panel"]}; }}
    """
