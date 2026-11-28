"""Mail Gateway Analyzer entry point."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from analysis.service import AnalyticsService
from core.database import Database
from core.paths import default_log_path
from core.settings import SettingsStore
from ui.context import AppContext
from ui.main_window import MainWindow
from ui.styles import font_family, stylesheet


def main() -> int:
    logging.basicConfig(
        filename=default_log_path(),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont(font_family(), 10))
    app.setStyleSheet(stylesheet())
    database = Database()
    settings = SettingsStore(database)
    service = AnalyticsService(database, settings)
    service.apply_retention()
    context = AppContext(database, settings, service)
    window = MainWindow(context)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
