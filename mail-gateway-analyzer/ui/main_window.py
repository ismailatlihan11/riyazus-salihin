"""Primary window: sidebar, header, and page stack."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from ui.components.notification import NotificationWidget
from ui.context import AppContext
from ui.dialogs.message_detail_dialog import MessageDetailDialog
from ui.header import HeaderWidget
from ui.pages.about_page import AboutPage
from ui.pages.blocked_page import BlockedPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.domain_page import DomainPage
from ui.pages.history_page import HistoryPage
from ui.pages.import_page import ImportPage
from ui.pages.reports_page import ReportsPage
from ui.pages.risky_delivered_page import RiskyDeliveredPage
from ui.pages.security_page import SecurityPage
from ui.pages.settings_page import SettingsPage
from ui.pages.threat_page import ThreatPage
from ui.pages.traffic_page import TrafficPage
from ui.pages.user_analysis_page import UserAnalysisPage
from ui.sidebar import SidebarWidget

PAGES = {
    "dashboard": ("Güvenlik Dashboard", "Mail Gateway Analyzer  /  Dashboard"),
    "import": ("Log İçe Aktarma", "Mail Gateway Analyzer  /  Log Import"),
    "traffic": ("Mail Trafiği", "Mail Gateway Analyzer  /  Mail Traffic"),
    "users": ("Kullanıcı Analizi", "Mail Gateway Analyzer  /  User Analysis"),
    "domains": ("Domain Analizi", "Mail Gateway Analyzer  /  Domain Analysis"),
    "security": ("Güvenlik Analizi", "Mail Gateway Analyzer  /  Security Analysis"),
    "risky": ("Riskli Ama Geçen", "Mail Gateway Analyzer  /  Risky But Delivered"),
    "blocked": ("Engellenen ve Karantinaya Alınanlar", "Mail Gateway Analyzer  /  Blocked / Quarantined"),
    "threats": ("Threat Intelligence", "Mail Gateway Analyzer  /  Threat Intelligence"),
    "history": ("Geçmiş Raporlar", "Mail Gateway Analyzer  /  Historical Reports"),
    "reports": ("Rapor Dışa Aktarma", "Mail Gateway Analyzer  /  Export Reports"),
    "settings": ("Ayarlar", "Mail Gateway Analyzer  /  Settings"),
    "about": ("Hakkında", "Mail Gateway Analyzer  /  About"),
}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self._dialogs: list[MessageDetailDialog] = []
        self.setWindowTitle("Mail Gateway Analyzer")
        self.resize(1440, 900)
        self.setMinimumSize(1200, 750)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            self.resize(min(1440, available.width()), min(900, available.height()))
        root = QWidget()
        root.setObjectName("AppRoot")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.sidebar = SidebarWidget()
        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.header = HeaderWidget()
        self.stack = QStackedWidget()
        self.pages = {
            "dashboard": DashboardPage(ctx),
            "import": ImportPage(ctx),
            "traffic": TrafficPage(ctx),
            "users": UserAnalysisPage(ctx),
            "domains": DomainPage(ctx),
            "security": SecurityPage(ctx),
            "risky": RiskyDeliveredPage(ctx),
            "blocked": BlockedPage(ctx),
            "threats": ThreatPage(ctx),
            "history": HistoryPage(ctx),
            "reports": ReportsPage(ctx),
            "settings": SettingsPage(ctx),
            "about": AboutPage(ctx),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)
        column.addWidget(self.header)
        column.addWidget(self.stack, 1)
        layout.addWidget(self.sidebar)
        layout.addWidget(right, 1)
        self.setCentralWidget(root)
        self.toast = NotificationWidget(self)
        self.sidebar.navigated.connect(self.open_page)
        self.header.settings_requested.connect(lambda: self.open_page("settings"))
        ctx.navigate.connect(self.open_page)
        ctx.notice.connect(self._notice)
        ctx.data_changed.connect(self._refresh_current)
        ctx.open_message.connect(self.open_message)
        ctx.open_user.connect(self._open_user)
        self.open_page("dashboard")

    def open_page(self, page_id: str) -> None:
        page = self.pages.get(page_id)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        self.sidebar.set_active(page_id)
        title, crumb = PAGES[page_id]
        self.header.set_page(title, crumb)
        self._update_header()
        if page_id == "users":
            page.show_list()
        else:
            page.refresh()

    def _open_user(self, email: str) -> None:
        page = self.pages["users"]
        self.stack.setCurrentWidget(page)
        self.sidebar.set_active("users")
        title, crumb = PAGES["users"]
        self.header.set_page(title, crumb)
        self._update_header()
        page.open_user(email)

    def _refresh_current(self) -> None:
        self._update_header()
        current = self.stack.currentWidget()
        if hasattr(current, "refresh"):
            current.refresh()

    def _update_header(self) -> None:
        zone = self.ctx.settings.get("timezone") or "Europe/Istanbul"
        try:
            from zoneinfo import ZoneInfo
            now = datetime.now(ZoneInfo(zone)).strftime("%Y-%m-%d %H:%M")
        except Exception:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.header.set_dataset(self.ctx.service.active_session(), f"{now} ({zone})")

    def open_message(self, row_id: int) -> None:
        dialog = MessageDetailDialog(self.ctx.service, int(row_id), self)
        self._dialogs.append(dialog)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.destroyed.connect(lambda _obj=None, item=dialog: self._dialogs.remove(item) if item in self._dialogs else None)
        dialog.show()

    def _notice(self, message: str, level: str) -> None:
        self.toast.show_message(message, level)
        self.toast.reposition()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.toast.reposition()
