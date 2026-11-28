"""Background-safe import, validation, and cross-log correlation."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from typing import Callable

import pandas as pd

from analysis.mapping import DATASET_QUARANTINE, auto_map
from analysis.normalize import (
    domain_of,
    is_security_relevant,
    normalize_delivery,
    normalize_direction,
    normalize_risk,
    normalize_threat_type,
    outcome_class,
    parse_timestamp,
)
from analysis.parser import read_table
from core.database import Database

ProgressFn = Callable[[str, int, int, str], None]


def _cell(row: dict, mapping: dict[str, str], field: str):
    column = mapping.get(field)
    if not column:
        return ""
    value = row.get(column, "")
    if value is None:
        return ""
    return value


def _record_from_row(
    row: dict,
    mapping: dict[str, str],
    dataset_type: str,
    internal_domains: list[str],
    source: str,
    status_mappings: dict | None = None,
) -> dict:
    sender = str(_cell(row, mapping, "sender")).strip()
    recipient = str(_cell(row, mapping, "recipient")).strip()
    risk = normalize_risk(_cell(row, mapping, "risk_level"))
    threat_raw = str(_cell(row, mapping, "threat_type")).strip()
    threat = normalize_threat_type(threat_raw)
    action = str(_cell(row, mapping, "action")).strip()
    status = str(_cell(row, mapping, "status")).strip()
    quarantined = dataset_type == DATASET_QUARANTINE
    final_status, confidence = normalize_delivery(action, status, quarantined=quarantined)
    overridden = _mapped_status(action, status, status_mappings or {})
    if overridden:
        final_status, confidence = overridden, "medium"
    risky = is_security_relevant(risk, threat)
    timestamp = parse_timestamp(_cell(row, mapping, "timestamp"))
    size_text = str(_cell(row, mapping, "size")).strip()
    try:
        size_bytes = int(float(size_text)) if size_text else None
    except ValueError:
        size_bytes = None
    message_id = str(_cell(row, mapping, "message_id")).strip()
    return {
        "message_id": message_id,
        "internal_id": str(_cell(row, mapping, "internal_id")).strip(),
        "timestamp": timestamp,
        "sender": sender,
        "sender_domain": domain_of(sender),
        "recipient": recipient,
        "recipient_domain": domain_of(recipient),
        "subject": str(_cell(row, mapping, "subject")).strip(),
        "direction": normalize_direction(_cell(row, mapping, "direction"), sender, recipient, internal_domains),
        "source_ip": str(_cell(row, mapping, "source_ip")).strip(),
        "size_bytes": size_bytes,
        "action_raw": action,
        "status_raw": status,
        "policy": str(_cell(row, mapping, "policy")).strip(),
        "rule_name": str(_cell(row, mapping, "rule_name")).strip(),
        "risk_level": risk,
        "threat_type": threat,
        "threat_type_raw": threat_raw,
        "threat_name": str(_cell(row, mapping, "threat_name")).strip(),
        "engine": str(_cell(row, mapping, "engine")).strip(),
        "attachment": str(_cell(row, mapping, "attachment")).strip(),
        "file_hash": str(_cell(row, mapping, "file_hash")).strip(),
        "urls": str(_cell(row, mapping, "urls")).strip(),
        "final_status": final_status,
        "delivery_confidence": confidence,
        "outcome_class": outcome_class(final_status, risky),
        "is_risky": int(risky),
        "is_risky_delivered": int(risky and final_status == "delivered"),
        "description": str(_cell(row, mapping, "description")).strip(),
        "event_name": str(_cell(row, mapping, "event_name")).strip() or dataset_type,
        "dataset_type": dataset_type,
        "source": source,
        "raw": {str(key): "" if value is None else str(value) for key, value in row.items()},
    }


def _missing_fields(record: dict) -> list[str]:
    missing = []
    if not record["timestamp"]:
        missing.append("timestamp")
    if not record["sender"] and not record["recipient"]:
        missing.append("sender/recipient")
    if not record["message_id"] and not record["internal_id"] and (not record["sender"] or not record["recipient"]):
        missing.append("message_id")
    return missing


def _prefer(current: str, new: str) -> str:
    if not current:
        return new or ""
    if not new:
        return current
    return new if len(new) > len(current) else current


def _merge(base: dict, incoming: dict) -> dict:
    """Overlay a correlated log onto a tracking row without dropping raw events."""
    for field in (
        "internal_id", "subject", "source_ip", "policy", "rule_name", "threat_name",
        "engine", "attachment", "file_hash", "urls", "description", "threat_type_raw",
    ):
        base[field] = _prefer(base.get(field, ""), incoming.get(field, ""))
    if incoming.get("threat_type"):
        base["threat_type"] = incoming["threat_type"]
    rank = {"Unavailable": 0, "Unrated": 1, "No Risk": 2, "Low": 3, "Medium": 4, "High": 5}
    if rank.get(incoming.get("risk_level"), 0) > rank.get(base.get("risk_level"), 0):
        base["risk_level"] = incoming["risk_level"]
    if incoming["dataset_type"] == DATASET_QUARANTINE or incoming["final_status"] in {
        "quarantined", "deleted", "blocked", "rejected",
    }:
        if incoming["final_status"] != "unknown":
            base["action_raw"] = _prefer(base.get("action_raw", ""), incoming.get("action_raw", ""))
            base["status_raw"] = _prefer(base.get("status_raw", ""), incoming.get("status_raw", ""))
            base["final_status"] = incoming["final_status"]
            base["delivery_confidence"] = incoming["delivery_confidence"]
    elif base["final_status"] == "unknown" and incoming["final_status"] != "unknown":
        base["final_status"] = incoming["final_status"]
        base["delivery_confidence"] = incoming["delivery_confidence"]
        base["action_raw"] = _prefer(base.get("action_raw", ""), incoming.get("action_raw", ""))
        base["status_raw"] = _prefer(base.get("status_raw", ""), incoming.get("status_raw", ""))
    if not base.get("timestamp") and incoming.get("timestamp"):
        base["timestamp"] = incoming["timestamp"]
    if base.get("direction") == "unknown" and incoming.get("direction") != "unknown":
        base["direction"] = incoming["direction"]
    risky = is_security_relevant(base["risk_level"], base.get("threat_type"))
    base["is_risky"] = int(risky)
    base["is_risky_delivered"] = int(risky and base["final_status"] == "delivered")
    base["outcome_class"] = outcome_class(base["final_status"], risky)
    base.setdefault("events", [])
    base["events"].append(incoming)
    return base


def _identity(record: dict) -> tuple[str, str]:
    message_id = record.get("message_id") or record.get("internal_id") or ""
    recipient = (record.get("recipient") or "").lower()
    return message_id.lower(), recipient


def correlate(records: list[dict]) -> tuple[list[dict], int]:
    grouped: dict[tuple[str, str], dict] = {}
    order: list[tuple[str, str]] = []
    duplicates = 0
    loose: dict[str, tuple[str, str]] = {}
    for record in records:
        message_id, recipient = _identity(record)
        if not message_id:
            key = ("", f"anon-{len(order)}-{recipient}-{record.get('timestamp')}")
            record["events"] = [record.copy()]
            grouped[key] = record
            order.append(key)
            continue
        key = (message_id, recipient)
        if key in grouped:
            if record["dataset_type"] == grouped[key]["dataset_type"] and record.get("timestamp") == grouped[key].get("timestamp") and record.get("threat_name") == grouped[key].get("threat_name"):
                duplicates += 1
                grouped[key].setdefault("events", []).append(record)
                continue
            _merge(grouped[key], record)
            continue
        if not recipient and message_id in loose:
            _merge(grouped[loose[message_id]], record)
            continue
        record["events"] = [record.copy()]
        grouped[key] = record
        order.append(key)
        if recipient and message_id not in loose:
            loose[message_id] = key
    return [grouped[key] for key in order], duplicates


def _mapped_status(action: str, status: str, mappings: dict) -> str | None:
    blob = f"{action} {status}".lower()
    for phrase, target in mappings.items():
        if phrase and str(phrase).lower() in blob and target:
            return str(target)
    return None


def validate_and_build(
    files: list[dict],
    internal_domains: list[str],
    progress: ProgressFn | None = None,
    status_mappings: dict | None = None,
) -> dict:
    """files: [{path, dataset_type, mapping}]"""
    all_records: list[dict] = []
    invalid: list[dict] = []
    warnings: list[str] = []
    total_rows = 0
    for index, item in enumerate(files, start=1):
        path = item["path"]
        if progress:
            progress("Okuma", index, len(files), path.name if hasattr(path, "name") else str(path))
        frame, _kind = read_table(path if hasattr(path, "suffix") else __import__("pathlib").Path(path))
        mapping = item.get("mapping") or auto_map(list(frame.columns))
        dataset_type = item.get("dataset_type") or "other"
        if "timestamp" not in mapping and "message_id" not in mapping:
            warnings.append(f"{getattr(path, 'name', path)}: zaman veya ileti kimliği eşlenmedi.")
        rows = frame.to_dict(orient="records")
        total_rows += len(rows)
        for row_number, row in enumerate(rows, start=2):
            record = _record_from_row(
                row, mapping, dataset_type, internal_domains, getattr(path, "name", str(path)), status_mappings
            )
            missing = _missing_fields(record)
            if missing:
                invalid.append({"file": record["source"], "row": row_number, "fields": missing})
                continue
            all_records.append(record)
    if progress:
        progress("Korelasyon", 1, 1, "İleti kayıtları birleştiriliyor")
    merged, duplicates = correlate(all_records)
    return {
        "records": merged,
        "invalid": invalid,
        "duplicates": duplicates,
        "warnings": warnings,
        "read_rows": total_rows,
        "valid": len(all_records),
    }


INSERT_SQL = """
INSERT INTO messages (
    session_id, message_id, internal_id, timestamp, sender, sender_domain,
    recipient, recipient_domain, subject, direction, source_ip, size_bytes,
    action_raw, status_raw, policy, rule_name, risk_level, threat_type,
    threat_type_raw, threat_name, engine, attachment, file_hash, urls,
    final_status, delivery_confidence, outcome_class, is_risky, is_risky_delivered,
    description, raw_json
) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
"""


def persist_import(db: Database, built: dict, source_files: list[str], dataset_types: list[str], progress: ProgressFn | None = None) -> dict:
    records = built["records"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    timestamps = sorted(record["timestamp"] for record in records if record.get("timestamp"))
    risky = sum(1 for record in records if record["is_risky"])
    risky_delivered = sum(1 for record in records if record["is_risky_delivered"])
    distinct = len({record["message_id"] for record in records if record.get("message_id")})
    cursor = db.execute(
        """
        INSERT INTO sessions (
            imported_at, period_start, period_end, source_files, dataset_types,
            total_messages, distinct_messages, risky_messages, risky_delivered,
            invalid_records, duplicate_records, status, notes
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            now,
            timestamps[0] if timestamps else None,
            timestamps[-1] if timestamps else None,
            json.dumps(source_files),
            json.dumps(dataset_types),
            len(records),
            distinct,
            risky,
            risky_delivered,
            len(built["invalid"]),
            built["duplicates"],
            "completed",
            "; ".join(built["warnings"]),
        ),
    )
    session_id = int(cursor.lastrowid)
    total = max(len(records), 1)
    for index, record in enumerate(records, start=1):
        message_cursor = db.execute(
            INSERT_SQL,
            (
                session_id,
                record.get("message_id") or None,
                record.get("internal_id") or None,
                record.get("timestamp"),
                record.get("sender") or None,
                record.get("sender_domain") or None,
                record.get("recipient") or None,
                record.get("recipient_domain") or None,
                record.get("subject") or None,
                record.get("direction"),
                record.get("source_ip") or None,
                record.get("size_bytes"),
                record.get("action_raw") or None,
                record.get("status_raw") or None,
                record.get("policy") or None,
                record.get("rule_name") or None,
                record.get("risk_level"),
                record.get("threat_type"),
                record.get("threat_type_raw") or None,
                record.get("threat_name") or None,
                record.get("engine") or None,
                record.get("attachment") or None,
                record.get("file_hash") or None,
                record.get("urls") or None,
                record.get("final_status"),
                record.get("delivery_confidence"),
                record.get("outcome_class"),
                record.get("is_risky") or 0,
                record.get("is_risky_delivered") or 0,
                record.get("description") or None,
                json.dumps(record.get("raw") or {}, ensure_ascii=False),
            ),
        )
        message_row_id = int(message_cursor.lastrowid)
        for event in record.get("events") or [record]:
            db.execute(
                """
                INSERT INTO events (message_row_id, timestamp, event_name, action, status, description, source, raw_json)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    message_row_id,
                    event.get("timestamp"),
                    event.get("event_name") or event.get("dataset_type"),
                    event.get("action_raw"),
                    event.get("status_raw"),
                    event.get("description"),
                    event.get("source"),
                    json.dumps(event.get("raw") or {}, ensure_ascii=False),
                ),
            )
        if index % 400 == 0:
            db.commit()
            if progress:
                progress("Yazma", index, total, f"{index} kayıt yazıldı")
    db.execute(
        "INSERT INTO settings(key, value) VALUES('active_session_id', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (json.dumps(session_id),),
    )
    db.commit()
    if progress:
        progress("Tamamlandı", total, total, "Analiz başarıyla tamamlandı")
    return {
        "session_id": session_id,
        "imported": len(records),
        "invalid": len(built["invalid"]),
        "duplicates": built["duplicates"],
        "warnings": built["warnings"],
        "invalid_samples": [
            {"file": item["file"], "row": item["row"], "fields": item["fields"]}
            for item in built["invalid"][:20]
        ],
        "message": "Analiz başarıyla tamamlandı",
    }
