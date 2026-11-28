"""QTableView backed by the current page of rows, not one widget per cell."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from analysis.normalize import OUTCOME_LABELS, display_value
from ui.components.pagination import PaginationWidget
from ui.styles import RISK_COLORS, STATUS_COLORS


class DictTableModel(QAbstractTableModel):
    def __init__(self, columns: list[tuple], parent=None) -> None:
        super().__init__(parent)
        self.columns = columns
        self.rows: list[dict] = []

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.columns[section][1]
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        key = self.columns[index.column()][0]
        value = self.rows[index.row()].get(key)
        if role == Qt.ItemDataRole.DisplayRole:
            if value is None or value == "":
                return "Veri mevcut değil"
            return str(value)
        if role == Qt.ItemDataRole.UserRole:
            return value
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        return None

    def row(self, index: int) -> dict:
        return self.rows[index]


class BadgeDelegate(QStyledItemDelegate):
    def __init__(self, kind: str, parent=None) -> None:
        super().__init__(parent)
        self.kind = kind

    def paint(self, painter: QPainter, option, index) -> None:
        painter.save()
        value = index.data(Qt.ItemDataRole.UserRole)
        text = index.data(Qt.ItemDataRole.DisplayRole) or "Veri mevcut değil"
        if self.kind == "status":
            color = QColor(STATUS_COLORS.get(str(value), "#94A3B8"))
            if str(value) in OUTCOME_LABELS and text == str(value):
                text = OUTCOME_LABELS[str(value)]
        elif self.kind == "score":
            self._paint_score(painter, option, value)
            painter.restore()
            return
        else:
            color = QColor(RISK_COLORS.get(str(value), "#94A3B8"))
        rect = option.rect.adjusted(8, 8, -8, -8)
        text_width = painter.fontMetrics().horizontalAdvance(str(text)) + 28
        rect.setWidth(min(rect.width(), max(text_width, 72)))
        painter.setPen(color)
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), 36))
        painter.drawRoundedRect(rect, 8, 8)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(text))
        painter.restore()

    def _paint_score(self, painter: QPainter, option, value) -> None:
        rect = option.rect.adjusted(8, 12, -8, -12)
        rect.setWidth(min(rect.width(), 72))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#0B1220"))
        painter.drawRoundedRect(rect, 4, 4)
        try:
            score = int(value)
        except (TypeError, ValueError):
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(option.rect, Qt.AlignmentFlag.AlignCenter, display_value(None))
            return
        fill = rect.adjusted(0, 0, -int(rect.width() * (1 - max(0, min(score, 100)) / 100)), 0)
        color = QColor("#22C55E" if score < 25 else "#EAB308" if score < 50 else "#F97316" if score < 75 else "#EF4444")
        painter.setBrush(color)
        painter.drawRoundedRect(fill, 4, 4)
        painter.setPen(QColor("#F1F5F9"))
        painter.drawText(option.rect, Qt.AlignmentFlag.AlignCenter, str(score))


class DataTable(QWidget):
    activated = Signal(dict)
    sort_changed = Signal(str, bool)
    page_changed = Signal(int)

    def __init__(self, columns: list[tuple], parent=None, page_size: int = 50, *, fit: bool = False) -> None:
        super().__init__(parent)
        self.page_size = page_size
        self.model = DictTableModel(columns)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setAlternatingRowColors(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.view.setSortingEnabled(False)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setDefaultSectionSize(42)
        self.view.horizontalHeader().setStretchLastSection(True)
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.view.horizontalHeader().setFixedHeight(44)
        self.view.setShowGrid(False)
        self.view.setWordWrap(False)
        self.view.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.view.horizontalHeader().setMinimumSectionSize(72)
        if fit:
            self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.view.doubleClicked.connect(self._activate)
        self.view.horizontalHeader().sectionClicked.connect(self._sort)
        self._descending = True
        for index, column in enumerate(columns):
            if len(column) > 2 and column[2]:
                self.view.setColumnWidth(index, column[2])
            kind = column[3] if len(column) > 3 else None
            if kind in {"risk", "status", "score"}:
                self.view.setItemDelegateForColumn(index, BadgeDelegate(kind, self.view))
        self.pager = PaginationWidget()
        self.pager.page_changed.connect(self.page_changed.emit)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.pager)

    def set_page(self, rows: list[dict], total: int, page: int) -> None:
        self.model.set_rows(rows)
        self.pager.set_state(total, page, self.page_size)

    def selected_rows(self) -> list[dict]:
        indexes = self.view.selectionModel().selectedRows()
        return [self.model.row(index.row()) for index in indexes]

    def _activate(self, index: QModelIndex) -> None:
        if index.isValid():
            self.activated.emit(self.model.row(index.row()))

    def _sort(self, section: int) -> None:
        key = self.model.columns[section][0]
        self._descending = not self._descending
        self.sort_changed.emit(key, self._descending)
