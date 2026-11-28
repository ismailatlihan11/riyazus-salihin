"""Mailbox investigation with separate received and sent counts."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QPushButton, QTabWidget

from ui.components.chart_panel import ChartPanel
from ui.components.data_table import DataTable
from ui.components.user_profile import UserProfileWidget
from ui.pages.base import Page
from ui.styles import COLORS

MESSAGE_COLUMNS = [
    ("timestamp", "Time", 140),
    ("sender", "Sender", 200),
    ("recipient", "Recipient", 200),
    ("subject", "Subject", 160),
    ("risk_level", "Risk", 90, "risk"),
    ("final_label", "Delivery", 140, "status"),
]


class UserDetailPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.email = ""
        self.filters: dict = {}
        back = QPushButton("Kullanıcı listesine dön")
        back.clicked.connect(self._back)
        self.profile = UserProfileWidget()
        self.trend = ChartPanel("Günlük trafik")
        self.direction = ChartPanel("Gelen ve giden")
        self.threats = ChartPanel("Tehdit dağılımı")
        self.delivery = ChartPanel("Teslimat dağılımı")
        charts = QGridLayout()
        for chart in (self.trend, self.direction, self.threats, self.delivery):
            chart.set_chart_height(118)
        charts.addWidget(self.trend, 0, 0)
        charts.addWidget(self.direction, 0, 1)
        charts.addWidget(self.threats, 0, 2)
        charts.addWidget(self.delivery, 0, 3)
        self.tabs = QTabWidget()
        self.received = self._table()
        self.sent = self._table()
        self.events = self._table()
        self.history = DataTable([
            ("imported_at", "İçe aktarma", 160),
            ("period_start", "Dönem başı", 150),
            ("period_end", "Dönem sonu", 150),
            ("received", "Alınan", 90),
            ("risky_delivered", "Riskli iletilen", 120),
        ], page_size=20)
        self.history.pager.setVisible(False)
        self.tabs.addTab(self.received, "Received Emails")
        self.tabs.addTab(self.sent, "Sent Emails")
        self.tabs.addTab(self.events, "Security Events")
        self.tabs.addTab(self.history, "Risk History")
        self.body.addWidget(back, alignment=Qt.AlignmentFlag.AlignLeft)
        self.body.addWidget(self.profile)
        self.body.addWidget(self.tabs, 1)
        self.body.addLayout(charts)
        self.tabs.setMinimumHeight(230)
        self._pages = {"received": 1, "sent": 1, "events": 1}

    def _table(self) -> DataTable:
        table = DataTable(MESSAGE_COLUMNS, page_size=25, fit=True)
        table.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        table.page_changed.connect(lambda page, widget=table: self._page(widget, page))
        return table

    def _back(self) -> None:
        parent = self.parent()
        while parent is not None and not hasattr(parent, "show_list"):
            parent = parent.parent()
        if parent is not None:
            parent.show_list()

    def set_email(self, email: str, filters: dict | None = None) -> None:
        self.email = email
        self.filters = dict(filters or {})
        self._pages = {"received": 1, "sent": 1, "events": 1}
        self.refresh()

    def _page(self, table: DataTable, page: int) -> None:
        key = {self.received: "received", self.sent: "sent", self.events: "events"}[table]
        self._pages[key] = page
        self.refresh()

    def refresh(self) -> None:
        if not self.email:
            return
        detail = self.ctx.service.user_detail(self.email, self.filters)
        profile = detail["profile"]
        session = self.ctx.service.active_session()
        period = "Tüm aktif veri kümesi"
        if session and session.get("period_start"):
            period = f"{session['period_start'][:10]} — {session['period_end'][:10] if session.get('period_end') else ''}"
        counts = {
            "sent": profile["sent"] if profile else detail["sent_total"],
            "received": profile["received"] if profile else detail["received_total"],
            "risky_received": profile["risky_delivered"] if profile else None,
            "risky_sent": profile["risky_sent"] if profile else None,
            "delivered": profile["delivered"] if profile else None,
            "blocked": None,
            "quarantined": None,
        }
        if profile:
            delivery = {row["final_status"]: row["n"] for row in detail["delivery"]}
            counts["blocked"] = delivery.get("blocked", 0)
            counts["quarantined"] = delivery.get("quarantined", 0)
        self.profile.set_profile(self.email, detail["domain"], period, profile, counts)
        self._draw_trend(detail["trend"])
        self._draw_direction(detail["trend"])
        self._draw_bars(self.threats, detail["threats"], "threat_type", "Tehdit kaydı yok")
        self._draw_bars(self.delivery, detail["delivery"], "final_status", "Teslimat kaydı yok")
        self._fill(self.received, {**self.filters, "email": self.email, "email_role": "received"}, self._pages["received"])
        self._fill(self.sent, {**self.filters, "email": self.email, "email_role": "sent"}, self._pages["sent"])
        self._fill(self.events, {**self.filters, "email": self.email, "risky_only": True}, self._pages["events"])
        self.history.set_page(detail["history"], len(detail["history"]), 1)

    def _fill(self, table: DataTable, filters: dict, page: int) -> None:
        result = self.ctx.service.message_page(filters, page=page, page_size=table.page_size)
        table.set_page(result["rows"], result["total"], result["page"])

    def _draw_trend(self, rows: list[dict]) -> None:
        if not rows:
            self.trend.clear("Günlük trafik yok")
            return

        def draw(ax, points) -> None:
            xs = list(range(len(rows)))
            ax.plot(xs, [row["incoming"] or 0 for row in rows], color="#3987E8", label="Gelen")
            ax.plot(xs, [row["outgoing"] or 0 for row in rows], color="#F97316", label="Giden")
            for x, row in enumerate(rows):
                points.append((x, row["incoming"] or 0, f"{row['day']} gelen {row['incoming']}"))
            ax.set_xticks(xs)
            ax.set_xticklabels([row["day"][5:] for row in rows])
            ax.legend(facecolor=COLORS["panel_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_secondary"], fontsize=8)

        self.trend.plot(draw)

    def _draw_direction(self, rows: list[dict]) -> None:
        incoming = sum(row["incoming"] or 0 for row in rows)
        outgoing = sum(row["outgoing"] or 0 for row in rows)
        if not incoming and not outgoing:
            self.direction.clear("Yön verisi yok")
            return

        def draw(ax, points) -> None:
            bars = ax.bar(["Gelen", "Giden"], [incoming, outgoing], color=["#3987E8", "#F97316"])
            for bar, value in zip(bars, (incoming, outgoing)):
                points.append((bar.get_x() + bar.get_width() / 2, value, str(value)))

        self.direction.plot(draw)

    def _draw_bars(self, panel: ChartPanel, rows: list[dict], key: str, empty: str) -> None:
        if not rows:
            panel.clear(empty)
            return

        def draw(ax, points) -> None:
            short = {
                "Suspicious URL": "URL",
                "Malicious Attachment": "Ek",
                "Phishing": "Phish",
                "delivered": "İletildi",
                "blocked": "Engel",
                "quarantined": "Karantina",
                "deleted": "Silindi",
                "stripped": "Temiz",
                "rejected": "Red",
            }
            labels = [short.get(str(row[key]), str(row[key])) for row in rows]
            values = [row["n"] for row in rows]
            bars = ax.bar(labels, values, color="#3987E8")
            for bar, label, value in zip(bars, labels, values):
                points.append((bar.get_x() + bar.get_width() / 2, value, f"{label}: {value}"))
            ax.tick_params(axis="x", labelsize=7)

        panel.plot(draw)
