"""Yes/no confirmation that does not proceed on dismiss."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget


def confirm(parent: QWidget | None, title: str, message: str) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
    box.button(QMessageBox.StandardButton.Yes).setText("Onayla")
    box.button(QMessageBox.StandardButton.Cancel).setText("Vazgeç")
    return box.exec() == QMessageBox.StandardButton.Yes
