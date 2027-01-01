"""Окно «Пледик на котика»: выбрать конкретного малыша и укутать его."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .config import asset_path
from .settings_dialog import stylesheet_for_theme
from .theme import font, install_platform_fonts
from .ui_theme import DEFAULT_UI_THEME
from .world import BLANKET_COST


class BlanketDialog(QDialog):
    """Список котиков с кнопками «Накинуть пледик» / «Снять пледик»."""

    def __init__(self, world, parent=None):
        super().__init__(parent)
        install_platform_fonts()
        self.world = world
        self._buttons: dict[int, QPushButton] = {}
        self.setWindowTitle('Пледик на котика')
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setFont(font(14))
        self.setStyleSheet(stylesheet_for_theme(DEFAULT_UI_THEME))
        self.setMinimumWidth(620)
        self._build()
        self.adjustSize()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(10)

        title = QLabel('Пледик на котика', self)
        title.setObjectName('Title')
        root.addWidget(title)
        sub = QLabel(f'Выбери, кого укутать. Накинуть пледик — {BLANKET_COST} малышариков, снять — бесплатно. '
                     'Пледик остаётся на котике во сне, еде, ТВ и играх.', self)
        sub.setObjectName('MutedLabel')
        sub.setFont(font(13.0))
        sub.setWordWrap(True)
        root.addWidget(sub)

        cats = list(getattr(self.world, 'cats', ()))
        if not cats:
            empty = QLabel('На столе пока нет котиков. Позови их кнопкой «Позвать» — и возвращайся ♥', self)
            empty.setObjectName('MutedLabel')
            empty.setFont(font(13.2))
            empty.setWordWrap(True)
            root.addWidget(empty)
        else:
            card = QFrame(self)
            card.setObjectName('Card')
            grid = QGridLayout(card)
            grid.setContentsMargins(16, 14, 16, 14)
            grid.setHorizontalSpacing(18)
            grid.setVerticalSpacing(8)
            for index, cat in enumerate(cats):
                name = QLabel(cat.name, card)
                name.setObjectName('RowTitle')
                name.setFont(font(15.0, QFont.Weight.DemiBold))
                button = QPushButton(self._button_text(cat), card)
                button.setObjectName('SoftButton')
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setMinimumWidth(150)
                button.setToolTip(self._button_tooltip(cat))
                button.clicked.connect(lambda checked=False, c=cat: self._toggle(c))
                self._buttons[cat.id] = button
                cell = QHBoxLayout()
                cell.setSpacing(10)
                cell.addWidget(name, 1)
                cell.addWidget(button)
                grid.addLayout(cell, index // 2, index % 2)
            root.addWidget(card)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.status = QLabel('', self)
        self.status.setObjectName('MutedLabel')
        self.status.setFont(font(12.6))
        footer.addWidget(self.status, 1)
        self.btn_clear = QPushButton('Снять пледики со всех', self)
        self.btn_clear.setObjectName('GhostButton')
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.setToolTip('Снять пледик со всех котиков, включая ушедших гулять')
        self.btn_clear.clicked.connect(self._clear_all)
        footer.addWidget(self.btn_clear)
        self.btn_done = QPushButton('Готово ♥', self)
        self.btn_done.setObjectName('PrimaryButton')
        self.btn_done.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_done.clicked.connect(self.accept)
        footer.addWidget(self.btn_done)
        root.addLayout(footer)
        self._refresh()

    @staticmethod
    def _button_text(cat) -> str:
        return 'Снять пледик' if getattr(cat, 'blanket', False) else 'Накинуть пледик'

    @staticmethod
    def _button_tooltip(cat) -> str:
        if getattr(cat, 'blanket', False):
            return f'Снять пледик с котика {cat.name}'
        return f'Накинуть пледик на котика {cat.name} за {BLANKET_COST} малышариков'

    def _toggle(self, cat) -> None:
        result = self.world.toggle_blanket(cat)
        if result == 'busy':
            self.status.setText('Котик сейчас недоступен')
            return
        if result == 'poor':
            self.status.setText(f'Нужно {BLANKET_COST} малышариков — пока не хватает ♥')
            return
        self._refresh()

    def _clear_all(self) -> None:
        self.world.clear_blankets()
        self._refresh()

    def _refresh(self) -> None:
        cats = list(getattr(self.world, 'cats', ()))
        for cat in cats:
            button = self._buttons.get(cat.id)
            if button is not None:
                button.setText(self._button_text(cat))
                button.setToolTip(self._button_tooltip(cat))
        total = len(cats) + len(getattr(self.world, 'away_cats', ()))
        covered = sum(1 for c in (*cats, *getattr(self.world, 'away_cats', ())) if getattr(c, 'blanket', False))
        self.status.setText(f'Укутано: {covered} из {total}' if total else '')
        if hasattr(self, 'btn_clear'):
            self.btn_clear.setEnabled(covered > 0)


__all__ = ['BlanketDialog']
