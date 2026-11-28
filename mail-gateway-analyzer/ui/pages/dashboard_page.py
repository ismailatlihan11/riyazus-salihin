"""SOC dashboard bound to the active import session."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ui.components.chart_panel import ChartPanel
from ui.components.data_table import DataTable
from ui.components.empty_state import EmptyState
from ui.components.kpi_card import KPICard
from ui.pages.base import Page
from ui.styles import COLORS

SERIES = (
    ("incoming", "Gelen", "#3987E8"),
    ("outgoing", "Giden", "#52A7F8"),
    ("delivered", "İletilen", "#22C55E"),
    ("blocked", "Engellenen", "#EF4444"),
)
RISK_ORDER = (
    ("High", "High", "#F97316"),
    ("Medium", "Medium", "#EAB308"),
    ("Low", "Low", "#3B82F6"),
    ("No Risk", "No Risk", "#22C55E"),
    ("Unrated", "Unrated", "#94A3B8"),
    ("Unavailable", "Unavailable", "#71839B"),
)


def _delta(current: int, previous: dict | None, key: str) -> str | None:
    if not previous or previous.get(key) in (None, 0):
        return None
    change = (current - previous[key]) / previous[key] * 100
    sign = "+" if change > 0 else ""
    return f"{sign}{change:.0f}% önceki dönem"


class DashboardPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.empty = EmptyState()
        self.empty.action.connect(lambda: self.ctx.navigate.emit("import"))
        self.content = QWidget()
        content_layout = QGridLayout(self.content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(14)
        self.cards = {
            "total": KPICard("Total Emails", "mail"),
            "incoming": KPICard("Incoming Emails", "traffic"),
            "outgoing": KPICard("Outgoing Emails", "traffic"),
            "delivered": KPICard("Successfully Delivered", "security"),
            "blocked": KPICard("Blocked / Quarantined", "blocked"),
            "risky": KPICard("Risky Emails Delivered", "risky"),
        }
        for index, card in enumerate(self.cards.values()):
            content_layout.addWidget(card, 0, index)
        self.trend = ChartPanel("Email Traffic Trend")
        self.threats = ChartPanel("Threat Distribution")
        content_layout.addWidget(self.trend, 1, 0, 1, 3)
        content_layout.addWidget(self.threats, 1, 3, 1, 3)
        self.users = DataTable([
            ("email", "User", 220),
            ("risky_delivered", "Received Risky Emails", 160),
            ("high_received", "High Risk", 100),
            ("score", "Exposure Score", 140, "score"),
            ("category", "Risk Category", 140, "risk"),
        ], page_size=8)
        self.users.pager.setVisible(False)
        self.users.activated.connect(lambda row: self.ctx.open_user.emit(row["email"]))
        self.events = DataTable([
            ("timestamp", "Time", 150),
            ("sender", "Sender", 180),
            ("recipient", "Recipient", 180),
            ("threat_name", "Threat", 140),
            ("risk_level", "Risk", 100, "risk"),
            ("final_label", "Delivery Status", 180, "status"),
        ], page_size=8)
        self.events.pager.setVisible(False)
        self.events.activated.connect(lambda row: self.ctx.open_message.emit(row["id"]))
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_title = QLabel("Top Risky Users")
        left_title.setObjectName("SectionTitle")
        left_layout.addWidget(left_title)
        left_layout.addWidget(self.users)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_title = QLabel("Recent Security Events")
        right_title.setObjectName("SectionTitle")
        right_layout.addWidget(right_title)
        right_layout.addWidget(self.events)
        content_layout.addWidget(left, 2, 0, 1, 3)
        content_layout.addWidget(right, 2, 3, 1, 3)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.content)
        self.body.addWidget(self.empty)
        self.body.addWidget(scroll, 1)
        self.subtitle = QLabel("DDEI 5.1 - Günlük Email Security Analizi")
        self.subtitle.setObjectName("Secondary")
        self.body.insertWidget(0, self.subtitle)

    def refresh(self) -> None:
        data = self.ctx.service.dashboard()
        has_rows = data["counts"]["total"] > 0
        self.empty.setVisible(not self.ctx.service.has_data())
        self.content.setVisible(True)
        counts = data["counts"]
        comparison = data["comparison"]
        blocked = counts["blocked"] + counts["quarantined"] + counts["rejected"] + counts["deleted"]
        previous_blocked = None
        if comparison:
            previous_blocked = comparison["blocked"] + comparison["quarantined"] + comparison["rejected"] + comparison["deleted"]
        self.cards["total"].set_metric(counts["total"], f"Alıcı düzeyinde kayıt · {counts['distinct']} benzersiz ileti", _delta(counts["total"], comparison, "total"))
        self.cards["incoming"].set_metric(data["incoming"], "Gelen yön olarak sınıflanan kayıt", None)
        self.cards["outgoing"].set_metric(data["outgoing"], "Giden yön olarak sınıflanan kayıt", None)
        self.cards["delivered"].set_metric(counts["delivered"], "Nihai durum: iletildi", _delta(counts["delivered"], comparison, "delivered"), "success")
        self.cards["blocked"].set_metric(
            blocked,
            f"Engellenen {counts['blocked']} · Karantina {counts['quarantined']} · Silinen {counts['deleted']}",
            _delta(blocked, {"blocked": previous_blocked} if previous_blocked else None, "blocked"),
            "high" if blocked else "default",
        )
        self.cards["risky"].set_metric(
            data["risky_delivered"],
            "Tespit edilip alıcıya ulaşan kayıt. Temizlenen veya karantina ayrıdır.",
            None,
            "critical" if data["risky_delivered"] else "default",
        )
        self._draw_trend(data["trend"])
        self._draw_threats(data["threat_dist"])
        users = []
        for user in data["top_users"]:
            users.append({
                "email": user["email"],
                "risky_delivered": user["risky_delivered"],
                "high_received": user["high_received"],
                "score": user["exposure"]["score"],
                "category": user["exposure"]["category"],
            })
        self.users.set_page(users, len(users), 1)
        self.events.set_page(data["recent"], len(data["recent"]), 1)
        if self.ctx.service.has_data() and not has_rows:
            self.subtitle.setText("DDEI 5.1 - Günlük Email Security Analizi · Seçili dönemde kayıt yok")
        else:
            self.subtitle.setText("DDEI 5.1 - Günlük Email Security Analizi")

    def _draw_trend(self, rows: list[dict]) -> None:
        if not rows:
            self.trend.clear("Bu dönemde zaman serisi yok")
            return

        def draw(ax, points) -> None:
            xs = list(range(len(rows)))
            labels = [row["day"][5:] for row in rows]
            for key, label, color in SERIES:
                ys = [row[key] or 0 for row in rows]
                ax.plot(xs, ys, color=color, linewidth=1.8, label=label)
                for x, y, row in zip(xs, ys, rows):
                    points.append((x, y, f"{row['day']}\n{label}: {y}"))
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, rotation=0)
            ax.legend(facecolor=COLORS["panel_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_secondary"], fontsize=8)
            ax.set_ylabel("Kayıt")

        self.trend.plot(draw)

    def _draw_threats(self, dist: dict) -> None:
        if not any(dist.values()):
            self.threats.clear("Risk dağılımı için kayıt yok")
            return

        def draw(ax, points) -> None:
            labels = [item[1] for item in RISK_ORDER]
            values = [dist.get(item[0], 0) for item in RISK_ORDER]
            colors = [item[2] for item in RISK_ORDER]
            bars = ax.bar(labels, values, color=colors)
            for bar, label, value in zip(bars, labels, values):
                points.append((bar.get_x() + bar.get_width() / 2, value, f"{label}: {value}"))
            ax.legend(handles=bars, labels=labels, facecolor=COLORS["panel_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_secondary"], fontsize=8)
            ax.set_ylabel("Kayıt")

        self.threats.plot(draw)
