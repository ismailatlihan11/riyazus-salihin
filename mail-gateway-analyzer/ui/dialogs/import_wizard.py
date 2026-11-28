"""Five-step DDEI import wizard. Parsing runs off the UI thread."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analysis.importer import persist_import, validate_and_build
from analysis.mapping import DATASET_LABELS, auto_map, detect_dataset
from analysis.parser import ParseError, inspect_file
from ui.components.loading_state import LoadingState
from ui.context import AppContext

FILE_FILTER = "DDEI logs (*.csv *.xlsx *.xlsm *.json *.leef *.log *.txt)"


class _Worker(QThread):
    progress = Signal(str, int, int, str)
    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(self, ctx: AppContext, files: list[dict], commit: bool) -> None:
        super().__init__()
        self.ctx = ctx
        self.files = files
        self.commit = commit

    def run(self) -> None:
        try:
            built = validate_and_build(
                self.files,
                self.ctx.settings.internal_domains(),
                progress=lambda stage, current, total, message: self.progress.emit(stage, current, total, message),
                status_mappings=self.ctx.settings.get("status_mappings") or {},
            )
            if not self.commit:
                self.succeeded.emit({
                    "valid": built["valid"],
                    "invalid": len(built["invalid"]),
                    "duplicates": built["duplicates"],
                    "warnings": built["warnings"],
                    "invalid_samples": [
                        {"file": item["file"], "row": item["row"], "fields": item["fields"]}
                        for item in built["invalid"][:20]
                    ],
                    "read_rows": built["read_rows"],
                    "preview_only": True,
                })
                return
            result = persist_import(
                self.ctx.db,
                built,
                [str(item["path"]) for item in self.files],
                [item["dataset_type"] for item in self.files],
                progress=lambda stage, current, total, message: self.progress.emit(stage, current, total, message),
            )
            self.succeeded.emit(result)
        except ParseError as exc:
            name = exc.filename or "dosya"
            self.failed.emit(f"{name}: {exc}")
        except Exception as exc:
            self.failed.emit(str(exc))


class ImportWizard(QWidget):
    imported = Signal(dict)

    def __init__(self, ctx: AppContext, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.files: list[dict] = []
        self._worker: _Worker | None = None
        self._validation: dict | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.steps = QLabel("1  Dosya seçimi")
        self.steps.setObjectName("Secondary")
        self.stack = QStackedWidget()
        layout.addWidget(self.steps)
        layout.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_files())
        self.stack.addWidget(self._build_types())
        self.stack.addWidget(self._build_mapping())
        self.stack.addWidget(self._build_validation())
        self.stack.addWidget(self._build_progress())
        nav = QHBoxLayout()
        self.back = QPushButton("Geri")
        self.next = QPushButton("İleri")
        self.next.setObjectName("Primary")
        self.back.clicked.connect(self._back)
        self.next.clicked.connect(self._next)
        nav.addWidget(self.back)
        nav.addStretch(1)
        nav.addWidget(self.next)
        layout.addLayout(nav)
        self._sync_nav()

    def _build_files(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.drop = _DropFrame()
        self.drop.files_dropped.connect(self._add_paths)
        browse = QPushButton("Dosya seç")
        browse.clicked.connect(self._browse)
        self.file_label = QLabel("Henüz dosya seçilmedi.")
        self.file_label.setObjectName("Secondary")
        self.file_label.setWordWrap(True)
        layout.addWidget(self.drop)
        layout.addWidget(browse, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.file_label)
        layout.addStretch(1)
        return page

    def _build_types(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        note = QLabel("Her dosyanın veri kümesini doğrulayın. Otomatik tahmin değiştirilebilir.")
        note.setObjectName("Secondary")
        self.type_table = QTableWidget(0, 2)
        self.type_table.setHorizontalHeaderLabels(["Dosya", "Veri kümesi"])
        self.type_table.horizontalHeader().setStretchLastSection(True)
        self.type_table.verticalHeader().setDefaultSectionSize(42)
        layout.addWidget(note)
        layout.addWidget(self.type_table, 1)
        return page

    def _build_mapping(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        self.file_combo = QComboBox()
        self.file_combo.currentIndexChanged.connect(self._show_mapping)
        self.profile_combo = QComboBox()
        self.profile_name = QLineEdit()
        self.profile_name.setPlaceholderText("Profil adı")
        save = QPushButton("Profili kaydet")
        save.clicked.connect(self._save_profile)
        load = QPushButton("Profili uygula")
        load.clicked.connect(self._apply_profile)
        row.addWidget(QLabel("Dosya"))
        row.addWidget(self.file_combo, 1)
        row.addWidget(self.profile_combo)
        row.addWidget(self.profile_name)
        row.addWidget(save)
        row.addWidget(load)
        self.map_table = QTableWidget(0, 2)
        self.map_table.setHorizontalHeaderLabels(["Alan", "Kolon"])
        self.map_table.horizontalHeader().setStretchLastSection(True)
        self.preview = QTableWidget(0, 0)
        self.preview.setMaximumHeight(180)
        layout.addLayout(row)
        layout.addWidget(self.map_table, 1)
        layout.addWidget(QLabel("Önizleme"))
        layout.addWidget(self.preview)
        return page

    def _build_validation(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.validation_label = QLabel("Doğrulama henüz çalışmadı.")
        self.validation_label.setWordWrap(True)
        self.validation_label.setObjectName("Secondary")
        layout.addWidget(self.validation_label)
        layout.addStretch(1)
        return page

    def _build_progress(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.loading = LoadingState()
        self.result_label = QLabel("")
        self.result_label.setObjectName("SectionTitle")
        self.result_label.setWordWrap(True)
        self.goto_dashboard = QPushButton("Dashboard'a git")
        self.goto_dashboard.setObjectName("Primary")
        self.goto_dashboard.setVisible(False)
        self.goto_dashboard.clicked.connect(lambda: self.ctx.navigate.emit("dashboard"))
        layout.addWidget(self.loading)
        layout.addWidget(self.result_label)
        layout.addWidget(self.goto_dashboard, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        return page

    def _browse(self) -> None:
        paths, _selected = QFileDialog.getOpenFileNames(self, "DDEI logları", "", FILE_FILTER)
        self._add_paths([Path(path) for path in paths])

    def _add_paths(self, paths: list[Path]) -> None:
        for path in paths:
            if any(item["path"] == path for item in self.files):
                continue
            try:
                info = inspect_file(path)
            except ParseError as exc:
                self.ctx.error(f"{path.name}: {exc}")
                continue
            except Exception as exc:
                self.ctx.error(f"{path.name} okunamadı.")
                self.ctx.error(str(exc))
                continue
            self.files.append({
                "path": path,
                "filename": info["filename"],
                "headers": info["headers"],
                "dataset_type": info["dataset_type"],
                "mapping": info["mapping"],
                "preview": info["preview"],
                "rows": info["rows"],
            })
        names = ", ".join(item["filename"] for item in self.files) or "Henüz dosya seçilmedi."
        self.file_label.setText(names)
        self._fill_types()
        self._fill_mapping_files()

    def _fill_types(self) -> None:
        self.type_table.setRowCount(len(self.files))
        for row, item in enumerate(self.files):
            self.type_table.setItem(row, 0, QTableWidgetItem(f"{item['filename']} ({item['rows']} satır)"))
            combo = QComboBox()
            for key, label in DATASET_LABELS.items():
                combo.addItem(label, key)
            index = combo.findData(item["dataset_type"])
            combo.setCurrentIndex(max(index, 0))
            combo.currentIndexChanged.connect(lambda _index, target=item, box=combo: target.__setitem__("dataset_type", box.currentData()))
            self.type_table.setCellWidget(row, 1, combo)

    def _fill_mapping_files(self) -> None:
        self.file_combo.blockSignals(True)
        self.file_combo.clear()
        for item in self.files:
            self.file_combo.addItem(item["filename"])
        self.file_combo.blockSignals(False)
        self.profile_combo.clear()
        for profile in self.ctx.service.profiles():
            self.profile_combo.addItem(profile["name"], profile)
        self._show_mapping()

    def _show_mapping(self) -> None:
        index = self.file_combo.currentIndex()
        self.map_table.setRowCount(0)
        self.preview.clear()
        if index < 0 or index >= len(self.files):
            return
        item = self.files[index]
        fields = list(item["mapping"].keys())
        known = [
            "message_id", "internal_id", "timestamp", "sender", "recipient", "subject",
            "direction", "source_ip", "size", "action", "status", "policy", "rule_name",
            "risk_level", "threat_type", "threat_name", "engine", "attachment", "file_hash",
            "urls", "event_name", "description",
        ]
        for field in known:
            if field not in fields:
                fields.append(field)
        self.map_table.setRowCount(len(fields))
        headers = [""] + item["headers"]
        for row, field in enumerate(fields):
            self.map_table.setItem(row, 0, QTableWidgetItem(field))
            combo = QComboBox()
            combo.addItems(headers)
            current = item["mapping"].get(field, "")
            combo.setCurrentText(current if current in headers else "")
            combo.currentTextChanged.connect(lambda text, target=item, name=field: self._set_map(target, name, text))
            self.map_table.setCellWidget(row, 1, combo)
        preview_rows = item["preview"][:8]
        columns = item["headers"]
        self.preview.setColumnCount(len(columns))
        self.preview.setHorizontalHeaderLabels(columns)
        self.preview.setRowCount(len(preview_rows))
        for r, record in enumerate(preview_rows):
            for c, column in enumerate(columns):
                self.preview.setItem(r, c, QTableWidgetItem(str(record.get(column, ""))))

    def _set_map(self, item: dict, field: str, column: str) -> None:
        if column:
            item["mapping"][field] = column
        else:
            item["mapping"].pop(field, None)

    def _save_profile(self) -> None:
        index = self.file_combo.currentIndex()
        name = self.profile_name.text().strip()
        if index < 0 or not name:
            self.ctx.warning("Profil için bir ad ve seçili dosya gerekir.")
            return
        item = self.files[index]
        self.ctx.service.save_profile(name, item["dataset_type"], item["mapping"])
        self.ctx.success("Eşleme profili kaydedildi.")
        self._fill_mapping_files()

    def _apply_profile(self) -> None:
        profile = self.profile_combo.currentData()
        index = self.file_combo.currentIndex()
        if not profile or index < 0:
            return
        item = self.files[index]
        item["dataset_type"] = profile["dataset_type"]
        item["mapping"] = {key: value for key, value in profile["mapping"].items() if value in item["headers"]}
        self._show_mapping()
        self._fill_types()

    def _sync_nav(self) -> None:
        index = self.stack.currentIndex()
        titles = ["1  Dosya seçimi", "2  Veri kümesi", "3  Kolon eşleme", "4  Doğrulama", "5  İçe aktarma"]
        self.steps.setText(titles[index])
        self.back.setEnabled(index > 0 and not self._busy())
        self.next.setEnabled(not self._busy())
        self.next.setText("İçe aktar" if index == 4 else "Dashboard" if index == 4 and self.goto_dashboard.isVisible() else "İleri")
        if index == 4 and self.goto_dashboard.isVisible():
            self.next.setText("Bitti")

    def _busy(self) -> bool:
        return bool(self._worker and self._worker.isRunning())

    def _back(self) -> None:
        if self._busy():
            return
        self.stack.setCurrentIndex(max(0, self.stack.currentIndex() - 1))
        self._sync_nav()

    def _next(self) -> None:
        index = self.stack.currentIndex()
        if index == 0:
            if not self.files:
                self.ctx.warning("En az bir log dosyası seçin.")
                return
            self.stack.setCurrentIndex(1)
        elif index == 1:
            self.stack.setCurrentIndex(2)
        elif index == 2:
            self.stack.setCurrentIndex(3)
            self._start(commit=False)
        elif index == 3:
            if not self._validation:
                self.ctx.warning("Doğrulama tamamlanmadan içe aktarma başlamaz.")
                return
            if self._validation.get("valid", 0) == 0:
                self.ctx.error("İçe aktarılacak geçerli kayıt yok.")
                return
            self.stack.setCurrentIndex(4)
            self.goto_dashboard.setVisible(False)
            self.result_label.setText("")
            self._start(commit=True)
        elif index == 4 and self.goto_dashboard.isVisible():
            self.ctx.navigate.emit("dashboard")
        self._sync_nav()

    def _start(self, commit: bool) -> None:
        if self._busy():
            return
        payload = [
            {"path": item["path"], "dataset_type": item["dataset_type"], "mapping": dict(item["mapping"])}
            for item in self.files
        ]
        self._worker = _Worker(self.ctx, payload, commit)
        self._worker.progress.connect(self.loading.set_progress)
        self._worker.failed.connect(self._fail)
        self._worker.succeeded.connect(self._success if commit else self._validated)
        self.loading.set_progress("Hazırlanıyor", 0, 0, "Arka planda işleniyor")
        self._worker.start()
        self._sync_nav()

    def _validated(self, result: dict) -> None:
        self._validation = result
        lines = [
            f"Okunan satır: {result['read_rows']}",
            f"Geçerli kayıt: {result['valid']}",
            f"Geçersiz kayıt: {result['invalid']}",
            f"Yinelenen kayıt: {result['duplicates']}",
        ]
        if result["warnings"]:
            lines.append("Uyarılar: " + " | ".join(result["warnings"]))
        if result["invalid_samples"]:
            lines.append("Geçersiz satır örnekleri (e-posta adresi gösterilmez):")
            for sample in result["invalid_samples"]:
                lines.append(f"- {sample['file']} satır {sample['row']}: eksik {', '.join(sample['fields'])}")
        self.validation_label.setText("\n".join(lines))
        self._sync_nav()

    def _success(self, result: dict) -> None:
        if result.get("imported", 0) <= 0 and result.get("preview_only"):
            return
        self.ctx.settings._cache = None
        self.result_label.setText("Analiz başarıyla tamamlandı")
        self.loading.set_progress("Tamamlandı", 1, 1, f"{result.get('imported', 0)} kayıt içe aktarıldı")
        self.goto_dashboard.setVisible(True)
        self.ctx.data_changed.emit()
        self.ctx.success("Analiz başarıyla tamamlandı")
        self.imported.emit(result)
        self._sync_nav()

    def _fail(self, message: str) -> None:
        self.ctx.error(message)
        self.result_label.setText("")
        self.validation_label.setText(f"İçe aktarma başarısız.\n{message}\nDosyayı düzeltip yeniden deneyebilirsiniz.")
        if self.stack.currentIndex() == 4:
            self.stack.setCurrentIndex(3)
        self._sync_nav()


class _DropFrame(QFrame):
    files_dropped = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Panel")
        self.setAcceptDrops(True)
        self.setMinimumHeight(160)
        layout = QVBoxLayout(self)
        label = QLabel("CSV, XLSX, JSON veya LEEF dosyalarını buraya bırakın")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setObjectName("Secondary")
        layout.addWidget(label)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        self.files_dropped.emit(paths)
