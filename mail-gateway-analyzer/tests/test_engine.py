"""Normalization, correlation, scoring, and query tests. No fabricated UI numbers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from analysis.importer import persist_import, validate_and_build
from analysis.normalize import normalize_delivery, normalize_risk, normalize_threat_type
from analysis.risk import message_weight, score_from_weight, summarize_buckets
from analysis.service import AnalyticsService
from core.database import Database
from core.settings import DEFAULT_RISK, SettingsStore


class NormalizeTests(unittest.TestCase):
    def test_delivery_does_not_collapse_policy_actions(self) -> None:
        self.assertEqual(normalize_delivery("quarantine", "delivered")[0], "quarantined")
        self.assertEqual(normalize_delivery("delete", "delivered")[0], "deleted")
        self.assertEqual(normalize_delivery("reject", "")[0], "rejected")
        self.assertEqual(normalize_delivery("block", "")[0], "blocked")
        self.assertEqual(normalize_delivery("strip", "delivered")[0], "stripped")
        self.assertEqual(normalize_delivery("deliver", "success")[0], "delivered")
        self.assertEqual(normalize_delivery("", "")[0], "unknown")
        self.assertEqual(normalize_delivery("deliver", "")[1], "medium")

    def test_missing_risk_is_not_zero(self) -> None:
        self.assertEqual(normalize_risk(""), "Unavailable")
        self.assertEqual(normalize_risk(None), "Unavailable")
        self.assertEqual(normalize_risk("high"), "High")
        self.assertEqual(normalize_threat_type(""), None)
        self.assertEqual(normalize_threat_type("credential phishing"), "Phishing")

    def test_score_excludes_unavailable(self) -> None:
        settings = DEFAULT_RISK
        self.assertIsNone(message_weight("Unavailable", "delivered", "Phishing", settings))
        summary = summarize_buckets(
            [{"risk_level": "Unavailable", "final_status": "delivered", "threat_type": None, "count": 4}],
            settings,
        )
        self.assertIsNone(summary["score"])
        self.assertEqual(summary["category"], "Veri mevcut değil")
        clean = summarize_buckets(
            [{"risk_level": "No Risk", "final_status": "delivered", "threat_type": None, "count": 3}],
            settings,
        )
        self.assertEqual(clean["score"], 0)
        high = message_weight("High", "delivered", "Malware", settings)
        self.assertGreater(score_from_weight(high, settings), 0)


class ImportTests(unittest.TestCase):
    def test_correlation_and_queries(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tracking = root / "tracking.csv"
            detected = root / "detected.csv"
            tracking.write_text(
                "Message ID,Date/Time,Sender,Recipient,Subject,Direction,Source IP,Action,Latest Status\n"
                "<a@x>,2026-03-01 09:00:00,ext@evil.test,ada@corp.test,Invoice,incoming,203.0.113.10,deliver,delivered\n"
                "<b@x>,2026-03-01 10:00:00,ada@corp.test,bob@vendor.test,Reply,outgoing,198.51.100.8,strip,delivered\n"
                "<c@x>,2026-03-01 11:00:00,ext@evil.test,ada@corp.test,Payroll,incoming,203.0.113.10,quarantine,quarantined\n"
                "<d@x>,2026-03-02 08:00:00,ada@corp.test,zoe@corp.test,Hello,internal,198.51.100.8,deliver,delivered\n",
                encoding="utf-8",
            )
            detected.write_text(
                "Message ID,Recipient,Detection Time,Risk Level,Threat Type,Threat Name,Detection Engine,File SHA256,URL\n"
                "<a@x>,ada@corp.test,2026-03-01 09:00:02,High,Phishing,Phish.Invoice,URL Scanning,abc123,http://evil.test/a\n"
                "<b@x>,bob@vendor.test,2026-03-01 10:00:02,Medium,Malware,Trojan.Drop,ATSE,def456,\n"
                "<c@x>,ada@corp.test,2026-03-01 11:00:02,High,Malware,Worm.Mail,ATSE,fff,\n",
                encoding="utf-8",
            )
            built = validate_and_build(
                [
                    {"path": tracking, "dataset_type": "message_tracking", "mapping": None},
                    {"path": detected, "dataset_type": "detected_messages", "mapping": None},
                ],
                ["corp.test"],
            )
            self.assertEqual(built["valid"], 7)
            self.assertEqual(len(built["records"]), 4)
            by_id = {record["message_id"]: record for record in built["records"]}
            self.assertEqual(by_id["<a@x>"]["final_status"], "delivered")
            self.assertEqual(by_id["<a@x>"]["risk_level"], "High")
            self.assertEqual(by_id["<a@x>"]["is_risky_delivered"], 1)
            self.assertEqual(by_id["<b@x>"]["final_status"], "stripped")
            self.assertEqual(by_id["<b@x>"]["is_risky_delivered"], 0)
            self.assertEqual(by_id["<c@x>"]["final_status"], "quarantined")
            self.assertEqual(by_id["<d@x>"]["direction"], "internal")
            database = Database(root / "analyzer.db")
            result = persist_import(database, built, [tracking.name, detected.name], ["message_tracking", "detected_messages"])
            self.assertEqual(result["message"], "Analiz başarıyla tamamlandı")
            settings = SettingsStore(database)
            settings.set("internal_domains", ["corp.test"])
            service = AnalyticsService(database, settings)
            dash = service.dashboard()
            self.assertEqual(dash["counts"]["total"], 4)
            self.assertEqual(dash["risky_delivered"], 1)
            self.assertEqual(dash["counts"]["quarantined"], 1)
            self.assertEqual(dash["counts"]["stripped"], 1)
            users = {row["email"]: row for row in service.user_rows()}
            self.assertIn("ada@corp.test", users)
            self.assertGreater(users["ada@corp.test"]["exposure"]["score"], 0)
            self.assertEqual(users["ada@corp.test"]["risky_delivered"], 1)
            detail = service.message_detail(dash["recent"][0]["id"])
            self.assertGreaterEqual(len(detail["events"]), 1)
            self.assertTrue(detail["raw"])
            risky = service.message_page({"risky_delivered_only": True})
            self.assertEqual(risky["total"], 1)
            self.assertEqual(risky["rows"][0]["outcome_class"], "detected_delivered")


if __name__ == "__main__":
    unittest.main()
