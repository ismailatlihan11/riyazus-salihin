"""Recipient exposure and outbound score summary for one mailbox."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ui.components.kpi_card import KPICard
from ui.components.risk_badge import RiskBadge


class UserProfileWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(12)
        self.heading = QLabel("Kullanıcı")
        self.heading.setObjectName("PageTitle")
        self.meta = QLabel("")
        self.meta.setObjectName("Secondary")
        self.layout.addWidget(self.heading)
        self.layout.addWidget(self.meta)
        scores = QGridLayout()
        self.exposure = self._score_card("A. Recipient Exposure Risk Score")
        self.outbound = self._score_card("B. Outbound Sending Risk Score")
        scores.addWidget(self.exposure["frame"], 0, 0)
        scores.addWidget(self.outbound["frame"], 0, 1)
        self.layout.addLayout(scores)
        kpis = QGridLayout()
        self.kpis = {}
        for index, (key, title) in enumerate((
            ("sent", "Sent emails"),
            ("received", "Received emails"),
            ("risky_received", "Risky received"),
            ("risky_sent", "Risky sent"),
            ("delivered", "Delivered"),
            ("blocked", "Blocked"),
            ("quarantined", "Quarantined"),
        )):
            card = KPICard(title, compact=True)
            self.kpis[key] = card
            kpis.addWidget(card, 0, index)
        self.layout.addLayout(kpis)

    def _score_card(self, title: str) -> dict:
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        heading = QLabel(title)
        heading.setObjectName("SectionTitle")
        heading.setWordWrap(True)
        value = QLabel("—")
        value.setObjectName("KpiValue")
        badge = RiskBadge("Veri mevcut değil")
        badge.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        badge_row = QHBoxLayout()
        badge_row.addWidget(badge)
        badge_row.addStretch(1)
        detail = QLabel("")
        detail.setWordWrap(True)
        detail.setObjectName("Secondary")
        layout.addWidget(heading)
        layout.addWidget(value)
        layout.addLayout(badge_row)
        layout.addWidget(detail)
        return {"frame": frame, "value": value, "badge": badge, "detail": detail}

    def set_profile(self, email: str, domain: str, period: str, profile: dict | None, counts: dict) -> None:
        self.heading.setText(email)
        self.meta.setText(f"İç domain: {domain or 'Veri mevcut değil'}   ·   Dönem: {period}")
        self._fill(self.exposure, None if profile is None else profile["exposure"])
        self._fill(self.outbound, None if profile is None else profile["outbound"])
        for key, card in self.kpis.items():
            value = counts.get(key)
            card.set_metric("Veri mevcut değil" if value is None else value, "")

    def _fill(self, widgets: dict, summary: dict | None) -> None:
        if not summary or summary["score"] is None:
            widgets["value"].setText("Veri mevcut değil")
            widgets["badge"].set_level(summary["category"] if summary else "Veri mevcut değil")
            widgets["detail"].setText(summary["explanation"] if summary else "Skor için ileti yok.")
            return
        widgets["value"].setText(f"{summary['score']} / 100")
        widgets["badge"].set_level(summary["category"])
        widgets["detail"].setText(f"{summary['contributing']} ileti bu skora girdi.")
        widgets["detail"].setToolTip(summary["explanation"])
