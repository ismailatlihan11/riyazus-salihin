"""Internal user inventory with exposure and outbound scores."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QStackedWidget

from ui.components.data_table import DataTable
from ui.components.date_range import DateRangePicker
from ui.components.filter_bar import FilterBar
from ui.components.kpi_card import KPICard
from ui.components.search_bar import SearchBar
from ui.pages.base import Page
from ui.pages.user_detail_page import UserDetailPage

COLUMNS = [
    ("email", "Email Address", 230),
    ("sent", "Total Sent", 100),
    ("received", "Total Received", 120),
    ("internal_sent", "Internal Sent", 110),
    ("external_sent", "External Sent", 110),
    ("delivered", "Delivered", 100),
    ("high_received", "High Risk Received", 140),
    ("risky_delivered", "Risky Delivered", 130),
    ("exposure_score", "Exposure Score", 140, "score"),
    ("outbound_score", "Outbound Risk Score", 150, "score"),
]


class UserAnalysisPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.stack = QStackedWidget()
        self.list_page = self._build_list()
        self.detail = UserDetailPage(ctx)
        self.stack.addWidget(self.list_page)
        self.stack.addWidget(self.detail)
        self.body.addWidget(self.stack, 1)
        self._rows: list[dict] = []
        self._page = 1
        self._sort = ("exposure_score", True)

    def _build_list(self):
        from PySide6.QtWidgets import QWidget, QVBoxLayout
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        from PySide6.QtWidgets import QGridLayout
        cards = QGridLayout()
        self.kpis = {
            "users": KPICard("Total Internal Users", "users", compact=True),
            "sent": KPICard("Total Emails Sent", "mail", compact=True),
            "received": KPICard("Total Emails Received", "mail", compact=True),
            "high": KPICard("High Risk Users", "risky", compact=True),
            "critical": KPICard("Critical Risk Users", "risky", compact=True),
            "outbound": KPICard("Risky Outbound Users", "traffic", compact=True),
        }
        for index, card in enumerate(self.kpis.values()):
            cards.addWidget(card, index // 3, index % 3)
        layout.addLayout(cards)
        bar = FilterBar()
        self.dates = DateRangePicker()
        self.search = SearchBar("E-posta veya domain ara")
        self.dates.changed.connect(lambda _value: self.refresh())
        self.search.changed.connect(lambda _value: self.refresh())
        export = QPushButton("Seçilileri Excel'e aktar")
        export.clicked.connect(self._export)
        bar.add(self.dates)
        bar.add(self.search)
        bar.add(export)
        layout.addWidget(bar)
        self.notice = QLabel("")
        self.notice.setObjectName("Muted")
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        self.table = DataTable(COLUMNS, page_size=40)
        self.table.page_changed.connect(self._set_page)
        self.table.sort_changed.connect(self._set_sort)
        self.table.activated.connect(lambda row: self.open_user(row["email"]))
        layout.addWidget(self.table, 1)
        return host

    def _filters(self) -> dict:
        return dict(self.dates.filters())

    def _set_page(self, page: int) -> None:
        self._page = page
        self._show_page()

    def _set_sort(self, key: str, descending: bool) -> None:
        self._sort = (key, descending)
        self._page = 1
        self._show_page()

    def refresh(self) -> None:
        if self.stack.currentWidget() is self.detail and self.detail.email:
            self.detail.filters = self._filters()
            self.detail.refresh()
            return
        filters = self._filters()
        kpis = self.ctx.service.user_kpis(filters)
        self.kpis["users"].set_metric(kpis["users"], "İç domain tanımlıysa yalnız iç adresler")
        self.kpis["sent"].set_metric(kpis["sent"], "Gönderen düzeyinde kayıt")
        self.kpis["received"].set_metric(kpis["received"], "Alıcı düzeyinde kayıt")
        self.kpis["high"].set_metric(kpis["high"], "Maruziyet sınıfı Yüksek", tone="high" if kpis["high"] else "default")
        self.kpis["critical"].set_metric(kpis["critical"], "Maruziyet sınıfı Kritik", tone="critical" if kpis["critical"] else "default")
        self.kpis["outbound"].set_metric(kpis["risky_outbound"], "Giden skor 25 ve üzeri")
        if self.ctx.settings.internal_domains():
            self.notice.setText("Skorlar alıcı maruziyeti ile giden riski ayrı hesaplar. Sayılar ileti kimliği değil, alıcı satırıdır.")
        else:
            self.notice.setText("İç domain tanımlı değil. Ayarlardan ekleyin. Şu anda tüm adresler listeleniyor. Skorlar uydurma değildir.")
        rows = []
        for user in self.ctx.service.user_rows(filters):
            query = self.search.text().lower()
            if query and query not in user["email"] and query not in user["domain"]:
                continue
            rows.append({
                "email": user["email"],
                "sent": user["sent"],
                "received": user["received"],
                "internal_sent": user["internal_sent"],
                "external_sent": user["external_sent"],
                "delivered": user["delivered"],
                "high_received": user["high_received"],
                "risky_delivered": user["risky_delivered"],
                "exposure_score": user["exposure"]["score"],
                "outbound_score": user["outbound"]["score"],
            })
        self._rows = rows
        self._page = 1
        self._show_page()

    def _show_page(self) -> None:
        key, descending = self._sort
        def sort_value(row):
            value = row.get(key)
            return (-1 if value is None else value, row["email"])
        ordered = sorted(self._rows, key=sort_value, reverse=descending)
        start = (self._page - 1) * self.table.page_size
        self.table.set_page(ordered[start:start + self.table.page_size], len(ordered), self._page)

    def open_user(self, email: str) -> None:
        self.detail.set_email(email, self._filters())
        self.stack.setCurrentWidget(self.detail)

    def show_list(self) -> None:
        self.stack.setCurrentWidget(self.list_page)
        self.refresh()

    def _export(self) -> None:
        from pathlib import Path
        import pandas as pd
        selected = self.table.selected_rows()
        if not selected:
            self.ctx.warning("Dışa aktarmak için tablodan kullanıcı seçin.")
            return
        folder = Path(self.ctx.settings.get("export_dir"))
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "selected-users.xlsx"
        try:
            pd.DataFrame(selected).to_excel(path, index=False)
        except Exception as exc:
            self.ctx.error(f"Excel yazılamadı: {exc}")
            return
        self.ctx.success(f"Seçili kullanıcılar kaydedildi: {path.name}")
