"""Detected messages that still reached a recipient."""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QGridLayout, QLabel, QVBoxLayout, QWidget

from ui.components.data_table import DataTable
from ui.components.date_range import DateRangePicker
from ui.components.filter_bar import FilterBar
from ui.components.kpi_card import KPICard
from ui.pages.base import Page


class RiskyDeliveredPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.page = 1
        banner = QLabel("Uyarı: tehdit tespit edilmesine rağmen alıcıya ulaşan iletiler. Temizlenen, karantina ve bilinmeyen teslimat ayrı etiketlenir.")
        banner.setWordWrap(True)
        banner.setObjectName("Secondary")
        self.body.addWidget(banner)
        cards = QGridLayout()
        self.kpis = {
            "total": KPICard("Total Risky Delivered", "risky", compact=True),
            "high": KPICard("High Risk Delivered", "risky", compact=True),
            "medium": KPICard("Medium Risk Delivered", "risky", compact=True),
            "phishing": KPICard("Phishing Delivered", "threat", compact=True),
            "malware": KPICard("Malware Delivered", "threat", compact=True),
            "url": KPICard("Suspicious URL Delivered", "domain", compact=True),
        }
        for index, card in enumerate(self.kpis.values()):
            cards.addWidget(card, index // 3, index % 3)
        self.body.addLayout(cards)
        bar = FilterBar()
        self.dates = DateRangePicker()
        filters = QWidget()
        filters_layout = QVBoxLayout(filters)
        filters_layout.setContentsMargins(0, 0, 0, 0)
        filters_layout.setSpacing(8)
        filters_layout.addWidget(bar)
        filters_layout.addWidget(self.dates)
        self.boxes = {}
        for key, label in (("High", "High"), ("Medium", "Medium"), ("Low", "Low"), ("Unrated", "Unrated"), ("Unavailable", "Unavailable")):
            box = QCheckBox(label)
            box.setChecked(key in {"High", "Medium", "Low"})
            box.stateChanged.connect(lambda _state: self.refresh())
            self.boxes[key] = box
            bar.add(box)
        self.dates.changed.connect(lambda _value: self.refresh())
        self.body.addWidget(filters)
        self.table = DataTable([
            ("timestamp", "Time", 140),
            ("sender", "Sender", 180),
            ("recipient", "Recipient", 180),
            ("subject", "Subject", 140),
            ("threat_name", "Threat", 120),
            ("risk_level", "Risk", 90, "risk"),
            ("final_label", "Delivery", 150, "status"),
        ], fit=True)
        self.table.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        self.table.page_changed.connect(self._set_page)
        self.body.addWidget(self.table, 1)

    def _set_page(self, page: int) -> None:
        self.page = page
        self._load()

    def refresh(self) -> None:
        self.page = 1
        filters = dict(self.dates.filters())
        summary = self.ctx.service.risky_summary(filters)
        self.kpis["total"].set_metric(summary.get("total", 0), "High, Medium veya Low risk ile iletildi", tone="critical" if summary.get("total") else "default")
        self.kpis["high"].set_metric(summary.get("high", 0), "Yüksek risk ve iletildi", tone="high" if summary.get("high") else "default")
        self.kpis["medium"].set_metric(summary.get("medium", 0), "Orta risk ve iletildi", tone="medium" if summary.get("medium") else "default")
        self.kpis["phishing"].set_metric(summary.get("phishing", 0), "Oltalama tespit edilip iletildi")
        self.kpis["malware"].set_metric(summary.get("malware", 0), "Zararlı yazılım tespit edilip iletildi")
        self.kpis["url"].set_metric(summary.get("url", 0), "Şüpheli URL tespit edilip iletildi")
        self._load()

    def _load(self) -> None:
        filters = dict(self.dates.filters())
        selected = [key for key, box in self.boxes.items() if box.isChecked()]
        filters["risky_delivered_only"] = True
        if selected:
            filters["risk_levels"] = selected
        result = self.ctx.service.message_page(filters, page=self.page, page_size=self.table.page_size)
        self.table.set_page(result["rows"], result["total"], result["page"])
