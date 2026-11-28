"""Persistent local configuration. Nothing is sent off the machine."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.paths import default_database_path
from ui.dialogs.confirmation_dialog import confirm
from ui.pages.base import Page


class SettingsPage(Page):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._general(), "General")
        self.tabs.addTab(self._ddei(), "DDEI")
        self.tabs.addTab(self._domains(), "Email Domains")
        self.tabs.addTab(self._risk(), "Risk Scoring")
        self.tabs.addTab(self._database(), "Database")
        self.tabs.addTab(self._reports(), "Reports")
        save = QPushButton("Ayarları kaydet")
        save.setObjectName("Primary")
        save.clicked.connect(self._save)
        self.body.addWidget(self.tabs, 1)
        self.body.addWidget(save)

    def _general(self) -> QWidget:
        host, form = self._form()
        self.language = QComboBox()
        self.language.addItem("Türkçe", "tr")
        self.language.addItem("English", "en")
        self.timezone = QLineEdit()
        self.period = QComboBox()
        self.period.addItem("Tüm veri", "all")
        self.period.addItem("Son 7 gün", "7")
        self.period.addItem("Son 30 gün", "30")
        self.theme = QLabel("Dark SOC. Tema sabittir ve günlük operasyon için koyu lacivert palet kullanır.")
        self.theme.setWordWrap(True)
        form.addRow("Dil", self.language)
        form.addRow("Saat dilimi", self.timezone)
        form.addRow("Varsayılan dönem", self.period)
        form.addRow("Tema", self.theme)
        return host

    def _ddei(self) -> QWidget:
        host, form = self._form()
        self.version = QLabel("5.1")
        self.mode = QLabel("MTA")
        self.mappings = QPlainTextEdit()
        self.mappings.setPlaceholderText("quarantine folder=quarantined\npolicy drop=deleted")
        note = QLabel("Her satır: ifade=nihai durum. Desteklenen durumlar: delivered, stripped, quarantined, deleted, blocked, rejected, failed, pending, unknown.")
        note.setWordWrap(True)
        note.setObjectName("Muted")
        form.addRow("Ürün sürümü", self.version)
        form.addRow("Dağıtım modu", self.mode)
        form.addRow("Durum eşlemeleri", self.mappings)
        form.addRow(note)
        return host

    def _domains(self) -> QWidget:
        host, form = self._form()
        self.domains = QPlainTextEdit()
        self.domains.setPlaceholderText("sirket.com")
        note = QLabel("Her satıra bir iç domain. Boş bırakılırsa kullanıcı listesi tüm adresleri gösterir ve yön, logdaki alan dolu değilse unknown kalır.")
        note.setWordWrap(True)
        note.setObjectName("Muted")
        form.addRow("İç domainler", self.domains)
        form.addRow(note)
        return host

    def _risk(self) -> QWidget:
        host, form = self._form()
        self.weights = {}
        for key, label in (
            ("High", "High ağırlığı"),
            ("Medium", "Medium ağırlığı"),
            ("Low", "Low ağırlığı"),
            ("Unrated", "Unrated ağırlığı"),
            ("scale", "Ölçek"),
            ("medium_threshold", "Orta eşik"),
            ("high_threshold", "Yüksek eşik"),
            ("critical_threshold", "Kritik eşik"),
        ):
            field = QLineEdit()
            self.weights[key] = field
            form.addRow(label, field)
        note = QLabel("Skor = 100 × (1 − e^(−ağırlıklı toplam / ölçek)). Unavailable risk katkı vermez. Temiz ileti katkısı 0'dır.")
        note.setWordWrap(True)
        note.setObjectName("Muted")
        form.addRow(note)
        return host

    def _database(self) -> QWidget:
        host, form = self._form()
        self.db_path = QLabel(str(self.ctx.db.path))
        self.db_path.setWordWrap(True)
        browse = QPushButton("Veritabanı konumu")
        browse.clicked.connect(self._pick_db)
        self.retention = QSpinBox()
        self.retention.setRange(0, 3650)
        self.retention.setSuffix(" gün (0 = sakla)")
        wipe = QPushButton("Geçmiş veriyi sil")
        wipe.clicked.connect(self._wipe)
        form.addRow("Konum", self.db_path)
        form.addRow(browse)
        form.addRow("Saklama", self.retention)
        form.addRow(wipe)
        return host

    def _reports(self) -> QWidget:
        host, form = self._form()
        self.export_dir = QLineEdit()
        browse = QPushButton("Klasör seç")
        browse.clicked.connect(self._pick_export)
        self.pdf_page = QComboBox()
        self.pdf_page.addItems(["A4"])
        self.excel_raw = QComboBox()
        self.excel_raw.addItem("Özet kolonlar", False)
        self.excel_raw.addItem("Ham JSON dahil değil", False)
        form.addRow("Dışa aktarma klasörü", self.export_dir)
        form.addRow(browse)
        form.addRow("PDF", self.pdf_page)
        form.addRow("Excel", self.excel_raw)
        return host

    def _form(self):
        host = QWidget()
        layout = QVBoxLayout(host)
        form = QFormLayout()
        layout.addLayout(form)
        layout.addStretch(1)
        return host, form

    def refresh(self) -> None:
        settings = self.ctx.settings.all()
        self.language.setCurrentIndex(max(0, self.language.findData(settings["language"])))
        self.timezone.setText(settings["timezone"])
        self.period.setCurrentIndex(max(0, self.period.findData(settings["default_period"])))
        self.domains.setPlainText("\n".join(settings["internal_domains"]))
        lines = [f"{key}={value}" for key, value in (settings.get("status_mappings") or {}).items()]
        self.mappings.setPlainText("\n".join(lines))
        risk = settings["risk"]
        self.weights["High"].setText(str(risk["base"]["High"]))
        self.weights["Medium"].setText(str(risk["base"]["Medium"]))
        self.weights["Low"].setText(str(risk["base"]["Low"]))
        self.weights["Unrated"].setText(str(risk["base"]["Unrated"]))
        self.weights["scale"].setText(str(risk["scale"]))
        self.weights["medium_threshold"].setText(str(risk["thresholds"]["medium"]))
        self.weights["high_threshold"].setText(str(risk["thresholds"]["high"]))
        self.weights["critical_threshold"].setText(str(risk["thresholds"]["critical"]))
        self.retention.setValue(int(settings["retention_days"] or 0))
        self.export_dir.setText(settings["export_dir"])
        self.db_path.setText(str(self.ctx.db.path))

    def _save(self) -> None:
        try:
            risk = self.ctx.settings.get("risk")
            risk["base"]["High"] = float(self.weights["High"].text())
            risk["base"]["Medium"] = float(self.weights["Medium"].text())
            risk["base"]["Low"] = float(self.weights["Low"].text())
            risk["base"]["Unrated"] = float(self.weights["Unrated"].text())
            risk["scale"] = float(self.weights["scale"].text())
            risk["thresholds"]["medium"] = float(self.weights["medium_threshold"].text())
            risk["thresholds"]["high"] = float(self.weights["high_threshold"].text())
            risk["thresholds"]["critical"] = float(self.weights["critical_threshold"].text())
        except ValueError:
            self.ctx.error("Risk ayarlarındaki sayılar okunamadı.")
            return
        mappings = {}
        for line in self.mappings.toPlainText().splitlines():
            if "=" not in line:
                continue
            phrase, target = line.split("=", 1)
            mappings[phrase.strip()] = target.strip()
        domains = [line.strip().lower() for line in self.domains.toPlainText().splitlines() if line.strip()]
        self.ctx.settings.update({
            "language": self.language.currentData(),
            "timezone": self.timezone.text().strip() or "Europe/Istanbul",
            "default_period": self.period.currentData(),
            "internal_domains": domains,
            "status_mappings": mappings,
            "risk": risk,
            "retention_days": self.retention.value(),
            "export_dir": self.export_dir.text().strip(),
            "pdf_page": self.pdf_page.currentText(),
        })
        removed = self.ctx.service.apply_retention()
        self.ctx.data_changed.emit()
        extra = f" {removed} eski oturum silindi." if removed else ""
        self.ctx.success(f"Ayarlar kaydedildi.{extra}")

    def _pick_export(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Dışa aktarma klasörü", self.export_dir.text())
        if path:
            self.export_dir.setText(path)

    def _pick_db(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(self, "Veritabanı", str(default_database_path()), "SQLite (*.db)")
        if not path:
            return
        if not confirm(self, "Veritabanı konumu", "Uygulama seçilen dosyayı açacak. Kayıtlı ayarlar bu dosyadan okunur."):
            return
        from pathlib import Path
        self.ctx.db.reconnect(Path(path))
        self.ctx.settings._cache = None
        self.ctx.data_changed.emit()
        self.ctx.success("Veritabanı konumu güncellendi.")

    def _wipe(self) -> None:
        if not confirm(self, "Geçmiş veriyi sil", "Tüm içe aktarmalar ve iletiler silinecek."):
            return
        self.ctx.service.delete_all()
        self.ctx.data_changed.emit()
        self.ctx.success("Geçmiş veri silindi.")
