"""Threat analytics grouped by detection class."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit, QPushButton

from ui.components.chart_panel import ChartPanel
from ui.components.data_table import DataTable
from ui.components.date_range import DateRangePicker
from ui.components.filter_bar import FilterBar
from ui.pages.base import Page
from ui.styles import COLORS


class SecurityPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.filters: dict = {}
        self.page = 1
        bar = FilterBar()
        self.dates = DateRangePicker()
        self.risk = QComboBox()
        self.risk.addItem("Risk: tümü", "all")
        for name in ("High", "Medium", "Low", "No Risk", "Unrated", "Unavailable"):
            self.risk.addItem(name, name)
        self.threat = QComboBox()
        self.threat.addItem("Tür: tümü", "all")
        for name in ("Malware", "Phishing", "Suspicious URL", "Malicious Attachment", "Spam / Graymail", "DLP", "Content Violation", "Other"):
            self.threat.addItem(name, name)
        self.status = QComboBox()
        self.status.addItem("Durum: tümü", "all")
        for key, label in (("delivered", "İletildi"), ("stripped", "Temizlendi"), ("quarantined", "Karantina"), ("blocked", "Engellendi"), ("deleted", "Silindi"), ("unknown", "Bilinmiyor")):
            self.status.addItem(label, key)
        self.sender = QLineEdit()
        self.sender.setPlaceholderText("Gönderen")
        self.recipient = QLineEdit()
        self.recipient.setPlaceholderText("Alıcı")
        self.domain = QLineEdit()
        self.domain.setPlaceholderText("Domain")
        self.action = QLineEdit()
        self.action.setPlaceholderText("Eylem")
        apply = QPushButton("Uygula")
        apply.setObjectName("Primary")
        apply.clicked.connect(self._apply)
        self.dates.changed.connect(lambda _value: self._apply())
        for widget in (self.dates, self.risk, self.threat, self.status, self.sender, self.recipient, self.domain, self.action, apply):
            bar.add(widget)
        self.chart = ChartPanel("Tehdit dağılımı")
        self.names = DataTable([
            ("threat_name", "Threat name", 220),
            ("threat_type", "Type", 150),
            ("risk_level", "Risk", 110, "risk"),
            ("n", "Count", 80),
        ], page_size=20)
        self.names.pager.setVisible(False)
        self.names.activated.connect(self._open_threat)
        self.messages = DataTable([
            ("timestamp", "Time", 150),
            ("sender", "Sender", 180),
            ("recipient", "Recipient", 180),
            ("threat_name", "Threat", 160),
            ("risk_level", "Risk", 100, "risk"),
            ("final_label", "Delivery", 180, "status"),
        ])
        self.messages.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        self.messages.page_changed.connect(self._set_page)
        row = QHBoxLayout()
        row.addWidget(self.chart, 1)
        row.addWidget(self.names, 1)
        self.body.addWidget(bar)
        self.body.addLayout(row)
        self.body.addWidget(self.messages, 1)

    def _apply(self) -> None:
        filters = dict(self.dates.filters())
        filters.update({
            "risk_level": self.risk.currentData(),
            "threat_type": self.threat.currentData(),
            "final_status": self.status.currentData(),
            "sender": self.sender.text().strip(),
            "recipient": self.recipient.text().strip(),
            "domain": self.domain.text().strip(),
            "action": self.action.text().strip(),
            "risky_only": True,
        })
        self.filters = {key: value for key, value in filters.items() if value not in ("", None, "all")}
        self.page = 1
        self.refresh()

    def _set_page(self, page: int) -> None:
        self.page = page
        self._load_messages()

    def refresh(self) -> None:
        if not self.filters:
            self._apply()
            return
        summary = self.ctx.service.security_summary(self.filters)
        groups = summary["groups"]
        if not groups:
            self.chart.clear("Tehdit kaydı yok")
        else:
            def draw(ax, points) -> None:
                labels = [row["threat_type"] for row in groups]
                values = [row["n"] for row in groups]
                bars = ax.bar(labels, values, color="#3987E8")
                for bar, label, value in zip(bars, labels, values):
                    points.append((bar.get_x() + bar.get_width() / 2, value, f"{label}: {value}"))
                ax.tick_params(axis="x", labelrotation=20)
                ax.legend(handles=bars[:1], labels=["Tespit"], facecolor=COLORS["panel_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_secondary"])
            self.chart.plot(draw)
        self.names.set_page(summary["names"], len(summary["names"]), 1)
        self._load_messages()

    def _load_messages(self) -> None:
        result = self.ctx.service.message_page(self.filters, page=self.page, page_size=self.messages.page_size)
        self.messages.set_page(result["rows"], result["total"], result["page"])

    def _open_threat(self, row: dict) -> None:
        self.filters["search"] = row["threat_name"]
        self.page = 1
        self._load_messages()
