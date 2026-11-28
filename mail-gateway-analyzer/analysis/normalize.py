"""Delivery, risk, direction, and threat normalization for DDEI 5.1 MTA logs.

Policy action is authoritative when it conflicts with a stale SMTP status.
Quarantine, delete, reject, and block never collapse into a delivered state.
Empty fields stay unavailable; they are not coerced to zero or to "clean".
"""

from __future__ import annotations

from datetime import datetime

RISK_HIGH = "High"
RISK_MEDIUM = "Medium"
RISK_LOW = "Low"
RISK_NONE = "No Risk"
RISK_UNRATED = "Unrated"
RISK_UNAVAILABLE = "Unavailable"

KNOWN_RISKS = (RISK_HIGH, RISK_MEDIUM, RISK_LOW, RISK_NONE, RISK_UNRATED, RISK_UNAVAILABLE)
RANKED_RISKS = (RISK_HIGH, RISK_MEDIUM, RISK_LOW)

THREAT_MALWARE = "Malware"
THREAT_PHISHING = "Phishing"
THREAT_URL = "Suspicious URL"
THREAT_ATTACHMENT = "Malicious Attachment"
THREAT_SPAM = "Spam / Graymail"
THREAT_DLP = "DLP"
THREAT_CONTENT = "Content Violation"
THREAT_OTHER = "Other"

THREAT_BUCKETS = (
    THREAT_MALWARE,
    THREAT_PHISHING,
    THREAT_URL,
    THREAT_ATTACHMENT,
    THREAT_SPAM,
    THREAT_DLP,
    THREAT_CONTENT,
    THREAT_OTHER,
)

FINAL_DELIVERED = "delivered"
FINAL_STRIPPED = "stripped"
FINAL_QUARANTINED = "quarantined"
FINAL_DELETED = "deleted"
FINAL_BLOCKED = "blocked"
FINAL_REJECTED = "rejected"
FINAL_FAILED = "failed"
FINAL_PENDING = "pending"
FINAL_UNKNOWN = "unknown"

OUTCOME_LABELS = {
    "detected_delivered": "Tespit edildi ve iletildi",
    "detected_stripped": "Tespit edildi ve temizlendi",
    "detected_quarantined": "Tespit edildi ve karantinaya alındı",
    "detected_deleted": "Tespit edildi ve silindi",
    "blocked": "Engellendi",
    "rejected": "Reddedildi",
    "failed": "Teslim edilemedi",
    "pending": "Beklemede",
    "delivered": "İletildi",
    "unknown": "Teslimat durumu bilinmiyor",
}

FINAL_LABELS = {
    FINAL_DELIVERED: "İletildi",
    FINAL_STRIPPED: "Temizlenerek iletildi",
    FINAL_QUARANTINED: "Karantina",
    FINAL_DELETED: "Silindi",
    FINAL_BLOCKED: "Engellendi",
    FINAL_REJECTED: "Reddedildi",
    FINAL_FAILED: "Başarısız",
    FINAL_PENDING: "Beklemede",
    FINAL_UNKNOWN: "Bilinmiyor",
}


def _text(value) -> str:
    if value is None:
        return ""
    try:
        if value != value:  # NaN
            return ""
    except Exception:
        pass
    text = str(value).strip()
    if text.lower() in {"nan", "none", "null", "nat"}:
        return ""
    return text


def domain_of(address: str) -> str:
    text = _text(address).lower()
    if "@" not in text:
        return ""
    return text.rsplit("@", 1)[-1].strip().strip(">")


def normalize_risk(value) -> str:
    text = _text(value).lower()
    if not text:
        return RISK_UNAVAILABLE
    table = {
        "critical": RISK_HIGH,
        "high": RISK_HIGH,
        "yüksek": RISK_HIGH,
        "yuksek": RISK_HIGH,
        "3": RISK_HIGH,
        "medium": RISK_MEDIUM,
        "med": RISK_MEDIUM,
        "orta": RISK_MEDIUM,
        "2": RISK_MEDIUM,
        "low": RISK_LOW,
        "düşük": RISK_LOW,
        "dusuk": RISK_LOW,
        "1": RISK_LOW,
        "no risk": RISK_NONE,
        "norisk": RISK_NONE,
        "none": RISK_NONE,
        "clean": RISK_NONE,
        "normal": RISK_NONE,
        "0": RISK_NONE,
        "unrated": RISK_UNRATED,
        "not rated": RISK_UNRATED,
        "n/a": RISK_UNRATED,
        "na": RISK_UNRATED,
        "unavailable": RISK_UNAVAILABLE,
        "unknown": RISK_UNAVAILABLE,
        "-": RISK_UNAVAILABLE,
    }
    return table.get(text, RISK_UNRATED)


def normalize_threat_type(value) -> str | None:
    text = _text(value)
    if not text:
        return None
    lowered = text.lower()
    if "phish" in lowered or "oltal" in lowered:
        return THREAT_PHISHING
    if "url" in lowered or "link" in lowered:
        return THREAT_URL
    if "attach" in lowered or "ek dosya" in lowered:
        return THREAT_ATTACHMENT
    if any(token in lowered for token in ("malware", "virus", "trojan", "ransom", "worm", "spyware")):
        return THREAT_MALWARE
    if "gray" in lowered or "grey" in lowered or "spam" in lowered:
        return THREAT_SPAM
    if "dlp" in lowered or "data loss" in lowered:
        return THREAT_DLP
    if "content" in lowered or "içerik" in lowered or "icerik" in lowered:
        return THREAT_CONTENT
    if lowered in {"other", "diğer", "diger"}:
        return THREAT_OTHER
    return THREAT_OTHER


def normalize_direction(value, sender: str, recipient: str, internal_domains: list[str]) -> str:
    text = _text(value).lower()
    if text:
        if "inbound" in text or text in {"in", "incoming", "gelen"}:
            return "incoming"
        if "outbound" in text or text in {"out", "outgoing", "giden"}:
            return "outgoing"
        if "internal" in text or "iç" in text or text in {"int", "relay-internal"}:
            return "internal"
    internal = {item.lower() for item in internal_domains}
    sender_in = domain_of(sender) in internal if domain_of(sender) else False
    recipient_in = domain_of(recipient) in internal if domain_of(recipient) else False
    if internal:
        if sender_in and recipient_in:
            return "internal"
        if recipient_in and not sender_in:
            return "incoming"
        if sender_in and not recipient_in:
            return "outgoing"
    return "unknown"


def _contains(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def normalize_delivery(action, status, *, quarantined: bool = False) -> tuple[str, str]:
    """Return (final_status, confidence).

    Confidence is high when action and status agree, medium when only one
    source is present, and low when the result is inferred or missing.
    """
    action_text = _text(action).lower()
    status_text = _text(status).lower()
    both = bool(action_text and status_text)

    if quarantined or _contains(action_text, ("quarant",)) or _contains(status_text, ("quarant",)):
        return FINAL_QUARANTINED, "high" if quarantined or both else "medium"
    if _contains(action_text, ("delet", "remove")) or _contains(status_text, ("delet", "remove")):
        return FINAL_DELETED, "high" if both else "medium"
    if _contains(action_text, ("reject",)) or _contains(status_text, ("reject",)):
        return FINAL_REJECTED, "high" if both else "medium"
    if _contains(action_text, ("block", "deny", "denied")) or _contains(status_text, ("block", "deny", "denied")):
        return FINAL_BLOCKED, "high" if both else "medium"
    if _contains(action_text, ("strip", "sanit")) or _contains(status_text, ("strip", "sanit")):
        if _contains(status_text, ("fail", "bounce", "error", "undeliver")):
            return FINAL_FAILED, "medium"
        confidence = "high" if _contains(status_text, ("deliver", "success", "sent", "ok")) or not status_text else "medium"
        if status_text and not _contains(status_text, ("deliver", "success", "sent", "ok", "strip", "sanit")):
            confidence = "medium"
        return FINAL_STRIPPED, confidence
    if _contains(action_text, ("defer", "pending", "queue", "delay")) or _contains(
        status_text, ("defer", "pending", "queue", "delay")
    ):
        return FINAL_PENDING, "high" if both else "medium"
    if _contains(status_text, ("fail", "bounce", "undeliver", "error")) or _contains(action_text, ("fail", "bounce")):
        return FINAL_FAILED, "high" if both else "medium"

    delivered_actions = ("deliver", "pass", "accept", "allow", "tag", "release")
    delivered_status = ("deliver", "success", "sent", "ok", "relay")
    action_delivered = _contains(action_text, delivered_actions)
    status_delivered = _contains(status_text, delivered_status)
    if action_delivered and (status_delivered or not status_text):
        return FINAL_DELIVERED, "high" if status_delivered else "medium"
    if status_delivered and not action_text:
        return FINAL_DELIVERED, "medium"
    if not action_text and not status_text:
        return FINAL_UNKNOWN, "low"
    return FINAL_UNKNOWN, "low"


def is_security_relevant(risk: str, threat_type: str | None) -> bool:
    if risk in RANKED_RISKS:
        return True
    if risk == RISK_NONE:
        return False
    return bool(threat_type)


def outcome_class(final_status: str, risky: bool) -> str:
    if final_status == FINAL_DELIVERED and risky:
        return "detected_delivered"
    if final_status == FINAL_DELIVERED:
        return "delivered"
    if final_status == FINAL_STRIPPED:
        return "detected_stripped"
    if final_status == FINAL_QUARANTINED:
        return "detected_quarantined"
    if final_status == FINAL_DELETED:
        return "detected_deleted"
    if final_status in {FINAL_BLOCKED, FINAL_REJECTED, FINAL_FAILED, FINAL_PENDING, FINAL_UNKNOWN}:
        return final_status
    return FINAL_UNKNOWN


def parse_timestamp(value) -> str | None:
    text = _text(value)
    if not text:
        return None
    candidates = (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%d.%m.%Y %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y",
    )
    cleaned = text.replace("Z", "")
    if "." in cleaned and "T" not in cleaned[:11]:
        head = cleaned.split(".", 1)[0]
    else:
        head = cleaned.split(".")[0] if cleaned.count(".") == 1 and " " in cleaned else cleaned
    for fmt in candidates:
        try:
            return datetime.strptime(head[:19] if "H" in fmt else head[:10], fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    try:
        from datetime import datetime as dt

        parsed = dt.fromisoformat(text.replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def display_value(value) -> str:
    text = _text(value)
    return text if text else "Veri mevcut değil"
