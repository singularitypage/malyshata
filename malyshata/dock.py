"""Нижняя панель управления малышатами: тёплая пилюля с кнопками-иконками."""
from __future__ import annotations

import os

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QRegion)
from PySide6.QtWidgets import QWidget

from .config import asset_path
from .theme import INK, INK_SOFT, draw_heart, draw_soft_shadow, draw_sparkle, font, handwritten
from .ui_icons import paint_ui_icon
from .ui_theme import normalize_ui_theme
from .win_effects import apply_acrylic, disable_acrylic

OUTER_W = 1258
OUTER_H = 124
PANEL_RECT = QRectF(18, 8, 1222, 102)
# Тёмное акриловое стекло экспериментальной темы (в духе Artisha Connect).
GLASS_TINT = (14, 20, 38, 170)


def _coins_word(n: int) -> str:
    """Правильная форма слова «малышарик» для числа."""
    n = abs(int(n)) % 100
    n1 = n % 10
    if 11 <= n <= 19:
        return 'малышариков'
    if n1 == 1:
        return 'малышарик'
    if 2 <= n1 <= 4:
        return 'малышарика'
    return 'малышариков'


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _fit_label_font(size_px: float, weight: QFont.Weight, text: str, max_width: float,
                    minimum_px: int = 9) -> QFont:
    """Подпись, которая помещается в рамку: при нехватке места шрифт чуть уменьшается."""
    size = max(minimum_px, int(round(size_px)))
    f = font(size, weight)
    while size > minimum_px and QFontMetricsF(f).horizontalAdvance(text) > max_width:
        size -= 1
        f = font(size, weight)
    return f


class DockButton(QWidget):
    clicked = Signal(str)
    drag_started = Signal(str)
    drag_moved = Signal(str, QPoint)
    drag_finished = Signal(str, QPoint)

    def __init__(self, key: str, label: str, icon: str, tooltip: str, *,
                 accent: str = '#ff8fa9', compact: bool = False, draggable: bool = False,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self.label = label
        self.icon_name = icon
        self.accent = accent
        self.compact = compact
        self.draggable = bool(draggable)
        self.active = False
        self._hover = False
        self._pressed = False
        self._drag_origin: QPoint | None = None
        self._item_dragging = False
        self.label_size = 12.2
        self.theme = 'experimental'
        self._lift = 0.0
        self.setToolTip(tooltip)
        self.setAccessibleName(label or tooltip)
        self.setAccessibleDescription(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if compact:
            self.setFixedSize(28, 36)
        else:
            self.setFixedSize(62, 82)

    def set_active(self, active: bool) -> None:
        if self.active != active:
            self.active = bool(active)
            self.update()

    def set_theme(self, theme: str) -> None:
        theme = normalize_ui_theme(theme)
        if self.theme != theme:
            self.theme = theme
            self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        if not self._item_dragging:
            self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._drag_origin = event.globalPosition().toPoint()
            self._item_dragging = False
            self.update()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (self.draggable and self._pressed and self._drag_origin is not None
                and event.buttons() & Qt.MouseButton.LeftButton):
            gp = event.globalPosition().toPoint()
            if (not self._item_dragging
                    and (gp - self._drag_origin).manhattanLength() >= 6):
                self._item_dragging = True
                self._hover = False
                self.update()
                self.drag_started.emit(self.key)
            if self._item_dragging:
                self.drag_moved.emit(self.key, gp)
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            self._drag_origin = None
            was_dragging = self._item_dragging
            self._item_dragging = False
            self.update()
            if was_dragging:
                self.drag_finished.emit(self.key, event.globalPosition().toPoint())
            elif self.rect().contains(event.position().toPoint()):
                self.clicked.emit(self.key)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        dark = self.theme == 'experimental'
        ac = QColor(self.accent)
        if dark:
            ac = ac.lighter(118)
        if self.compact:
            center = QPointF(self.width() / 2.0, self.height() / 2.0)
            if self._hover or self._pressed:
                p.setPen(Qt.PenStyle.NoPen)
                if dark:
                    p.setBrush(QColor(95, 120, 180, 110) if not self._pressed else QColor(120, 150, 220, 140))
                else:
                    p.setBrush(QColor(255, 246, 241, 235) if not self._pressed else QColor(255, 235, 231, 245))
                p.drawEllipse(center, 13.6, 13.6)
            paint_ui_icon(p, self.icon_name, center.x(), center.y(), 22.0, accent=self.accent, active=self.active)
            p.end()
            return

        draw_rect = QRectF(3.0, 2.0 + (1.0 if self._pressed else 0.0), self.width() - 6.0, self.height() - 5.0)
        if self.active:
            # Только мягкая заливка и полоска-индикатор, без контурной рамки.
            p.setBrush(QColor(ac.red(), ac.green(), ac.blue(), 58 if dark else 35))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(draw_rect, 19, 19)
        elif self._hover or self._pressed:
            p.setPen(Qt.PenStyle.NoPen)
            if dark:
                p.setBrush(QColor(90, 115, 175, 95) if not self._pressed else QColor(115, 145, 215, 130))
            else:
                p.setBrush(QColor(255, 247, 242, 240) if not self._pressed else QColor(255, 235, 232, 245))
            p.drawRoundedRect(draw_rect.adjusted(0, 0, 0, -1), 19, 19)
        # Значки плавают прямо на стекле: без постоянных кругов-подложек и рамок.
        cx = self.width() / 2.0
        icon_cy = 28.0 - (1.5 if self._hover and not self._pressed else 0.0)
        paint_ui_icon(p, self.icon_name, cx, icon_cy, 35.0, accent=self.accent, active=self.active)
        # подпись: шрифт сам уменьшается, если не помещается в кнопку
        lf = _fit_label_font(self.label_size, QFont.Weight.DemiBold if self.active else QFont.Weight.Medium,
                            self.label, self.width() - 5.0, minimum_px=9)
        p.setFont(lf)
        if dark:
            p.setPen(QColor('#ffffff') if self.active else QColor('#c8d3ea'))
        else:
            p.setPen(QColor('#5a3a50') if self.active else QColor('#735366'))
        text_rect = QRectF(0, 57.0, self.width(), 19.0)
        p.drawText(text_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self.label)
        if self.active:
            p.setBrush(ac)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(cx - 6.0, 75.0, 12, 3.0), 1.5, 1.5)
        p.end()


class DockWindow(QWidget):
    action = Signal(str)
    moved = Signal(QPoint)
    drag_started = Signal(str)
    drag_moved = Signal(str, QPoint)
    drag_finished = Signal(str, QPoint)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle('Малышата — панель управления')
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(OUTER_W, OUTER_H)
        self.setMouseTracking(True)
        self._logo = QPixmap(str(asset_path('app_icon.png')))
        self._dragging = False
        self._drag_offset = QPoint()
        self._mode_key: str | None = None
        self._music_active = False
        self.wallet = 0
        self.buttons: dict[str, DockButton] = {}
        specs = (
            ('food', 'Корм', 'food', 'Покормить: поставить миску с кормом · миску можно перетащить, ПКМ — убрать', '#ff93ad'),
            ('treats', 'Вкусняшки', 'treats', 'Угостить вкусняшками: насыпать лакомство · ПКМ по миске — убрать', '#f0ad46'),
            ('water', 'Вода', 'water', 'Поставить водичку · миску можно перетащить, ПКМ — убрать', '#76bfe8'),
            ('rod', 'Удочка', 'rod', 'Удочка с рыбкой: котики будут за ней бегать', '#ffa283'),
            ('call', 'Позвать', 'call', 'Позвать всех котиков к курсору · убежавших тоже вернёт', '#f3b553'),
            ('photo', 'Сюрприз', 'photo', 'Романтическая открытка с тёплыми словами', '#bb9bea'),
            ('bed', 'Лежанка', 'bed', 'Постелить лежанку: кликни по котику или по свободному месту · потом её можно перетащить, ПКМ — убрать', '#e79ab5'),
            ('tv', 'Телевизор', 'tv', 'Телевизор с кроватью за 150 малышариков · перетаскивается мышью, ПКМ — убрать и вернуть малышарики', '#8fa8e7'),
            ('release', 'Отпустить', 'leave',
             'Отпустить всех котиков гулять за край экрана · вернуть — кнопка «Вернуть»', '#e7b06a'),
            ('return', 'Вернуть', 'return',
             'Пригласить обратно убежавших котиков — они вернутся и прибегут', '#9fd3b0'),
        )
        for i, (key, label, icon, tip, accent) in enumerate(specs):
            b = DockButton(key, label, icon, tip, accent=accent, parent=self)
            b.move(234 + i * 65, 20)
            b.clicked.connect(self._on_button)
            self.buttons[key] = b
        gift = DockButton('gift', 'Подарочек от Артура', 'gift',
                          'Подарочек от Артура — тёплое новогоднее письмо',
                          accent='#e77d9c', parent=self)
        gift.setFixedSize(122, 82)
        gift.label_size = 11.0
        gift.move(886, 20)
        gift.clicked.connect(self._on_button)
        self.buttons['gift'] = gift
        b_music = DockButton('music', 'Музыка', 'music',
                             'Включить или выключить музыку · средняя громкость',
                             accent='#b28adf', compact=True, parent=self)
        self.buttons['treats'].label_size = 11.0
        self.buttons['tv'].label_size = 11.0
        b_music.move(1016, 42)
        b_music.clicked.connect(self._on_button)
        self.buttons['music'] = b_music
        b_update = DockButton('update', 'Обновить игру', 'update',
                              'Обновить игру — проверить новую версию и установить её',
                              accent='#e7bb69', compact=True, parent=self)
        b_update.move(1044, 42)
        b_update.clicked.connect(self._on_button)
        self.buttons['update'] = b_update
        b_gear = DockButton('settings', 'Настройки', 'gear', 'Настройки: котики, значки, забота и уют',
                            accent='#e7bb69', compact=True, parent=self)
        b_gear.move(1072, 42)
        b_gear.clicked.connect(self._on_button)
        self.buttons['settings'] = b_gear
        b_restore = DockButton('restore', 'Вернуть значки на место', 'restore',
                               'Вернуть значки рабочего стола на родные места',
                               accent='#e7b06a', compact=True, parent=self)
        b_restore.move(1100, 42)
        b_restore.clicked.connect(self._on_button)
        self.buttons['restore'] = b_restore
        b_clear_items = DockButton('clear_items', 'Убрать все предметы', 'clear',
                                   'Убрать все миски, лежанки и ТВ-кровати с рабочего стола · малышарики за ТВ-кровати вернутся',
                                   accent='#e7a98a', compact=True, parent=self)
        b_clear_items.move(1128, 42)
        b_clear_items.clicked.connect(self._on_button)
        self.buttons['clear_items'] = b_clear_items
        b_hide = DockButton('hide', 'Спрятать панель', 'hide', 'Спрятать панель в трей (котики останутся на столе)',
                            accent='#e7bb69', compact=True, parent=self)
        b_hide.move(1156, 42)
        b_hide.clicked.connect(self._on_button)
        self.buttons['hide'] = b_hide
        b_blanket = DockButton('blanket', 'Пледик', 'blanket',
                               'Накинуть пледик: перетащи его на котика или нажми и кликни по котику · '
                               'ещё раз — снять пледик',
                               accent='#d98d9a', compact=True, draggable=True, parent=self)
        b_blanket.move(1184, 42)
        b_blanket.clicked.connect(self._on_button)
        self.buttons['blanket'] = b_blanket
        b_leave = DockButton('quit', 'Закрыть', 'close',
                             'Закрыть Малышат (закрыть приложение). Отпустить котиков гулять — отдельная кнопка',
                             accent='#e7bb69', compact=True, parent=self)
        b_leave.move(1212, 42)
        b_leave.clicked.connect(self._on_button)
        self.buttons['quit'] = b_leave
        for button in self.buttons.values():
            button.drag_started.connect(self.drag_started.emit)
            button.drag_moved.connect(self.drag_moved.emit)
            button.drag_finished.connect(self.drag_finished.emit)
        self.set_active_key(None)
        self._acrylic = False
        self._theme = 'experimental'
        self.set_theme('experimental')

    def set_theme(self, theme: str) -> None:
        """Переключить оформление панели: экспериментальное стекло или классика 1.16."""
        self._theme = normalize_ui_theme(theme)
        for button in self.buttons.values():
            button.set_theme(self._theme)
        if self._theme == 'experimental':
            self._apply_panel_mask()
        else:
            self.clearMask()
        if self.isVisible():
            self._apply_acrylic()
            QTimer.singleShot(80, self._apply_acrylic)
        self.update()

    def _apply_panel_mask(self) -> None:
        """Маска по скруглённой пилюле: акрил и клики не выходят за её пределы."""
        path = QPainterPath()
        path.addRoundedRect(PANEL_RECT.adjusted(-1.0, -1.0, 1.0, 1.0), 31.0, 31.0)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def _apply_acrylic(self) -> None:
        try:
            hwnd = int(self.winId())
            if self._theme == 'experimental':
                self._acrylic = apply_acrylic(hwnd, GLASS_TINT)
            else:
                self._acrylic = False
                disable_acrylic(hwnd)  # классика 1.16 — тёплая непрозрачная панель
        except Exception:
            self._acrylic = False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Декорации Windows иногда применяются не сразу после первого показа — повторим.
        self._apply_acrylic()
        QTimer.singleShot(140, self._apply_acrylic)

    def _on_button(self, key: str) -> None:
        self.action.emit(key)

    def set_blanket_available(self, available: bool) -> None:
        """Показать/скрыть кнопку пледика при переключении экспериментального режима."""
        button = self.buttons.get('blanket')
        if button is not None:
            button.setVisible(bool(available))

    def _refresh_active(self) -> None:
        for k, b in self.buttons.items():
            b.set_active(k == self._mode_key or (k == 'music' and self._music_active))

    def set_active_key(self, key: str | None) -> None:
        self._mode_key = key
        self._refresh_active()

    def set_music_active(self, active: bool) -> None:
        self._music_active = bool(active)
        self._refresh_active()

    def set_wallet(self, value: int) -> None:
        """Обновить счётчик малышариков в кошельке на панели."""
        value = max(0, int(value))
        if value == self.wallet:
            return
        self.wallet = value
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if self._theme == 'classic':
            self._paint_classic(p)
        else:
            self._paint_experimental(p)
        p.end()

    def _paint_classic(self, p: QPainter) -> None:
        """Тёплая непрозрачная пилюля в стиле версии 1.16."""
        draw_soft_shadow(p, PANEL_RECT, 30, spread=6.5, strength=78, y_offset=4.5)
        border = QLinearGradient(0, 8, 0, 110)
        border.setColorAt(0.0, QColor('#fffefa'))
        border.setColorAt(0.55, QColor('#fff8f2'))
        border.setColorAt(1.0, QColor('#fff0e9'))
        p.setBrush(border)
        p.setPen(Qt.PenStyle.NoPen)  # без контурной рамки — только тёплая заливка и тень
        p.drawRoundedRect(PANEL_RECT, 30, 30)
        logo_rect = QRectF(30, 30, 56, 56)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 100))
        p.drawRoundedRect(logo_rect.adjusted(-2, -2, 2, 2), 18, 18)
        if not self._logo.isNull():
            p.drawPixmap(logo_rect, self._logo, QRectF(0, 0, self._logo.width(), self._logo.height()))
        tf = font(17.0, QFont.Weight.Bold)
        tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.45)
        p.setFont(tf)
        p.setPen(QColor('#4b3346'))
        p.drawText(QPointF(92, 57), 'МАЛЫШАТА')
        p.setFont(font(10.2, QFont.Weight.Medium))
        p.setPen(QColor('#a07e92'))
        p.drawText(QPointF(93, 73), 'малышата · Artisha Studio')
        self._paint_wallet(p)
        self._paint_divider(p, QColor(231, 197, 209), 210)
        draw_heart(p, QPointF(1012, 94), 10.0, QColor(255, 176, 196, 170), rotation=-8)

    def _paint_experimental(self, p: QPainter) -> None:
        """Тёмное полупрозрачное стекло в духе Artisha Connect."""
        bg = QLinearGradient(0, 8, 0, 110)
        bg.setColorAt(0.0, QColor(20, 29, 53, 224))
        bg.setColorAt(0.55, QColor(23, 28, 52, 212))
        bg.setColorAt(1.0, QColor(35, 25, 57, 204))
        p.setBrush(bg)
        p.setPen(Qt.PenStyle.NoPen)  # чистое стекло: без внешней и внутренней обводки
        p.drawRoundedRect(PANEL_RECT, 30, 30)
        logo_rect = QRectF(30, 30, 56, 56)
        p.setBrush(QColor(255, 255, 255, 28))
        p.setPen(Qt.PenStyle.NoPen)  # мягкая подложка логотипа без рамки
        p.drawRoundedRect(logo_rect.adjusted(-2, -2, 2, 2), 18, 18)
        if not self._logo.isNull():
            p.drawPixmap(logo_rect, self._logo, QRectF(0, 0, self._logo.width(), self._logo.height()))
        tf = font(17.0, QFont.Weight.Bold)
        tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.45)
        p.setFont(tf)
        p.setPen(QColor('#f4f7ff'))
        p.drawText(QPointF(92, 57), 'МАЛЫШАТА')
        p.setFont(font(10.2, QFont.Weight.Medium))
        p.setPen(QColor('#9eadd0'))
        p.drawText(QPointF(93, 73), 'малышата · Artisha Studio')
        self._paint_wallet(p)
        self._paint_divider(p, QColor(130, 160, 235), 130)
        draw_heart(p, QPointF(1012, 94), 10.0, QColor(132, 170, 255, 165), rotation=-8)

    def _paint_wallet(self, p: QPainter) -> None:
        """Заметная капсула малышариков: крупное число, подпись под ним и сияющая монетка."""
        dark = self._theme == 'experimental'
        number = str(self.wallet)
        unit = _coins_word(self.wallet)
        max_w = 132.0  # от x=92 до разделителя на x=224
        num_size, unit_size = 16, 9.5
        while True:
            nf = font(num_size, QFont.Weight.Bold, 'Georgia')
            uf = font(unit_size, QFont.Weight.DemiBold)
            nfm, ufm = QFontMetricsF(nf), QFontMetricsF(uf)
            if max(nfm.horizontalAdvance(number), ufm.horizontalAdvance(unit)) + 31.0 <= max_w or num_size <= 9:
                break
            num_size -= 1
            unit_size = max(8.0, unit_size - 0.4)
        unit_text = unit
        text_space = max_w - 30.0
        if ufm.horizontalAdvance(unit_text) > text_space:
            unit_text = ufm.elidedText(unit_text, Qt.TextElideMode.ElideRight, text_space)
        pill = QRectF(92.0, 77.0, max_w, 30.0)
        # мягкая тень под капсулой
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 80) if dark else QColor(125, 80, 38, 38))
        p.drawRoundedRect(pill.translated(0.0, 1.8), 15.0, 15.0)
        # тёплая золотистая / стеклянная заливка без рамки
        grad = QLinearGradient(0, pill.top(), 0, pill.bottom())
        if dark:
            grad.setColorAt(0.0, QColor(98, 72, 96, 225))
            grad.setColorAt(0.55, QColor(60, 48, 79, 225))
            grad.setColorAt(1.0, QColor(34, 29, 58, 228))
        else:
            grad.setColorAt(0.0, QColor(255, 253, 242, 252))
            grad.setColorAt(0.55, QColor(255, 239, 205, 252))
            grad.setColorAt(1.0, QColor(255, 214, 160, 252))
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(pill, 15.0, 15.0)
        # блик по верхнему краю капсулы
        p.setBrush(QColor(255, 255, 255, 34 if dark else 115))
        p.drawRoundedRect(QRectF(pill.left() + 9.0, pill.top() + 2.2, pill.width() - 18.0, 3.0), 1.5, 1.5)
        # крупная сияющая монетка
        coin_c = QPointF(pill.left() + 13.0, pill.center().y())
        glow = QRadialGradient(coin_c.x(), coin_c.y(), 15.0)
        glow.setColorAt(0.0, QColor(255, 222, 138, 150))
        glow.setColorAt(0.55, QColor(255, 214, 120, 52))
        glow.setColorAt(1.0, QColor(255, 222, 138, 0))
        p.setBrush(glow)
        p.drawEllipse(coin_c, 15.0, 15.0)
        coin = QRadialGradient(coin_c.x() - 2.6, coin_c.y() - 2.8, 10.8)
        coin.setColorAt(0.0, QColor('#fffbe5'))
        coin.setColorAt(0.38, QColor('#ffe37c'))
        coin.setColorAt(0.78, QColor('#f2b63f'))
        coin.setColorAt(1.0, QColor('#c98620'))
        p.setBrush(coin)
        p.drawEllipse(coin_c, 9.2, 9.2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 247, 206, 175), 1.15))
        p.drawEllipse(coin_c, 6.7, 6.7)
        p.setPen(QPen(QColor(160, 104, 24, 95), 0.8))
        p.drawEllipse(coin_c, 9.2, 9.2)
        draw_sparkle(p, QPointF(coin_c.x() + 0.4, coin_c.y() + 0.4), 5.8, '#fffbe8', rotation=18)
        # число — крупно и контрастно; подпись — второй строкой, чтобы всё читалось
        text_x = pill.left() + 26.5
        num_baseline = pill.top() + 14.4
        p.setFont(nf)
        # лёгкая тень придаёт цифрам объём и помогает читаться на любом фоне
        p.setPen(QColor(255, 255, 255, 130) if dark else QColor(255, 255, 255, 160))
        p.drawText(QPointF(text_x, num_baseline + 1.0), number)
        p.setPen(QColor('#ffe7a6') if dark else QColor('#6b3e14'))
        p.drawText(QPointF(text_x, num_baseline), number)
        p.setFont(uf)
        p.setPen(QColor('#f0d29a') if dark else QColor('#94622c'))
        p.drawText(QPointF(text_x + 0.5, pill.bottom() - 4.0), unit_text)

    def _paint_divider(self, p: QPainter, color: QColor, alpha: int) -> None:
        line_grad = QLinearGradient(224, 28, 224, 90)
        line_grad.setColorAt(0.0, QColor(color.red(), color.green(), color.blue(), 0))
        line_grad.setColorAt(0.3, QColor(color.red(), color.green(), color.blue(), alpha))
        line_grad.setColorAt(0.7, QColor(color.red(), color.green(), color.blue(), alpha))
        line_grad.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
        p.setPen(QPen(line_grad, 1.6))
        p.drawLine(QPointF(224, 29), QPointF(224, 89))

    # --- перетаскивание панели
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(new_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.unsetCursor()
            self.moved.emit(self.pos())
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def place_at_bottom_center(self, available_rect, saved_pos=None) -> None:
        """Ставит панель внизу экрана или в сохранённую пользователем позицию."""
        if saved_pos is not None:
            x = int(saved_pos[0]); y = int(saved_pos[1])
            # Проверяем, что хотя бы часть панели видна на каком-то экране.
            visible = False
            for screen in __import__('PySide6.QtGui', fromlist=['QGuiApplication']).QGuiApplication.screens():
                g = screen.availableGeometry()
                if g.adjusted(-OUTER_W + 80, -OUTER_H + 80, OUTER_W - 80, OUTER_H - 80).contains(QPoint(x, y)):
                    visible = True
                    break
            if visible:
                self.move(x, y)
                return
        cx = available_rect.center().x() - OUTER_W // 2
        y = available_rect.bottom() - OUTER_H + 2
        self.move(int(cx), int(y))
