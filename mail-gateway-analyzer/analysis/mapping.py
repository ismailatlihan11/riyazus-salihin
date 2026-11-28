"""Column alias detection and dataset identification for DDEI exports."""

from __future__ import annotations

import re

DATASET_TRACKING = "message_tracking"
DATASET_DETECTED = "detected_messages"
DATASET_QUARANTINE = "quarantine"
DATASET_OTHER = "other"

DATASET_LABELS = {
    DATASET_TRACKING: "Message Tracking",
    DATASET_DETECTED: "Detected Messages",
    DATASET_QUARANTINE: "Quarantine",
    DATASET_OTHER: "Other Logs",
}

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "message_id": (
        "message id", "message-id", "msgid", "msg id", "message_id",
        "smtp message id", "internet message id", "mail id",
    ),
    "internal_id": (
        "internal id", "ddei internal id", "ddei id", "internal_id",
        "appliance message id", "uuid", "mail uuid",
    ),
    "timestamp": (
        "timestamp", "date/time", "date time", "datetime", "log time",
        "log generation time", "detection time", "received time", "gen time",
        "devtime", "event time", "quarantine time", "time", "date",
    ),
    "sender": ("sender", "mail sender", "envelope sender", "sender address", "from"),
    "recipient": ("recipient", "recipients", "mail recipient", "recipient address", "to"),
    "subject": ("subject", "mail subject"),
    "direction": ("direction", "mail direction", "traffic direction"),
    "source_ip": ("source ip", "sender ip", "src ip", "srcip", "source_ip", "client ip", "src"),
    "size": ("message size", "mail size", "size"),
    "action": ("policy action", "action taken", "action", "act"),
    "status": ("latest status", "delivery status", "smtp status", "final status", "status"),
    "policy": ("policy name", "policy"),
    "rule_name": ("rule name", "triggered rule", "rule"),
    "risk_level": ("ddei risk level", "risk level", "risk_level", "severity", "risk"),
    "threat_type": ("threat type", "detection type", "threat_type", "category"),
    "threat_name": ("threat name", "detection name", "virus name", "threat_name", "threat"),
    "engine": ("detection engine", "detected by", "scanner", "engine"),
    "attachment": ("attachment name", "file name", "filename", "attachment"),
    "file_hash": ("file sha256", "sha256", "file hash", "sha1", "hash"),
    "urls": ("suspicious url", "embedded url", "urls", "url"),
    "event_name": ("event name", "log type", "event"),
    "description": ("description", "details", "detail", "reason"),
}


def _norm_header(value: str) -> str:
    text = value.replace("\ufeff", "").strip().lower()
    text = text.replace("_", " ").replace("-", " ")
    text = re.sub(r"\s+", " ", text)
    return text


def auto_map(headers: list[str]) -> dict[str, str]:
    normalized = {_norm_header(header): header for header in headers if str(header).strip()}
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias in normalized and normalized[alias] not in used:
                mapping[field] = normalized[alias]
                used.add(normalized[alias])
                break
    return mapping


def detect_dataset(headers: list[str], filename: str = "") -> str:
    blob = " ".join([filename, *headers]).lower()
    if "quarant" in blob:
        return DATASET_QUARANTINE
    threat_hits = sum(token in blob for token in ("threat", "risk", "virus", "phish", "detection"))
    tracking_hits = sum(token in blob for token in ("delivery", "status", "direction", "tracking", "recipient"))
    if threat_hits >= 2 and threat_hits >= tracking_hits:
        return DATASET_DETECTED
    if tracking_hits >= 2:
        return DATASET_TRACKING
    if "detect" in blob:
        return DATASET_DETECTED
    return DATASET_OTHER
