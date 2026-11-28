"""Export center. Files are written from the active dataset."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QComboBox, QFormLayout, QFrame, QLabel, QPushButton, QVBoxLayout

from analysis.exporters import export_excel, export_pdf
from ui.components.date_range import DateRangePicker
from ui.pages.base import Page

REPORTS = (
    ("executive", "Daily Executive Summary"),
    ("traffic", "Complete Mail Traffic"),
    ("security", "Security Findings"),
    ("risky", "Risky Delivered Messages"),
    ("users", "User Traffic"),
    ("exposure", "User Risk Exposure"),
    ("outbound", "Outbound Security"),
    ("domains", "Domain Analysis"),
)


class ReportsPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        frame = QFrame()
        frame.setObjectName("Panel")
        form = QFormLayout(frame)
        self.report = QComboBox()
        for key, label in REPORTS:
            self.report.addItem(label, key)
        self.format = QComboBox()
        self.format.addItem("Excel", "xlsx")
        self.format.addItem("PDF", "pdf")
        self.dates = DateRangePicker()
        self.note = QLabel("Raporlar etkin veri kümesindeki gerçek kayıtlardan üretilir.")
        self.note.setObjectName("Secondary")
        self.note.setWordWrap(True)
        run = QPushButton("Dışa aktar")
        run.setObjectName("Primary")
        run.clicked.connect(self._export)
        form.addRow("Rapor", self.report)
        form.addRow("Biçim", self.format)
        form.addRow("Dönem", self.dates)
        form.addRow(self.note)
        form.addRow(run)
        self.body.addWidget(frame)
        self.body.addStretch(1)

    def _export(self) -> None:
        folder = Path(self.ctx.settings.get("export_dir"))
        filters = self.dates.filters()
        kind = self.report.currentData()
        try:
            if self.format.currentData() == "pdf":
                path = export_pdf(self.ctx.service, kind, filters, folder)
            else:
                path = export_excel(self.ctx.service, kind, filters, folder)
        except Exception as exc:
            self.ctx.error(f"Rapor oluşturulamadı: {exc}")
            return
        self.ctx.success(f"Rapor kaydedildi: {path}")
