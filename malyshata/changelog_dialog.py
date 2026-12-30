"""Окно полной истории обновлений Малышат."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from .config import asset_path, resource_root
from .theme import font, localize_stylesheet
from .ui_theme import normalize_ui_theme


def _changelog_candidates():
    yield asset_path("changelog.md")
    try:
        yield resource_root() / "CHANGELOG.md"
    except Exception:
        pass
    if getattr(sys, "frozen", False):
        yield Path(sys.executable).resolve().parent / "CHANGELOG.md"


def load_changelog_text() -> str:
    for candidate in _changelog_candidates():
        try:
            text = candidate.read_text(encoding="utf-8")
            if text.strip():
                return text
        except OSError:
            continue
    return "История обновлений пока недоступна."


def split_releases(markdown: str) -> list[str]:
    parts = re.split(r"(?m)^(?=## )", markdown)
    return [part.strip() for part in parts if part.strip().startswith("## ")]


def chronological_markdown(markdown: str | None = None) -> str:
    """Все релизы в хронологическом порядке: от первой версии к последней."""
    text = load_changelog_text() if markdown is None else markdown
    releases = split_releases(text)
    return "\n\n".join(reversed(releases)) if releases else text.strip()


class ChangelogDialog(QDialog):
    """Прокручиваемая история всех выпусков — открывается кнопкой из настроек."""

    def __init__(self, parent=None, theme: str | None = None):
        super().__init__(parent)
        self._theme = normalize_ui_theme(theme or "experimental")
        dark = self._theme == "experimental"
        self.setWindowTitle("История обновлений — Малышата")
        self.setWindowIcon(QIcon(str(asset_path("app_icon.ico"))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.resize(820, 760)
        self.setMinimumSize(680, 520)
        self.setStyleSheet(localize_stylesheet(DARK_STYLE if dark else LIGHT_STYLE))
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(10)
        title = QLabel("История обновлений", self)
        title.setFont(font(24, QFont.Weight.Bold))
        root.addWidget(title)
        hint = QLabel("Все версии Малышат — от самой первой до последней ♥", self)
        hint.setObjectName("MutedLabel")
        root.addWidget(hint)
        self.text = QTextBrowser(self)
        self.text.setObjectName("HistoryText")
        self.text.setOpenExternalLinks(False)
        self.text.setReadOnly(True)
        self.text.document().setDocumentMargin(14)
        markdown = chronological_markdown()
        try:
            self.text.setMarkdown(markdown)
        except Exception:
            self.text.setPlainText(markdown)
        root.addWidget(self.text, 1)
        bottom = QHBoxLayout()
        signature = QLabel("спасибо, что ты с нами · для Сашки и Тани", self)
        signature.setObjectName("MutedLabel")
        bottom.addWidget(signature)
        bottom.addStretch(1)
        close = QPushButton("Закрыть", self)
        close.setObjectName("CloseButton")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setDefault(True)
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self.text.verticalScrollBar().setValue(0)


LIGHT_STYLE = """
QDialog { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fdf3ec, stop:0.5 #f9edf2, stop:1 #efe9fa); }
QLabel { color: #4b3346; }
QLabel#MutedLabel { color: #8e7688; }
QTextBrowser#HistoryText { background-color: rgba(255,252,248,235); color: #4b3346; border: 1.2px solid #ead7e2; border-radius: 14px; padding: 6px; selection-background-color: #ffc2d3; }
QPushButton#CloseButton { background-color: #ff8fa9; color: #fffdf9; border: 1.5px solid #e27794; border-radius: 14px; padding: 9px 24px; font-family: "Segoe UI"; font-size: 14px; font-weight: 600; }
QPushButton#CloseButton:hover { background-color: #ff9fb6; }
"""

DARK_STYLE = """
QDialog { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0c152b, stop:0.55 #121e3b, stop:1 #231a3c); }
QLabel { color: #edf3ff; }
QLabel#MutedLabel { color: #9fb0d0; }
QTextBrowser#HistoryText { background-color: rgba(12, 20, 39, 235); color: #e6edff; border: 1.2px solid rgba(110,140,220,80); border-radius: 14px; padding: 6px; selection-background-color: #3d6fd6; }
QPushButton#CloseButton { background-color: #4f8cff; color: #ffffff; border: 1.5px solid #74a6ff; border-radius: 14px; padding: 9px 24px; font-family: "Segoe UI"; font-size: 14px; font-weight: 600; }
QPushButton#CloseButton:hover { background-color: #69a1ff; }
"""
