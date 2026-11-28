"""Mail traffic browser with server-side filter, sort, and paging."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton

from ui.components.data_table import DataTable
from ui.components.date_range import DateRangePicker
from ui.components.filter_bar import FilterBar
from ui.components.kpi_card import KPICard
from ui.components.search_bar import SearchBar
from ui.pages.base import Page

COLUMNS = [
    ("timestamp", "Timestamp", 150),
    ("message_id", "Message ID", 160),
    ("sender", "Sender", 180),
    ("recipient", "Recipient", 180),
    ("subject", "Subject", 220),
    ("direction_label", "Direction", 100),
    ("risk_level", "Risk Level", 110, "risk"),
    ("action_raw", "Action", 120),
    ("status_raw", "Latest Status", 130),
    ("final_label", "Final Delivery Status", 190, "status"),
]


class TrafficPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.filters: dict = {}
        self.page = 1
        self.sort = "timestamp"
        self.descending = True
        cards = QHBoxLayout()
        self.kpis = {
            "total": KPICard("Total messages"),
            "delivered": KPICard("Delivered"),
            "failed": KPICard("Failed"),
            "blocked": KPICard("Blocked"),
            "quarantined": KPICard("Quarantined"),
            "pending": KPICard("Pending"),
        }
        for card in self.kpis.values():
            cards.addWidget(card)
        self.body.addLayout(cards)
        bar = FilterBar()
        self.dates = DateRangePicker()
        self.direction = QComboBox()
        self.direction.addItem("Yön: tümü", "all")
        for key, label in (("incoming", "Gelen"), ("outgoing", "Giden"), ("internal", "İç"), ("unknown", "Bilinmiyor")):
            self.direction.addItem(label, key)
        self.risk = QComboBox()
        self.risk.addItem("Risk: tümü", "all")
        for name in ("High", "Medium", "Low", "No Risk", "Unrated", "Unavailable"):
            self.risk.addItem(name, name)
        self.status = QComboBox()
        self.status.addItem("Durum: tümü", "all")
        for key, label in (
            ("delivered", "İletildi"), ("stripped", "Temizlendi"), ("blocked", "Engellendi"),
            ("rejected", "Reddedildi"), ("quarantined", "Karantina"), ("deleted", "Silindi"),
            ("failed", "Başarısız"), ("pending", "Beklemede"), ("unknown", "Bilinmiyor"),
        ):
            self.status.addItem(label, key)
        self.sender = QLineEdit()
        self.sender.setPlaceholderText("Gönderen")
        self.recipient = QLineEdit()
        self.recipient.setPlaceholderText("Alıcı")
        self.source_ip = QLineEdit()
        self.source_ip.setPlaceholderText("Kaynak IP")
        self.domain = QLineEdit()
        self.domain.setPlaceholderText("Domain")
        self.search = SearchBar("Konu, ileti no, tehdit")
        apply = QPushButton("Uygula")
        apply.setObjectName("Primary")
        apply.clicked.connect(self._apply)
        self.dates.changed.connect(lambda _value: self._apply())
        self.search.changed.connect(lambda _value: self._apply())
        for widget in (self.dates, self.direction, self.risk, self.status, self.sender, self.recipient, self.source_ip, self.domain, self.search, apply):
            bar.add(widget)
        self.body.addWidget(bar)
        self.note = QLabel("Büyük sayı alıcı düzeyindeki kayıttır. Benzersiz ileti sayısı kart açıklamasındadır.")
        self.note.setObjectName("Muted")
        self.body.addWidget(self.note)
        self.table = DataTable(COLUMNS)
        self.table.page_changed.connect(self._set_page)
        self.table.sort_changed.connect(self._set_sort)
        self.table.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        export = QPushButton("Excel'e aktar")
        export.clicked.connect(self._export)
        self.body.addWidget(export, alignment=Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.table, 1)

    def _collect(self) -> dict:
        filters = dict(self.dates.filters())
        filters.update({
            "direction": self.direction.currentData(),
            "risk_level": self.risk.currentData(),
            "final_status": self.status.currentData(),
            "sender": self.sender.text().strip(),
            "recipient": self.recipient.text().strip(),
            "source_ip": self.source_ip.text().strip(),
            "domain": self.domain.text().strip(),
            "search": self.search.text(),
        })
        return {key: value for key, value in filters.items() if value not in ("", None, "all")}

    def _apply(self) -> None:
        self.filters = self._collect()
        self.page = 1
        self.refresh()

    def _set_page(self, page: int) -> None:
        self.page = page
        self.refresh()

    def _set_sort(self, key: str, descending: bool) -> None:
        column = {
            "direction_label": "direction",
            "final_label": "final_status",
        }.get(key, key)
        self.sort = column
        self.descending = descending
        self.refresh()

    def refresh(self) -> None:
        counts = self.ctx.service.status_counts(self.filters)
        self.kpis["total"].set_metric(counts["total"], f"{counts['distinct']} benzersiz ileti")
        self.kpis["delivered"].set_metric(counts["delivered"], "Nihai durum iletildi", tone="success")
        self.kpis["failed"].set_metric(counts["failed"], "Teslim başarısız")
        self.kpis["blocked"].set_metric(counts["blocked"], "Politika engeli", tone="high" if counts["blocked"] else "default")
        self.kpis["quarantined"].set_metric(counts["quarantined"], "Karantinaya alınan")
        self.kpis["pending"].set_metric(counts["pending"], "Ertelenen veya kuyrukta")
        result = self.ctx.service.message_page(self.filters, page=self.page, page_size=self.table.page_size, sort=self.sort, descending=self.descending)
        self.table.set_page(result["rows"], result["total"], result["page"])

    def _export(self) -> None:
        from pathlib import Path
        from analysis.exporters import export_excel
        folder = Path(self.ctx.settings.get("export_dir"))
        try:
            path = export_excel(self.ctx.service, "traffic", self.filters, folder)
        except Exception as exc:
            self.ctx.error(f"Excel dışa aktarılamadı: {exc}")
            return
        self.ctx.success(f"Excel kaydedildi: {path.name}")
