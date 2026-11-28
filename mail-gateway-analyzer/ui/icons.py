"""Local line icons drawn at runtime. No remote assets and no emoji."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

_CACHE: dict[tuple[str, str], QIcon] = {}


def icon(name: str, color: str = "#A5B4C7") -> QIcon:
    key = (name, color)
    if key not in _CACHE:
        _CACHE[key] = _build(name, color)
    return key and _CACHE[key]


def _build(name: str, color: str) -> QIcon:
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    _DRAW.get(name, _draw_dot)(painter)
    painter.end()
    return QIcon(pixmap)


def _draw_dashboard(p: QPainter) -> None:
    p.drawRoundedRect(3, 3, 7, 7, 1.5, 1.5)
    p.drawRoundedRect(14, 3, 7, 7, 1.5, 1.5)
    p.drawRoundedRect(3, 14, 7, 7, 1.5, 1.5)
    p.drawRoundedRect(14, 14, 7, 7, 1.5, 1.5)


def _draw_import(p: QPainter) -> None:
    p.drawRoundedRect(4, 3, 16, 18, 2, 2)
    p.drawLine(8, 11, 12, 15)
    p.drawLine(12, 15, 16, 11)
    p.drawLine(12, 7, 12, 15)


def _draw_traffic(p: QPainter) -> None:
    p.drawPolyline([QPointF(3, 17), QPointF(8, 12), QPointF(12, 15), QPointF(21, 6)])
    p.drawLine(16, 6, 21, 6)
    p.drawLine(21, 6, 21, 11)


def _draw_users(p: QPainter) -> None:
    p.drawEllipse(9, 4, 6, 6)
    p.drawArc(5, 12, 14, 9, 20 * 16, 140 * 16)


def _draw_domain(p: QPainter) -> None:
    p.drawEllipse(4, 4, 16, 16)
    p.drawEllipse(4, 8, 16, 8)
    p.drawLine(12, 4, 12, 20)


def _draw_security(p: QPainter) -> None:
    p.drawPolygon([QPointF(12, 3), QPointF(20, 6), QPointF(20, 12), QPointF(12, 21), QPointF(4, 12), QPointF(4, 6)])
    p.drawLine(12, 8, 12, 14)


def _draw_risky(p: QPainter) -> None:
    p.drawPolygon([QPointF(12, 3), QPointF(21, 19), QPointF(3, 19)])
    p.drawLine(12, 9, 12, 14)
    p.drawPoint(QPointF(12, 16.5))


def _draw_blocked(p: QPainter) -> None:
    p.drawEllipse(4, 4, 16, 16)
    p.drawLine(7, 7, 17, 17)


def _draw_threat(p: QPainter) -> None:
    p.drawEllipse(4, 4, 16, 16)
    p.drawEllipse(9, 9, 6, 6)
    p.drawLine(12, 2, 12, 5)


def _draw_history(p: QPainter) -> None:
    p.drawArc(4, 4, 16, 16, 40 * 16, 280 * 16)
    p.drawLine(12, 7, 12, 12)
    p.drawLine(12, 12, 16, 14)


def _draw_reports(p: QPainter) -> None:
    p.drawRoundedRect(5, 3, 14, 18, 2, 2)
    p.drawLine(8, 8, 16, 8)
    p.drawLine(8, 12, 16, 12)
    p.drawLine(8, 16, 13, 16)


def _draw_settings(p: QPainter) -> None:
    p.drawEllipse(8, 8, 8, 8)
    for angle in range(0, 360, 45):
        p.save()
        p.translate(12, 12)
        p.rotate(angle)
        p.drawLine(0, -7, 0, -10)
        p.restore()


def _draw_about(p: QPainter) -> None:
    p.drawEllipse(4, 4, 16, 16)
    p.drawLine(12, 11, 12, 17)
    p.drawPoint(QPointF(12, 8))


def _draw_search(p: QPainter) -> None:
    p.drawEllipse(4, 4, 11, 11)
    p.drawLine(14, 14, 20, 20)


def _draw_mail(p: QPainter) -> None:
    p.drawRoundedRect(3, 6, 18, 13, 2, 2)
    p.drawLine(3, 7, 12, 13)
    p.drawLine(21, 7, 12, 13)


def _draw_dot(p: QPainter) -> None:
    p.drawEllipse(9, 9, 6, 6)


_DRAW = {
    "dashboard": _draw_dashboard,
    "import": _draw_import,
    "traffic": _draw_traffic,
    "users": _draw_users,
    "domain": _draw_domain,
    "security": _draw_security,
    "risky": _draw_risky,
    "blocked": _draw_blocked,
    "threat": _draw_threat,
    "history": _draw_history,
    "reports": _draw_reports,
    "settings": _draw_settings,
    "about": _draw_about,
    "search": _draw_search,
    "mail": _draw_mail,
}
