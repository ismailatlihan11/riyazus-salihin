"""Domain rankings and a drill-down into related messages."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ui.components.data_table import DataTable
from ui.components.search_bar import SearchBar
from ui.pages.base import Page

PANELS = (
    ("incoming", "Top Incoming Domains"),
    ("outgoing", "Top Outgoing Domains"),
    ("blocked", "Most Frequently Blocked Domains"),
    ("risky", "Risky External Domains"),
    ("phishing", "Domains Associated with Phishing"),
    ("malware", "Domains Associated with Malware"),
)


class DomainPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.search = SearchBar("Domain ara")
        self.search.changed.connect(lambda _value: self.refresh())
        self.body.addWidget(self.search)
        grid = QGridLayout()
        self.panels: dict[str, DataTable] = {}
        for index, (key, title) in enumerate(PANELS):
            box = QWidget()
            layout = QVBoxLayout(box)
            layout.setContentsMargins(0, 0, 0, 0)
            label = QLabel(title)
            label.setObjectName("SectionTitle")
            table = DataTable([("domain", "Domain", 180), ("n", "Messages", 90)], page_size=8)
            table.pager.setVisible(False)
            table.activated.connect(lambda row, name=key: self._drill(row["domain"]))
            layout.addWidget(label)
            layout.addWidget(table)
            self.panels[key] = table
            grid.addWidget(box, index // 3, index % 3)
        self.body.addLayout(grid)
        self.detail_title = QLabel("Domain ayrıntısı")
        self.detail_title.setObjectName("SectionTitle")
        self.detail = DataTable([
            ("timestamp", "Time", 150),
            ("sender", "Sender", 180),
            ("recipient", "Recipient", 180),
            ("threat_type", "Threat", 140),
            ("risk_level", "Risk", 100, "risk"),
            ("final_label", "Delivery", 170, "status"),
        ])
        self.detail.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        self.detail.page_changed.connect(self._detail_page)
        self.body.addWidget(self.detail_title)
        self.body.addWidget(self.detail, 1)
        self._domain = ""
        self._page = 1

    def refresh(self) -> None:
        summary = self.ctx.service.domain_summary()
        query = self.search.text().lower()
        for key, _title in PANELS:
            rows = summary.get(key) or []
            if query:
                rows = [row for row in rows if query in (row.get("domain") or "")]
            self.panels[key].set_page(rows, len(rows), 1)
        if self._domain:
            self._load_detail()

    def _drill(self, domain: str) -> None:
        self._domain = domain
        self._page = 1
        self.detail_title.setText(f"Domain ayrıntısı: {domain}")
        self._load_detail()

    def _detail_page(self, page: int) -> None:
        self._page = page
        self._load_detail()

    def _load_detail(self) -> None:
        result = self.ctx.service.message_page(
            {"domain_exact": self._domain},
            page=self._page,
            page_size=self.detail.page_size,
        )
        self.detail.set_page(result["rows"], result["total"], result["page"])
