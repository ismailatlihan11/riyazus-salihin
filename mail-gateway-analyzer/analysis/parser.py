"""Readers for CSV, XLSX, JSON, and LEEF exports. No network access."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from analysis.mapping import auto_map, detect_dataset


class ParseError(Exception):
    def __init__(self, message: str, filename: str = "") -> None:
        super().__init__(message)
        self.filename = filename


def _read_csv(path: Path) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1254", "latin-1"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=encoding, dtype=str, keep_default_na=False)
        except Exception as exc:  # pragma: no cover - fallback loop
            last_error = exc
    raise ParseError(f"CSV okunamadı: {last_error}", path.name)


def _read_xlsx(path: Path) -> pd.DataFrame:
    try:
        return pd.read_excel(path, dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ParseError(f"Excel okunamadı: {exc}", path.name) from exc


def _read_json(path: Path) -> pd.DataFrame:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise ParseError(f"JSON okunamadı: {exc}", path.name) from exc
    if isinstance(payload, dict):
        for key in ("logs", "records", "messages", "data", "events"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            payload = [payload]
    if not isinstance(payload, list):
        raise ParseError("JSON bir kayıt listesi içermiyor.", path.name)
    if not payload:
        return pd.DataFrame()
    return pd.DataFrame(payload).fillna("").astype(str)


def _parse_leef_line(line: str) -> dict[str, str] | None:
    marker = line.find("LEEF:")
    if marker < 0:
        return None
    body = line[marker:]
    try:
        header, attributes = body.split("|", 5)[5], None
    except Exception:
        parts = body.split("|", 5)
        if len(parts) < 6:
            return None
        attributes = parts[5]
    else:
        attributes = body.split("|", 5)[5]
    record: dict[str, str] = {}
    header_bits = body.split("|")
    if len(header_bits) >= 5:
        record["product"] = header_bits[2]
        record["product_version"] = header_bits[3]
        record["event"] = header_bits[4]
    for piece in attributes.replace("\t", "|").split("|"):
        if "=" not in piece:
            continue
        key, value = piece.split("=", 1)
        record[key.strip()] = value.strip()
    aliases = {
        "devTime": "timestamp",
        "msgId": "message_id",
        "messageId": "message_id",
        "src": "source_ip",
        "act": "action",
        "sev": "risk_level",
        "cat": "threat_type",
        "threatType": "threat_type",
        "threatName": "threat_name",
        "duser": "recipient",
        "dst": "recipient",
        "usrName": "sender",
        "subject": "subject",
        "status": "status",
        "policy": "policy",
        "rule": "rule_name",
        "direction": "direction",
        "fileHash": "file_hash",
        "url": "urls",
        "cs1": "internal_id",
    }
    normalized = {}
    for key, value in record.items():
        normalized[aliases.get(key, key)] = value
    return normalized


def _read_leef(path: Path) -> pd.DataFrame:
    rows = []
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception as exc:
        raise ParseError(f"LEEF okunamadı: {exc}", path.name) from exc
    for line in text.splitlines():
        if "LEEF:" not in line:
            continue
        parsed = _parse_leef_line(line)
        if parsed:
            rows.append(parsed)
    if not rows:
        raise ParseError("Dosyada LEEF kaydı bulunamadı.", path.name)
    return pd.DataFrame(rows).fillna("").astype(str)


def read_table(path: Path) -> tuple[pd.DataFrame, str]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        frame = _read_csv(path)
        kind = "csv"
    elif suffix in {".xlsx", ".xlsm"}:
        frame = _read_xlsx(path)
        kind = "xlsx"
    elif suffix == ".json":
        frame = _read_json(path)
        kind = "json"
    elif suffix in {".leef", ".log", ".txt"}:
        frame = _read_leef(path)
        kind = "leef"
    else:
        sample = path.read_text(encoding="utf-8", errors="replace")[:400]
        if "LEEF:" in sample:
            frame = _read_leef(path)
            kind = "leef"
        else:
            raise ParseError("Desteklenmeyen dosya türü. CSV, XLSX, JSON veya LEEF kullanın.", path.name)
    frame.columns = [str(column).strip() for column in frame.columns]
    return frame, kind


def inspect_file(path: Path) -> dict:
    frame, kind = read_table(path)
    headers = [str(column) for column in frame.columns]
    preview = frame.head(8).to_dict(orient="records")
    return {
        "path": str(path),
        "filename": path.name,
        "kind": kind,
        "rows": int(len(frame)),
        "headers": headers,
        "dataset_type": detect_dataset(headers, path.name),
        "mapping": auto_map(headers),
        "preview": preview,
    }
