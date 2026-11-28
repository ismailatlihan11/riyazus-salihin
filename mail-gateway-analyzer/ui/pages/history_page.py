"""Imported sessions and same-granularity trend comparison."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton

from ui.components.chart_panel import ChartPanel
from ui.components.data_table import DataTable
from ui.dialogs.confirmation_dialog import confirm
from ui.pages.base import Page
from ui.styles import COLORS


class HistoryPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        controls = QHBoxLayout()
        self.granularity = QComboBox()
        self.granularity.addItem("Günlük oturumlar", "daily")
        self.granularity.addItem("Haftalık oturumlar", "weekly")
        self.granularity.addItem("Aylık oturumlar", "monthly")
        self.granularity.currentIndexChanged.connect(lambda _index: self.refresh())
        activate = QPushButton("Seçili oturumu etkinleştir")
        activate.setObjectName("Primary")
        activate.clicked.connect(self._activate)
        remove = QPushButton("Seçili oturumu sil")
        remove.clicked.connect(self._delete)
        controls.addWidget(QLabel("Karşılaştırma"))
        controls.addWidget(self.granularity)
        controls.addStretch(1)
        controls.addWidget(activate)
        controls.addWidget(remove)
        self.note = QLabel("Farklı uzunluktaki rapor dönemleri aynı grafikte birleştirilmez.")
        self.note.setObjectName("Muted")
        self.table = DataTable([
            ("id", "ID", 60),
            ("imported_at", "Import Date", 160),
            ("period", "Reporting Period", 220),
            ("source_label", "Source File", 220),
            ("total_messages", "Total Messages", 120),
            ("risky_messages", "Risky Messages", 120),
            ("risky_delivered", "Delivered Risky Messages", 170),
            ("status", "Analysis Status", 120),
        ], page_size=20)
        self.table.pager.setVisible(False)
        self.chart = ChartPanel("Oturum eğilimi")
        self.body.addLayout(controls)
        self.body.addWidget(self.note)
        self.body.addWidget(self.table)
        self.body.addWidget(self.chart, 1)
        self._sessions: list[dict] = []

    def refresh(self) -> None:
        payload = self.ctx.service.history_trends()
        rows = []
        for session in payload["sessions"]:
            rows.append({
                **session,
                "period": f"{(session.get('period_start') or 'Veri mevcut değil')[:10]} — {(session.get('period_end') or 'Veri mevcut değil')[:10]}",
            })
        self._sessions = rows
        self.table.set_page(rows, len(rows), 1)
        selected = self.granularity.currentData()
        matched = [row for row in rows if row["granularity"] == selected]
        skipped = len(rows) - len(matched)
        self.note.setText(
            f"{len(matched)} oturum bu periyotta. {skipped} oturum farklı rapor uzunluğu nedeniyle grafik dışında bırakıldı."
        )
        if not matched:
            self.chart.clear("Bu periyotta karşılaştırılacak oturum yok")
            return
        matched = list(reversed(matched))

        def draw(ax, points) -> None:
            xs = list(range(len(matched)))
            labels = [row["imported_at"][5:16] for row in matched]
            series = (
                ("total_messages", "Toplam trafik", "#3987E8"),
                ("risky_messages", "Tehdit", "#F97316"),
                ("risky_delivered", "Riskli iletilen", "#EF4444"),
                ("exposure_proxy", "Maruziyet göstergesi", "#EAB308"),
            )
            for key, label, color in series:
                ys = [row.get(key) or 0 for row in matched]
                ax.plot(xs, ys, color=color, label=label, linewidth=1.8)
                for x, y, row in zip(xs, ys, matched):
                    points.append((x, y, f"{row['imported_at']}\n{label}: {y}"))
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, rotation=20)
            ax.legend(facecolor=COLORS["panel_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text_secondary"], fontsize=8)

        self.chart.plot(draw)

    def _selected(self) -> dict | None:
        rows = self.table.selected_rows()
        return rows[0] if rows else None

    def _activate(self) -> None:
        row = self._selected()
        if not row:
            self.ctx.warning("Etkinleştirmek için bir oturum seçin.")
            return
        self.ctx.service.set_active_session(row["id"])
        self.ctx.data_changed.emit()
        self.ctx.success("Aktif veri kümesi güncellendi.")

    def _delete(self) -> None:
        row = self._selected()
        if not row:
            self.ctx.warning("Silmek için bir oturum seçin.")
            return
        if not confirm(self, "Oturumu sil", "Seçili içe aktarma ve iletileri silinecek. Bu işlem geri alınamaz."):
            return
        self.ctx.service.delete_session(row["id"])
        self.ctx.data_changed.emit()
        self.ctx.success("Oturum silindi.")
