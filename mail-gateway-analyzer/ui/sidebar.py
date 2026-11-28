"""Fixed navigation sidebar."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from core.paths import APP_VERSION
from ui.icons import icon

NAV = [
    ("OVERVIEW", [("dashboard", "Dashboard", "dashboard")]),
    ("MAIL OPERATIONS", [
        ("import", "Log Import", "import"),
        ("traffic", "Mail Traffic", "traffic"),
        ("users", "User Analysis", "users"),
        ("domains", "Domain Analysis", "domain"),
    ]),
    ("SECURITY OPERATIONS", [
        ("security", "Security Analysis", "security"),
        ("risky", "Risky But Delivered", "risky"),
        ("blocked", "Blocked / Quarantined", "blocked"),
        ("threats", "Threat Intelligence", "threat"),
    ]),
    ("REPORTING", [
        ("history", "Historical Reports", "history"),
        ("reports", "Export Reports", "reports"),
    ]),
    ("SYSTEM", [
        ("settings", "Settings", "settings"),
        ("about", "About", "about"),
    ]),
]


class SidebarWidget(QFrame):
    navigated = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(230)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(4)
        brand = QLabel("Mail Gateway Analyzer")
        brand.setWordWrap(True)
        brand.setStyleSheet("font-size: 15px; font-weight: 600;")
        version = QLabel(f"Sürüm {APP_VERSION}")
        version.setObjectName("Muted")
        badge = QLabel("DDEI 5.1")
        badge.setObjectName("Secondary")
        layout.addWidget(brand)
        layout.addWidget(version)
        layout.addWidget(badge)
        layout.addSpacing(12)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for section, items in NAV:
            label = QLabel(section)
            label.setObjectName("GroupLabel")
            layout.addSpacing(10)
            layout.addWidget(label)
            for page_id, title, icon_name in items:
                button = QPushButton(title)
                button.setObjectName("NavButton")
                button.setIcon(icon(icon_name))
                button.setCheckable(True)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(lambda _checked=False, key=page_id: self.navigated.emit(key))
                self.group.addButton(button)
                self.buttons[page_id] = button
                layout.addWidget(button)
        layout.addStretch(1)
        made = QLabel("Made by Ismail")
        made.setStyleSheet("font-size: 13px; font-weight: 600; color: #F1F5F9;")
        mode = QLabel("MTA  ·  Çevrimdışı")
        mode.setObjectName("Muted")
        layout.addWidget(made)
        layout.addWidget(mode)
        self.buttons["dashboard"].setChecked(True)

    def set_active(self, page_id: str) -> None:
        button = self.buttons.get(page_id)
        if button:
            button.setChecked(True)
            button.setIcon(icon(_icon_name(page_id), "#F1F5F9"))
        for key, other in self.buttons.items():
            if key != page_id:
                other.setIcon(icon(_icon_name(key), "#A5B4C7"))


def _icon_name(page_id: str) -> str:
    for _section, items in NAV:
        for key, _title, icon_name in items:
            if key == page_id:
                return icon_name
    return "dashboard"


class SidebarSpacer(QWidget):
    """Kept so imports of the sidebar module stay explicit."""
