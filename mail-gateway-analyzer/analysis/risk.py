"""Recipient exposure and outbound risk scores.

Scores are computed from normalized message buckets and the active weight
settings. Unavailable risk does not contribute. A mailbox with only confirmed
clean mail scores 0. A mailbox with no scored messages stays unavailable.
"""

from __future__ import annotations

import math

from analysis.normalize import (
    RANKED_RISKS,
    RISK_NONE,
    RISK_UNAVAILABLE,
    RISK_UNRATED,
)

CATEGORY_NONE = "Risk Yok"
CATEGORY_LOW = "Düşük"
CATEGORY_MEDIUM = "Orta"
CATEGORY_HIGH = "Yüksek"
CATEGORY_CRITICAL = "Kritik"
CATEGORY_UNKNOWN = "Veri mevcut değil"


def message_weight(risk: str, final_status: str, threat_type: str | None, settings: dict) -> float | None:
    if risk == RISK_UNAVAILABLE:
        return None
    if risk == RISK_NONE:
        return 0.0
    base_table = settings["base"]
    if risk == RISK_UNRATED:
        base = float(base_table.get(RISK_UNRATED, 1.0))
    elif risk in base_table:
        base = float(base_table[risk])
    else:
        return None
    action_mult = float(settings["action"].get(final_status, settings["action"].get("unknown", 0.5)))
    threat_mult = float(settings["threat"].get(threat_type or "Other", 1.0)) if risk in RANKED_RISKS or risk == RISK_UNRATED else 1.0
    if risk == RISK_UNRATED and not threat_type:
        threat_mult = 1.0
    return base * action_mult * threat_mult


def score_from_weight(total: float, settings: dict) -> int:
    scale = float(settings.get("scale") or 40.0)
    if scale <= 0:
        scale = 40.0
    if total <= 0:
        return 0
    value = 100.0 * (1.0 - math.exp(-total / scale))
    return int(max(0, min(100, round(value))))


def category_for(score: int | None, settings: dict, *, has_contribution: bool) -> str:
    if not has_contribution or score is None:
        return CATEGORY_UNKNOWN
    thresholds = settings.get("thresholds") or {}
    medium = float(thresholds.get("medium", 25))
    high = float(thresholds.get("high", 50))
    critical = float(thresholds.get("critical", 75))
    if score <= 0:
        return CATEGORY_NONE
    if score >= critical:
        return CATEGORY_CRITICAL
    if score >= high:
        return CATEGORY_HIGH
    if score >= medium:
        return CATEGORY_MEDIUM
    return CATEGORY_LOW


def summarize_buckets(buckets: list[dict], settings: dict) -> dict:
    """Fold grouped rows of risk_level, final_status, threat_type, count."""
    total_weight = 0.0
    contributing = 0
    unscored = 0
    clean = 0
    parts: list[tuple[float, str]] = []
    for bucket in buckets:
        count = int(bucket.get("count") or 0)
        if count <= 0:
            continue
        weight = message_weight(
            bucket.get("risk_level") or RISK_UNAVAILABLE,
            bucket.get("final_status") or "unknown",
            bucket.get("threat_type"),
            settings,
        )
        if weight is None:
            unscored += count
            continue
        if weight == 0:
            clean += count
            contributing += count
            continue
        total_weight += weight * count
        contributing += count
        label = (
            f"{bucket.get('risk_level')} / {bucket.get('threat_type') or 'tür yok'} / "
            f"{bucket.get('final_status')} × {count}"
        )
        parts.append((weight * count, label))
    has_contribution = contributing > 0
    score = score_from_weight(total_weight, settings) if has_contribution else None
    category = category_for(score, settings, has_contribution=has_contribution)
    parts.sort(reverse=True)
    if not has_contribution and unscored:
        explanation = "Skor hesaplanamadı. Kayıtların risk alanı boş veya kullanılamıyor."
    elif not has_contribution:
        explanation = "Bu yön için skorlanacak ileti yok."
    elif total_weight <= 0:
        explanation = "Skorlanan iletiler temiz. Katkı ağırlığı 0."
    else:
        top = "; ".join(label for _, label in parts[:3])
        explanation = (
            f"Ağırlıklı toplam {total_weight:.1f}. "
            f"Skor = yuvarlanmış 100 × (1 − e^(−toplam / {float(settings.get('scale') or 40):.0f})). "
            f"Başlıca katkılar: {top}."
        )
    return {
        "score": score,
        "category": category,
        "weight": round(total_weight, 2),
        "contributing": contributing,
        "unscored": unscored,
        "clean": clean,
        "explanation": explanation,
        "top_threats": [label for _, label in parts[:4]],
    }
