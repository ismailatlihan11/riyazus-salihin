"""Excel and PDF exports built only from stored analysis results."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from analysis.service import AnalyticsService

NAVY = colors.HexColor("#0B1220")
ACCENT = colors.HexColor("#3987E8")
PANEL = colors.HexColor("#F8FAFC")
LINE = colors.HexColor("#CBD5E1")
TEXT = colors.HexColor("#0F172A")
MUTED = colors.HexColor("#475569")


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def export_excel(service: AnalyticsService, report: str, filters: dict, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    path = destination if destination.suffix.lower() == ".xlsx" else destination / f"{report}-{_stamp()}.xlsx"
    frames = _frames(service, report, filters)
    with pd.ExcelWriter(str(path), engine="openpyxl") as writer:
        for name, frame in frames.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
    return path


def export_pdf(service: AnalyticsService, report: str, filters: dict, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    path = destination if destination.suffix.lower() == ".pdf" else destination / f"{report}-{_stamp()}.pdf"
    page = landscape(A4) if report in {"traffic", "security", "users"} else A4
    doc = SimpleDocTemplate(str(path), pagesize=page, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    title_style = ParagraphStyle("title", fontName="Times-Bold", fontSize=16, textColor=TEXT, leading=20)
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=9, textColor=MUTED, leading=12)
    story = [
        Paragraph("Mail Gateway Analyzer", title_style),
        Paragraph("DDEI 5.1 · MTA · Çevrimdışı rapor", body),
        Spacer(1, 4 * mm),
        Paragraph(_report_title(report), title_style),
        Spacer(1, 3 * mm),
    ]
    session = service.active_session()
    if session:
        story.append(Paragraph(
            f"Veri kümesi: {session['imported_at']} · Dönem: {session.get('period_start') or '—'} — {session.get('period_end') or '—'}",
            body,
        ))
        story.append(Spacer(1, 3 * mm))
    frames = _frames(service, report, filters)
    for name, frame in frames.items():
        story.append(Paragraph(name, body))
        story.append(Spacer(1, 1.5 * mm))
        preview = frame.head(40)
        header = list(preview.columns)
        data = [header] + preview.fillna("").astype(str).values.tolist()
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
            ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 1), (-1, -1), PANEL),
            ("TEXTCOLOR", (0, 1), (-1, -1), TEXT),
            ("GRID", (0, 0), (-1, -1), 0.25, LINE),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LINEBEFORE", (0, 0), (0, 0), 3, ACCENT),
        ]))
        story.append(table)
        story.append(Spacer(1, 4 * mm))
    if not frames:
        story.append(Paragraph("Dışa aktarılacak kayıt yok.", body))
    doc.build(story)
    return path


def _report_title(report: str) -> str:
    return {
        "executive": "Günlük Yönetici Özeti",
        "traffic": "Posta Trafiği",
        "security": "Güvenlik Bulguları",
        "risky": "Riskli ve İletilen İletiler",
        "users": "Kullanıcı Trafiği",
        "exposure": "Kullanıcı Risk Maruziyeti",
        "outbound": "Giden Güvenlik",
        "domains": "Domain Analizi",
    }.get(report, report)


def _frames(service: AnalyticsService, report: str, filters: dict) -> dict[str, pd.DataFrame]:
    if report == "executive":
        dash = service.dashboard(filters)
        kpis = pd.DataFrame([
            {"Metrik": "Toplam kayıt", "Değer": dash["counts"]["total"]},
            {"Metrik": "Benzersiz ileti", "Değer": dash["counts"]["distinct"]},
            {"Metrik": "Gelen", "Değer": dash["incoming"]},
            {"Metrik": "Giden", "Değer": dash["outgoing"]},
            {"Metrik": "İletilen", "Değer": dash["counts"]["delivered"]},
            {"Metrik": "Engellenen / karantina", "Değer": dash["counts"]["blocked"] + dash["counts"]["quarantined"]},
            {"Metrik": "Riskli ve iletilen", "Değer": dash["risky_delivered"]},
        ])
        return {"Ozet": kpis, "Trend": pd.DataFrame(dash["trend"])}
    if report == "traffic":
        page = service.message_page(filters, page=1, page_size=5000)
        return {"Trafig": pd.DataFrame(page["rows"])}
    if report == "security":
        summary = service.security_summary(filters)
        return {"Gruplar": pd.DataFrame(summary["groups"]), "Tehditler": pd.DataFrame(summary["names"])}
    if report == "risky":
        scoped = dict(filters)
        scoped["risky_delivered_only"] = True
        page = service.message_page(scoped, page=1, page_size=5000)
        return {"RiskliIletilen": pd.DataFrame(page["rows"])}
    if report in {"users", "exposure", "outbound"}:
        rows = []
        for user in service.user_rows(filters):
            rows.append({
                "E-posta": user["email"],
                "Giden": user["sent"],
                "Gelen": user["received"],
                "Ic giden": user["internal_sent"],
                "Dis giden": user["external_sent"],
                "Iletilen": user["delivered"],
                "Yuksek risk alinan": user["high_received"],
                "Riskli iletilen": user["risky_delivered"],
                "Maruziyet": user["exposure"]["score"],
                "Maruziyet sinifi": user["exposure"]["category"],
                "Giden risk": user["outbound"]["score"],
                "Giden sinif": user["outbound"]["category"],
            })
        frame = pd.DataFrame(rows)
        if report == "outbound":
            frame = frame.sort_values("Giden risk", ascending=False) if not frame.empty else frame
        if report == "exposure":
            frame = frame.sort_values("Maruziyet", ascending=False) if not frame.empty else frame
        return {"Kullanicilar": frame}
    if report == "domains":
        summary = service.domain_summary(filters)
        return {name: pd.DataFrame(rows) for name, rows in summary.items()}
    return {}
