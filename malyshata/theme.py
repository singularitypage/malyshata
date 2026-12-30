from __future__ import annotations

import sys
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QLinearGradient, QPainter, QPen

# Тёплая сливочно-пудровая палитра. Все цвета — QColor, чтобы удобно смешивать.
INK = QColor("#4b3346")
INK_SOFT = QColor("#77576b")
CREAM = QColor("#fff8ef")
PAPER = QColor("#fffcf7")
BLUSH = QColor("#ff8ca8")
BLUSH_SOFT = QColor("#ffd7e2")
LAVENDER = QColor("#b8a6ee")
BUTTER = QColor("#ffd67d")
MINT = QColor("#8fd6c3")
SKY = QColor("#8fbeea")
MUTED = QColor("#9a8191")

# На Linux Windows-шрифтов нет, поэтому подставляем свободные Nunito и Caveat.
_UI_FAMILY = "Segoe UI"
_HAND_FAMILY = "Segoe Print"
_fonts_installed = False


def install_platform_fonts() -> None:
    """Зарегистрировать встроенные шрифты на не-Windows платформах."""
    global _UI_FAMILY, _HAND_FAMILY, _fonts_installed
    if sys.platform == 'win32' or _fonts_installed:
        return
    _fonts_installed = True
    try:
        from .config import asset_path
        for filename, role in (("Nunito[wght].ttf", "ui"), ("Caveat[wght].ttf", "hand")):
            path = asset_path(f"fonts/{filename}")
            if not path.is_file():
                continue
            font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id < 0:
                continue
            families = QFontDatabase.applicationFontFamilies(font_id)
            if not families:
                continue
            if role == "ui":
                _UI_FAMILY = families[0]
            else:
                _HAND_FAMILY = families[0]
    except Exception:
        pass
    font.cache_clear()
    handwritten.cache_clear()


def ui_font_family() -> str:
    return _UI_FAMILY


def handwritten_font_family() -> str:
    return _HAND_FAMILY


def localize_stylesheet(style: str) -> str:
    """Подставить доступные семейства шрифтов в QSS-строки."""
    style = style.replace("'Segoe UI'", f"'{_UI_FAMILY}'").replace('"Segoe UI"', f'"{_UI_FAMILY}"')
    style = style.replace("'Segoe Print'", f"'{_HAND_FAMILY}'").replace('"Segoe Print"', f'"{_HAND_FAMILY}"')
    return style


def color(value: str | QColor, alpha: int | None = None) -> QColor:
    c = QColor(value) if isinstance(value, str) else QColor(value)
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def lighten(c: QColor, amount: int = 120) -> QColor:
    return c.lighter(amount)


def darken(c: QColor, amount: int = 120) -> QColor:
    return c.darker(amount)


@lru_cache(maxsize=256)
def font(size: float, weight: int | QFont.Weight = QFont.Weight.Normal,
         family: str | None = None, italic: bool = False) -> QFont:
    f = QFont(family or _UI_FAMILY)
    f.setPixelSize(max(1, round(size)))
    f.setWeight(QFont.Weight(weight))
    f.setItalic(italic)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


@lru_cache(maxsize=64)
def handwritten(size: float) -> QFont:
    families = set(QFontDatabase.families())
    for name in (_HAND_FAMILY, "Segoe Print", "Comic Sans MS", "Comfortaa", _UI_FAMILY):
        if name in families:
            return font(size, QFont.Weight.DemiBold, name)
    return font(size, QFont.Weight.DemiBold)


def rounded_path(rect: QRectF, radius: float):
    from PySide6.QtGui import QPainterPath
    path = QPainterPath()
    r = min(radius, rect.width() / 2, rect.height() / 2)
    path.addRoundedRect(rect, r, r)
    return path


def draw_soft_shadow(painter: QPainter, rect: QRectF, radius: float,
                     spread: float = 16, strength: int = 42, y_offset: float = 9):
    """Мягкая «пушистая» тень из нескольких полупрозрачных слоёв."""
    painter.save()
    painter.setPen(QPen(QColor(70, 40, 64, 0)))
    steps = 7
    for i in range(steps, 0, -1):
        grow = spread * i / steps
        a = int(strength * (1 - i / (steps + 1)) ** 2 * 0.72)
        painter.setBrush(QColor(74, 47, 68, a))
        r = rect.adjusted(-grow, -grow + y_offset, grow, grow + y_offset)
        painter.drawRoundedRect(r, radius + grow, radius + grow)
    painter.restore()


def draw_heart(painter: QPainter, center: QPointF, size: float,
               fill: QColor | str = BLUSH, outline: QColor | str | None = None,
               outline_width: float = 0.0, rotation: float = 0.0):
    from PySide6.QtGui import QPainterPath
    p = painter
    p.save()
    p.translate(center)
    p.rotate(rotation)
    s = size / 2.0
    path = QPainterPath()
    path.moveTo(0, s * 0.95)
    path.cubicTo(-s * 1.55, -s * 0.05, -s * 0.95, -s * 1.30, 0, -s * 0.40)
    path.cubicTo(s * 0.95, -s * 1.30, s * 1.55, -s * 0.05, 0, s * 0.95)
    path.closeSubpath()
    p.setBrush(QColor(fill))
    if outline is not None and outline_width > 0:
        pen = QPen(QColor(outline), outline_width)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
    else:
        p.setPen(QPen(QColor(0, 0, 0, 0)))
    p.drawPath(path)
    p.restore()


def draw_sparkle(painter: QPainter, center: QPointF, size: float,
                 fill: QColor | str = BUTTER, rotation: float = 0.0):
    from PySide6.QtGui import QPainterPath
    p = painter
    p.save()
    p.translate(center)
    p.rotate(rotation)
    s = size / 2.0
    path = QPainterPath()
    path.moveTo(0, -s)
    path.cubicTo(s * 0.14, -s * 0.18, s * 0.18, -s * 0.14, s, 0)
    path.cubicTo(s * 0.18, s * 0.14, s * 0.14, s * 0.18, 0, s)
    path.cubicTo(-s * 0.14, s * 0.18, -s * 0.18, s * 0.14, -s, 0)
    path.cubicTo(-s * 0.18, -s * 0.14, -s * 0.14, -s * 0.18, 0, -s)
    path.closeSubpath()
    p.setPen(QPen(QColor(0, 0, 0, 0)))
    p.setBrush(QColor(fill))
    p.drawPath(path)
    p.restore()


def draw_star_path(cx: float, cy: float, r: float) -> 'QPainterPath':
    import math
    from PySide6.QtGui import QPainterPath
    path = QPainterPath()
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.46
        a = -math.pi / 2 + i * math.pi / 5
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    path.closeSubpath()
    return path
