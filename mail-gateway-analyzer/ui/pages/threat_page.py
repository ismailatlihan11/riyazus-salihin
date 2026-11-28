"""Threat name intelligence from imported detections."""

from __future__ import annotations

from ui.components.data_table import DataTable
from ui.components.date_range import DateRangePicker
from ui.pages.base import Page


class ThreatPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.dates = DateRangePicker()
        self.dates.changed.connect(lambda _value: self.refresh())
        self.table = DataTable([
            ("threat_name", "Threat", 200),
            ("threat_type", "Type", 150),
            ("engine", "Engine", 140),
            ("risk_level", "Risk", 110, "risk"),
            ("detections", "Detections", 100),
            ("delivered", "Delivered", 100),
            ("users", "Users", 80),
            ("last_seen", "Last seen", 150),
        ], page_size=100)
        self.table.pager.setVisible(False)
        self.table.activated.connect(self._open)
        self.body.addWidget(self.dates)
        self.body.addWidget(self.table, 1)

    def refresh(self) -> None:
        rows = self.ctx.service.threat_intelligence(self.dates.filters())
        self.table.set_page(rows, len(rows), 1)

    def _open(self, row: dict) -> None:
        result = self.ctx.service.message_page({"search": row["threat_name"], "risky_only": True}, page=1, page_size=1)
        if result["rows"]:
            self.ctx.open_message.emit(result["rows"][0]["id"])
        else:
            self.ctx.warning("Bu tehdit adı için ileti kaydı bulunamadı.")
