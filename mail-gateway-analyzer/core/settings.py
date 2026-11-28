"""Persistent application settings stored in SQLite."""

from __future__ import annotations

import json
from typing import Any

from core.database import Database
from core.paths import default_export_dir

DEFAULT_RISK = {
    "base": {"High": 20.0, "Medium": 8.0, "Low": 3.0, "Unrated": 1.0},
    "action": {
        "delivered": 1.0,
        "stripped": 0.35,
        "unknown": 0.5,
        "pending": 0.15,
        "failed": 0.1,
        "quarantined": 0.05,
        "deleted": 0.0,
        "blocked": 0.0,
        "rejected": 0.0,
    },
    "threat": {
        "Malware": 1.5,
        "Phishing": 1.35,
        "Suspicious URL": 1.2,
        "Malicious Attachment": 1.45,
        "DLP": 1.1,
        "Content Violation": 1.05,
        "Spam / Graymail": 0.6,
        "Other": 1.0,
    },
    "scale": 40.0,
    "thresholds": {"medium": 25.0, "high": 50.0, "critical": 75.0},
}

DEFAULTS: dict[str, Any] = {
    "language": "tr",
    "timezone": "Europe/Istanbul",
    "default_period": "all",
    "internal_domains": [],
    "risk": DEFAULT_RISK,
    "retention_days": 0,
    "export_dir": "",
    "pdf_page": "A4",
    "excel_include_raw": False,
    "active_session_id": None,
    "dde_version": "5.1",
    "deployment_mode": "MTA",
    "action_mappings": {},
    "status_mappings": {},
}


class SettingsStore:
    def __init__(self, db: Database) -> None:
        self.db = db
        self._cache: dict[str, Any] | None = None

    def all(self) -> dict[str, Any]:
        if self._cache is None:
            stored = {
                row["key"]: json.loads(row["value"])
                for row in self.db.query("SELECT key, value FROM settings")
            }
            merged = json.loads(json.dumps(DEFAULTS))
            merged.update(stored)
            if not merged.get("export_dir"):
                merged["export_dir"] = str(default_export_dir())
            risk = json.loads(json.dumps(DEFAULT_RISK))
            if isinstance(merged.get("risk"), dict):
                for key, value in merged["risk"].items():
                    if isinstance(value, dict) and isinstance(risk.get(key), dict):
                        risk[key].update(value)
                    else:
                        risk[key] = value
            merged["risk"] = risk
            self._cache = merged
        return self._cache

    def get(self, key: str, default: Any = None) -> Any:
        data = self.all()
        if key in data:
            return data[key]
        return DEFAULTS.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.db.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )
        self.db.commit()
        self._cache = None

    def update(self, values: dict[str, Any]) -> None:
        for key, value in values.items():
            self.db.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )
        self.db.commit()
        self._cache = None

    def internal_domains(self) -> list[str]:
        raw = self.get("internal_domains") or []
        return [str(item).strip().lower() for item in raw if str(item).strip()]
