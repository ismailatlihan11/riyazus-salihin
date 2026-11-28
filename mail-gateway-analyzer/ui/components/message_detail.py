"""Full message investigation view."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QLabel,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from analysis.normalize import FINAL_LABELS, display_value
from ui.components.risk_badge import RiskBadge
from ui.components.status_badge import StatusBadge


class MessageDetailWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        self.layout = QVBoxLayout(inner)
        self.layout.setContentsMargins(8, 8, 8, 8)
        self.layout.setSpacing(12)
        scroll.setWidget(inner)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)
        self._inner = self.layout

    def set_message(self, row: dict) -> None:
        while self._inner.count():
            item = self._inner.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._section("İleti özeti", [
            ("Message ID", row.get("message_id")),
            ("DDEI Internal ID", row.get("internal_id")),
            ("Gönderen", row.get("sender")),
            ("Alıcı", row.get("recipient")),
            ("Konu", row.get("subject")),
            ("Zaman", row.get("timestamp")),
            ("Kaynak IP", row.get("source_ip")),
            ("Yön", row.get("direction")),
        ])
        security = QWidget()
        form = QFormLayout(security)
        risk = RiskBadge(row.get("risk_level"))
        status = StatusBadge(row.get("outcome_class"), row.get("final_label"))
        form.addRow("Risk", risk)
        form.addRow("Teslimat", status)
        for label, key in (
            ("Tehdit türü", "threat_type"),
            ("Tehdit adı", "threat_name"),
            ("Motor", "engine"),
            ("Ek", "attachment"),
            ("Dosya özeti", "file_hash"),
            ("Şüpheli URL", "urls"),
            ("Politika", "policy"),
            ("Kural", "rule_name"),
        ):
            form.addRow(label, QLabel(display_value(row.get(key))))
        self._wrap("Güvenlik analizi", security)
        self._section("Teslimat analizi", [
            ("Politika eylemi", row.get("action_raw")),
            ("Son durum", row.get("status_raw")),
            ("Normalize nihai durum", FINAL_LABELS.get(row.get("final_status"), display_value(row.get("final_status")))),
            ("Teslimat güveni", row.get("delivery_confidence")),
        ])
        timeline = QVBoxLayout()
        holder = QWidget()
        holder.setLayout(timeline)
        events = row.get("events") or []
        if not events:
            timeline.addWidget(QLabel("Zaman çizelgesi için olay kaydı yok."))
        for event in events:
            text = (
                f"{display_value(event.get('timestamp'))}  ·  {display_value(event.get('event_name'))}\n"
                f"Eylem: {display_value(event.get('action'))}   Durum: {display_value(event.get('status'))}\n"
                f"{display_value(event.get('description'))}"
            )
            label = QLabel(text)
            label.setWordWrap(True)
            label.setObjectName("Secondary")
            timeline.addWidget(label)
        self._wrap("İşleme zaman çizelgesi", holder)
        raw = QPlainTextEdit()
        raw.setReadOnly(True)
        raw.setPlainText(_format_raw(row.get("raw") or {}))
        raw.setMinimumHeight(140)
        self._wrap("Orijinal DDEI değerleri", raw)

    def _section(self, title: str, pairs: list[tuple[str, object]]) -> None:
        form_host = QWidget()
        form = QFormLayout(form_host)
        for label, value in pairs:
            form.addRow(label, QLabel(display_value(value)))
        self._wrap(title, form_host)

    def _wrap(self, title: str, widget: QWidget) -> None:
        frame = QFrame()
        frame.setObjectName("Panel")
        layout = QVBoxLayout(frame)
        heading = QLabel(title)
        heading.setObjectName("SectionTitle")
        layout.addWidget(heading)
        layout.addWidget(widget)
        self._inner.addWidget(frame)


def _format_raw(raw: dict) -> str:
    if not raw:
        return "Veri mevcut değil"
    return "\n".join(f"{key}: {value}" for key, value in raw.items())
