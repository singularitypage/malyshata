"""Нижняя панель управления малышатами: тёплая пилюля с кнопками-иконками."""
from __future__ import annotations

import os

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QWidget

from .config import asset_path
from .theme import INK, INK_SOFT, draw_heart, draw_soft_shadow, draw_sparkle, font, handwritten
from .ui_icons import paint_ui_icon
from .win_effects import apply_acrylic

OUTER_W = 1165
OUTER_H = 124
PANEL_RECT = QRectF(18, 8, 1129, 102)
# Тёплый полупрозрачный акрил: сквозь него видно размытые обои и окна рабочего стола.
ACRYLIC_TINT = (252, 242, 248, 150)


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


class DockButton(QWidget):
    clicked = Signal(str)

    def __init__(self, key: str, label: str, icon: str, tooltip: str, *,
                 accent: str = '#ff8fa9', compact: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.key = key
        self.label = label
        self.icon_name = icon
        self.accent = accent
        self.compact = compact
        self.active = False
        self._hover = False
        self._pressed = False
        self.label_size = 12.2
        self._lift = 0.0
        self.setToolTip(tooltip)
        self.setAccessibleName(label or tooltip)
        self.setAccessibleDescription(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        if compact:
            self.setFixedSize(30, 36)
        else:
            self.setFixedSize(62, 82)

    def set_active(self, active: bool) -> None:
        if self.active != active:
            self.active = bool(active)
            self.update()

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._pressed:
            self._pressed = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit(self.key)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        ac = QColor(self.accent)
        if self.compact:
            center = QPointF(self.width() / 2.0, self.height() / 2.0)
            if self._hover or self._pressed:
                p.setPen(_pen(QColor('#f1d4dd'), 1.4))
                p.setBrush(QColor(255, 246, 241, 235) if not self._pressed else QColor(255, 235, 231, 245))
                p.drawEllipse(center, 15.1, 15.1)
            paint_ui_icon(p, self.icon_name, center.x(), center.y(), 22.0, accent=self.accent, active=self.active)
            p.end()
            return

        draw_rect = QRectF(3.0, 2.0 + (1.0 if self._pressed else 0.0), self.width() - 6.0, self.height() - 5.0)
        if self.active:
            fill = QColor(ac.red(), ac.green(), ac.blue(), 35)
            p.setBrush(fill)
            p.setPen(_pen(QColor(ac.red(), ac.green(), ac.blue(), 185), 1.8))
            p.drawRoundedRect(draw_rect, 19, 19)
        elif self._hover or self._pressed:
            p.setPen(_pen(QColor('#f4d6dd'), 1.6))
            p.setBrush(QColor(255, 247, 242, 240) if not self._pressed else QColor(255, 235, 232, 245))
            p.drawRoundedRect(draw_rect.adjusted(0, 0, 0, -1), 19, 19)
        # маленькая цветная подушечка под иконкой
        cx = self.width() / 2.0
        icon_cy = 28.0 - (1.5 if self._hover and not self._pressed else 0.0)
        if self.active:
            p.setBrush(QColor(255, 255, 255, 160))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, icon_cy + 0.5), 23.0, 22.0)
        paint_ui_icon(p, self.icon_name, cx, icon_cy, 35.0, accent=self.accent, active=self.active)
        # подпись
        lf = font(self.label_size, QFont.Weight.DemiBold if self.active else QFont.Weight.Medium)
        p.setFont(lf)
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
            ('food', 'Корм', 'food', 'Покормить: поставить миску с кормом', '#ff93ad'),
            ('treats', 'Вкусняшки', 'treats', 'Угостить вкусняшками: насыпать лакомство', '#f0ad46'),
            ('water', 'Вода', 'water', 'Поставить водичку', '#76bfe8'),
            ('rod', 'Удочка', 'rod', 'Удочка с рыбкой: котики будут за ней бегать', '#ffa283'),
            ('call', 'Позвать', 'call', 'Позвать всех котиков к курсору', '#f3b553'),
            ('photo', 'Сюрприз', 'photo', 'Романтическая открытка с тёплыми словами', '#bb9bea'),
            ('bed', 'Лежанка', 'bed', 'Постелить лежанку: кликни по котику или по свободному месту', '#e79ab5'),
            ('tv', 'Телевизор', 'tv', 'Телевизор с кроватью за 150 малышариков · кликни по котику, чтобы поставить кроватку под него', '#8fa8e7'),
            ('release', 'Отпустить', 'leave',
             'Отпустить всех котиков гулять за край экрана · вернуть — кнопка «Позвать»', '#e7b06a'),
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
        gift.move(821, 20)
        gift.clicked.connect(self._on_button)
        self.buttons['gift'] = gift
        b_music = DockButton('music', 'Музыка', 'music',
                             'Включить или выключить музыку · средняя громкость',
                             accent='#b28adf', compact=True, parent=self)
        self.buttons['treats'].label_size = 11.0
        self.buttons['tv'].label_size = 11.0
        b_music.move(951, 42)
        b_music.clicked.connect(self._on_button)
        self.buttons['music'] = b_music
        b_update = DockButton('update', 'Обновить игру', 'update',
                              'Обновить игру — проверить новую версию и установить её',
                              accent='#e7bb69', compact=True, parent=self)
        b_update.move(983, 42)
        b_update.clicked.connect(self._on_button)
        self.buttons['update'] = b_update
        b_gear = DockButton('settings', 'Настройки', 'gear', 'Настройки: котики, значки, забота и уют',
                            accent='#e7bb69', compact=True, parent=self)
        b_gear.move(1015, 42)
        b_gear.clicked.connect(self._on_button)
        self.buttons['settings'] = b_gear
        b_restore = DockButton('restore', 'Вернуть значки на место', 'restore',
                               'Вернуть значки рабочего стола на родные места',
                               accent='#e7b06a', compact=True, parent=self)
        b_restore.move(1047, 42)
        b_restore.clicked.connect(self._on_button)
        self.buttons['restore'] = b_restore
        b_hide = DockButton('hide', 'Спрятать панель', 'hide', 'Спрятать панель в трей (котики останутся на столе)',
                            accent='#e7bb69', compact=True, parent=self)
        b_hide.move(1079, 42)
        b_hide.clicked.connect(self._on_button)
        self.buttons['hide'] = b_hide
        b_leave = DockButton('quit', 'Закрыть', 'close',
                             'Закрыть Малышат (закрыть приложение). Отпустить котиков гулять — отдельная кнопка',
                             accent='#e7bb69', compact=True, parent=self)
        b_leave.move(1111, 42)
        b_leave.clicked.connect(self._on_button)
        self.buttons['quit'] = b_leave
        self.set_active_key(None)
        self._acrylic = False
        self._apply_panel_mask()

    def _apply_panel_mask(self) -> None:
        """Маска по скруглённой пилюле: акрил и клики не выходят за её пределы."""
        path = QPainterPath()
        path.addRoundedRect(PANEL_RECT.adjusted(-1.0, -1.0, 1.0, 1.0), 31.0, 31.0)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def _apply_acrylic(self) -> None:
        try:
            self._acrylic = apply_acrylic(int(self.winId()), ACRYLIC_TINT)
        except Exception:
            self._acrylic = False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Декорации Windows иногда применяются не сразу после первого показа — повторим.
        self._apply_acrylic()
        QTimer.singleShot(140, self._apply_acrylic)

    def _on_button(self, key: str) -> None:
        self.action.emit(key)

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
        # Полупрозрачное «стекло»: под ним Windows размывает обои и окна (acrylic).
        border = QLinearGradient(0, 8, 0, 110)
        border.setColorAt(0.0, QColor(255, 250, 245, 208))
        border.setColorAt(0.55, QColor(251, 241, 243, 186))
        border.setColorAt(1.0, QColor(238, 233, 250, 170))
        p.setBrush(border)
        p.setPen(_pen(QColor(255, 255, 255, 236), 1.7))
        p.drawRoundedRect(PANEL_RECT, 30, 30)
        # светлая внутренняя линия и мягкий блик сверху
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(QColor(255, 255, 255, 128), 1.1))
        p.drawRoundedRect(PANEL_RECT.adjusted(4.5, 4.5, -4.5, -4.5), 25.5, 25.5)

        # логотип
        logo_rect = QRectF(34, 32, 50, 50)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 152))
        p.drawRoundedRect(logo_rect.adjusted(-3, -3, 3, 3), 17, 17)
        if not self._logo.isNull():
            p.drawPixmap(logo_rect, self._logo, QRectF(0, 0, self._logo.width(), self._logo.height()))
        # название
        tf = font(17.0, QFont.Weight.Bold)
        tf.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.45)
        p.setFont(tf)
        p.setPen(QColor('#4b3346'))
        p.drawText(QPointF(92, 57), 'МАЛЫШАТА')
        p.setFont(font(10.2, QFont.Weight.Medium))
        p.setPen(QColor('#a07e92'))
        p.drawText(QPointF(93, 73), 'малышата · Artisha Studio')
        # Кошелёк малышариков — всегда виден под названием.
        wf = font(10.2, QFont.Weight.DemiBold)
        wm = QFontMetricsF(wf)
        coins = f'{self.wallet} {_coins_word(self.wallet)}'
        pill = QRectF(92.0, 80.0, 25.0 + wm.horizontalAdvance(coins) + 8.0, 18.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(120, 77, 39, 26))
        p.drawRoundedRect(pill.translated(0.0, 1.4), 9.0, 9.0)
        p.setBrush(QColor(255, 247, 230, 224))
        p.setPen(_pen(QColor(214, 176, 128, 190), 1.3))
        p.drawRoundedRect(pill, 9.0, 9.0)
        coin_c = QPointF(pill.left() + 11.0, pill.center().y())
        p.setPen(_pen(QColor('#c48b2e'), 1.2))
        p.setBrush(QColor('#ffd46e'))
        p.drawEllipse(coin_c, 6.1, 6.1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#fff3bd'))
        p.drawEllipse(QPointF(coin_c.x() - 1.7, coin_c.y() - 1.9), 2.4, 2.4)
        p.setFont(wf)
        p.setPen(QColor('#7c5730'))
        p.drawText(pill.adjusted(20.0, 0.2, -5.0, 0.0),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, coins)
        # разделитель (с запасом под название, подпись студии и кошелёк)
        line_grad = QLinearGradient(224, 28, 224, 90)
        line_grad.setColorAt(0.0, QColor(231, 197, 209, 0))
        line_grad.setColorAt(0.3, QColor(231, 197, 209, 210))
        line_grad.setColorAt(0.7, QColor(231, 197, 209, 210))
        line_grad.setColorAt(1.0, QColor(231, 197, 209, 0))
        p.setPen(QPen(line_grad, 1.6))
        p.drawLine(QPointF(224, 29), QPointF(224, 89))
        # декоративное сердечко на бортике (справа под кнопками)
        draw_heart(p, QPointF(947, 94), 10.0, QColor(255, 176, 196, 170), rotation=-8)
        p.end()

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
