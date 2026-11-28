"""Matplotlib panel styled for the dark SOC background."""

from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ui.styles import COLORS


class ChartPanel(QWidget):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.figure = Figure(figsize=(6, 3.2), layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(220)
        self.axis = self.figure.add_subplot(111)
        self._title = QLabel(title)
        self._title.setObjectName("SectionTitle")
        self._annotation = None
        self._points: list[tuple] = []
        self.canvas.mpl_connect("motion_notify_event", self._hover)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._title)
        layout.addWidget(self.canvas, 1)
        self.clear("Veri yok")

    def set_chart_height(self, height: int) -> None:
        self.canvas.setMinimumHeight(height)
        self.canvas.setMaximumHeight(height)

    def clear(self, message: str = "Veri yok") -> None:
        self.axis.clear()
        self._style_axis()
        self.axis.text(0.5, 0.5, message, transform=self.axis.transAxes, ha="center", va="center", color=COLORS["muted"])
        self._points = []
        self.canvas.draw_idle()

    def plot(self, draw) -> None:
        self.axis.clear()
        self._style_axis()
        self._points = []
        draw(self.axis, self._points)
        self.canvas.draw_idle()

    def _style_axis(self) -> None:
        self.figure.patch.set_facecolor(COLORS["panel"])
        self.axis.set_facecolor(COLORS["panel"])
        self.axis.tick_params(colors=COLORS["text_secondary"], labelsize=9)
        for spine in self.axis.spines.values():
            spine.set_color(COLORS["border"])
        self.axis.grid(True, color=COLORS["border"], linewidth=0.6, alpha=0.7)
        self.axis.title.set_color(COLORS["text"])
        self.axis.xaxis.label.set_color(COLORS["text_secondary"])
        self.axis.yaxis.label.set_color(COLORS["text_secondary"])

    def _hover(self, event) -> None:
        if self._annotation is None:
            self._annotation = self.axis.annotate(
                "",
                xy=(0, 0),
                xytext=(8, 8),
                textcoords="offset points",
                color=COLORS["text"],
                fontsize=8,
                bbox={"boxstyle": "round", "fc": COLORS["panel_alt"], "ec": COLORS["border"]},
            )
            self._annotation.set_visible(False)
        if not event.inaxes or not self._points or event.xdata is None or event.ydata is None:
            if self._annotation.get_visible():
                self._annotation.set_visible(False)
                self.canvas.draw_idle()
            return
        nearest = min(self._points, key=lambda item: (item[0] - event.xdata) ** 2 + (item[1] - event.ydata) ** 2)
        self._annotation.xy = (nearest[0], nearest[1])
        self._annotation.set_text(nearest[2])
        self._annotation.set_visible(True)
        self.canvas.draw_idle()
