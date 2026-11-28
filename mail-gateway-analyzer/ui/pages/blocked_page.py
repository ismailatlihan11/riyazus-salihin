"""Blocked, rejected, quarantined, deleted, failed, and pending records."""

from __future__ import annotations

from PySide6.QtWidgets import QTabWidget

from ui.components.data_table import DataTable
from ui.pages.base import Page

TABS = (
    ("blocked", "Blocked", "blocked"),
    ("rejected", "Rejected", "rejected"),
    ("quarantined", "Quarantined", "quarantined"),
    ("deleted", "Deleted", "deleted"),
    ("failed", "Failed Delivery", "failed"),
    ("pending", "Pending", "pending"),
)
COLUMNS = [
    ("timestamp", "Time", 150),
    ("sender", "Sender", 180),
    ("recipient", "Recipient", 180),
    ("subject", "Subject", 200),
    ("action_raw", "Policy Action", 140),
    ("status_raw", "Latest Status", 140),
    ("final_label", "Normalized Status", 180, "status"),
    ("policy", "Policy", 140),
    ("rule_name", "Rule", 140),
    ("description", "Reason", 180),
]


class BlockedPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.tabs = QTabWidget()
        self.tables: dict[str, DataTable] = {}
        self.pages = {key: 1 for key, _label, _status in TABS}
        for key, label, _status in TABS:
            table = DataTable(COLUMNS)
            table.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
            table.page_changed.connect(lambda page, name=key: self._set_page(name, page))
            self.tables[key] = table
            self.tabs.addTab(table, label)
        self.tabs.currentChanged.connect(lambda _index: self.refresh())
        self.body.addWidget(self.tabs, 1)

    def _set_page(self, key: str, page: int) -> None:
        self.pages[key] = page
        self._load(key)

    def refresh(self) -> None:
        key = TABS[self.tabs.currentIndex()][0]
        self._load(key)

    def _load(self, key: str) -> None:
        status = dict((item[0], item[2]) for item in TABS)[key]
        result = self.ctx.service.message_page(
            {"final_status": status},
            page=self.pages[key],
            page_size=self.tables[key].page_size,
        )
        self.tables[key].set_page(result["rows"], result["total"], result["page"])
