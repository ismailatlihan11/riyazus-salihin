"""Offscreen interaction smoke test for every primary page."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from analysis.exporters import export_excel, export_pdf
from analysis.service import AnalyticsService
from core.database import Database
from core.settings import SettingsStore
from ui.context import AppContext
from ui.main_window import MainWindow


def _app():
    application = QApplication.instance()
    if application is None:
        application = QApplication([])
    return application


class UiSmokeTests(unittest.TestCase):
    def test_navigation_import_and_exports(self) -> None:
        _app()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            log = root / "mail.csv"
            log.write_text(
                "Message ID,Date/Time,Sender,Recipient,Subject,Direction,Action,Latest Status,Risk Level,Threat Type,Threat Name\n"
                "<m1>,2026-04-01 08:00:00,a@evil.test,user@corp.test,Pay,incoming,deliver,delivered,High,Phishing,Phish.A\n"
                "<m2>,2026-04-01 09:00:00,user@corp.test,b@vendor.test,Out,outgoing,block,blocked,Low,Spam,Gray.1\n",
                encoding="utf-8",
            )
            database = Database(root / "ui.db")
            settings = SettingsStore(database)
            settings.update({"export_dir": str(root), "internal_domains": ["corp.test"]})
            service = AnalyticsService(database, settings)
            ctx = AppContext(database, settings, service)
            window = MainWindow(ctx)
            window.show()
            for page_id in (
                "dashboard", "import", "traffic", "users", "domains", "security",
                "risky", "blocked", "threats", "history", "reports", "settings", "about",
            ):
                window.open_page(page_id)
                self.assertEqual(window.stack.currentWidget(), window.pages[page_id])
            wizard = window.pages["import"].wizard
            wizard._add_paths([log])
            self.assertEqual(len(wizard.files), 1)
            built_files = [{
                "path": item["path"],
                "dataset_type": item["dataset_type"],
                "mapping": item["mapping"],
            } for item in wizard.files]
            from analysis.importer import persist_import, validate_and_build
            built = validate_and_build(built_files, ["corp.test"])
            result = persist_import(database, built, [log.name], ["message_tracking"])
            self.assertEqual(result["imported"], 2)
            settings._cache = None
            ctx.data_changed.emit()
            window.open_page("dashboard")
            dash = window.pages["dashboard"]
            self.assertEqual(dash.cards["total"]._value.text(), "2")
            self.assertEqual(dash.cards["risky"]._value.text(), "1")
            window.open_page("traffic")
            self.assertEqual(window.pages["traffic"].table.model.rowCount(), 2)
            row = window.pages["traffic"].table.model.row(0)
            window.open_message(row["id"])
            self.assertTrue(window._dialogs)
            window.open_page("users")
            self.assertGreaterEqual(window.pages["users"].table.model.rowCount(), 1)
            email = window.pages["users"].table.model.row(0)["email"]
            window.pages["users"].open_user(email)
            self.assertEqual(window.pages["users"].stack.currentWidget(), window.pages["users"].detail)
            window.pages["users"].detail._back()
            self.assertEqual(window.pages["users"].stack.currentWidget(), window.pages["users"].list_page)
            for page_id in ("security", "risky", "blocked", "domains", "threats", "history"):
                window.open_page(page_id)
            excel = export_excel(service, "executive", {}, root)
            pdf = export_pdf(service, "executive", {}, root)
            self.assertTrue(excel.exists())
            self.assertTrue(pdf.exists())
            window.pages["settings"].refresh()
            window.pages["settings"].weights["High"].setText("22")
            window.pages["settings"]._save()
            self.assertEqual(settings.get("risk")["base"]["High"], 22.0)
            window.close()


if __name__ == "__main__":
    unittest.main()
