"""Романтическая открытка: поляроид с фото, рукописной подписью и крестиком."""
from __future__ import annotations

import math
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImageReader, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)

from .theme import (BLUSH, INK, INK_SOFT, draw_heart, draw_soft_shadow, draw_sparkle, font,
                    handwritten)

CARD_DESIGN_W = 420.0
CARD_DESIGN_H = 552.0
PHOTO_RECT = QRectF(24.0, 24.0, 372.0, 350.0)
CLOSE_CENTER = QPointF(384.0, 38.0)
CLOSE_RADIUS = 18.5
CLOSE_HIT_RADIUS = 26.0


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def close_button_hit(card, point: QPointF) -> bool:
    """Попадание в крестик (в координатах оверлея)."""
    if card is None or card.phase != 'settled' or card.w <= 0 or card.h <= 0:
        return False
    nx = (point.x() - card.x) * CARD_DESIGN_W / card.w
    ny = (point.y() - card.y) * CARD_DESIGN_H / card.h
    return math.hypot(nx - CLOSE_CENTER.x(), ny - CLOSE_CENTER.y()) <= CLOSE_HIT_RADIUS


def card_contains(card, point: QPointF) -> bool:
    if card is None or card.phase in ('fetch', 'straining'):
        return False
    return card.rect().adjusted(-4, -4, 4, 4).contains(point)


@lru_cache(maxsize=64)
def _caption_layout(text: str) -> tuple[QFont, tuple[str, ...], float]:
    best: tuple[QFont, list[str]] | None = None
    for size in (23.0, 21.5, 20.5, 19.5, 18.5):
        f = handwritten(size)
        fm = QFontMetricsF(f)
        lines = _wrap_lines(text, fm, 330.0)
        best = (f, lines)
        if len(lines) <= 3:
            break
    assert best is not None
    f, lines = best
    fm = QFontMetricsF(f)
    return f, tuple(lines), fm.height() + 1.5


def _wrap_lines(text: str, fm: QFontMetricsF, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ''
    for word in text.split():
        trial = word if not current else current + ' ' + word
        if fm.horizontalAdvance(trial) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or ['']


def prepare_photo_cover(path: str | None, *, width: int = 372, height: int = 350, dpr: float = 2.0) -> QPixmap | None:
    """Загружает фото с учётом EXIF-поворота и обрезает по центру (чуть выше середины)."""
    if not path:
        return None
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return None
    try:
        from PIL import Image, ImageOps  # Pillow умеет больше форматов и EXIF
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert('RGB')
            tw, th = int(width * dpr), int(height * dpr)
            image = im.copy()  # fallback below handles resampling
            # Кадрируем исходник с приоритетом области лица/верхней части.
            sw, sh = image.size
            scale = max(tw / sw, th / sh)
            nw, nh = max(tw, int(round(sw * scale))), max(th, int(round(sh * scale)))
            image = image.resize((nw, nh), Image.Resampling.LANCZOS)
            left = (nw - tw) // 2
            top = int((nh - th) * 0.28)
            image = image.crop((left, top, left + tw, top + th))
            data = image.convert('RGBA').tobytes('raw', 'RGBA')
            from PySide6.QtGui import QImage
            qimg = QImage(data, tw, th, tw * 4, QImage.Format.Format_RGBA8888).copy()
            return QPixmap.fromImage(qimg)
    except Exception:
        # Резервный путь без Pillow.
        tw, th = int(width * dpr), int(height * dpr)
        scaled = QPixmap.fromImage(image).scaled(tw, th, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                               Qt.TransformationMode.SmoothTransformation)
        left = max(0, (scaled.width() - tw) // 2)
        top = int(max(0, scaled.height() - th) * 0.28)
        return scaled.copy(left, top, tw, th)


def _paint_photo_fallback(p: QPainter) -> None:
    grad = QLinearGradient(0, PHOTO_RECT.top(), 0, PHOTO_RECT.bottom())
    grad.setColorAt(0.0, QColor('#ffd9df'))
    grad.setColorAt(0.5, QColor('#f1c5da'))
    grad.setColorAt(1.0, QColor('#cfc3ed'))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRect(PHOTO_RECT)
    # боке
    for x, y, r, a in ((82, 92, 44, 38), (307, 80, 55, 42), (280, 290, 34, 25), (110, 285, 28, 28)):
        p.setBrush(QColor(255, 248, 240, a))
        p.drawEllipse(QPointF(x, y), r, r)
    draw_heart(p, QPointF(186, 180), 112, '#fff4ee', '#e8b1c2', 3.5)
    p.setFont(handwritten(24))
    p.setPen(QColor('#855c71'))
    p.drawText(PHOTO_RECT.adjusted(30, 0, -30, -40), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
               "Твоё фото — в настройках ♥")


def _paint_background(p: QPainter) -> None:
    rect = QRectF(0, 0, CARD_DESIGN_W, CARD_DESIGN_H)
    draw_soft_shadow(p, rect, 28, spread=24, strength=94, y_offset=15)
    grad = QLinearGradient(0, 0, 0, CARD_DESIGN_H)
    grad.setColorAt(0.0, QColor('#fffdf8'))
    grad.setColorAt(0.6, QColor('#fff8f0'))
    grad.setColorAt(1.0, QColor('#fff3eb'))
    p.setBrush(grad)
    p.setPen(_pen(QColor('#dcb6c7'), 2.2))
    p.drawRoundedRect(rect, 28, 28)
    # внутренняя рамочка
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor('#f0d9d9'), 1.3))
    p.drawRoundedRect(rect.adjusted(9, 9, -9, -9), 21, 21)
    # едва заметные точки-крапинки
    p.setPen(Qt.PenStyle.NoPen)
    seed_points = ((30, 380, 3, 28), (389, 400, 2.4, 22), (32, 538, 2.8, 24), (391, 531, 3.2, 25),
                   (205, 543, 2.0, 28), (55, 368, 2.0, 22), (372, 369, 2.2, 25))
    for x, y, r, a in seed_points:
        p.setBrush(QColor(206, 146, 171, a))
        p.drawEllipse(QPointF(x, y), r, r)


def _paint_photo(p: QPainter, photo: QPixmap | None) -> None:
    # белая рамка поляроида
    p.setBrush(QColor('#fffcf7'))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(PHOTO_RECT.adjusted(-4.5, -4.5, 4.5, 4.5), 25, 25)
    clip = QPainterPath()
    clip.addRoundedRect(PHOTO_RECT, 21, 21)
    p.save()
    p.setClipPath(clip)
    if photo is not None and not photo.isNull():
        p.drawPixmap(PHOTO_RECT, photo, QRectF(0, 0, photo.width(), photo.height()))
    else:
        _paint_photo_fallback(p)
    # мягкое затемнение снизу, чтобы плашка читалась
    grad = QLinearGradient(0, PHOTO_RECT.bottom() - 72, 0, PHOTO_RECT.bottom())
    grad.setColorAt(0.0, QColor(49, 26, 43, 0))
    grad.setColorAt(1.0, QColor(49, 26, 43, 110))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawRect(QRectF(PHOTO_RECT.left(), PHOTO_RECT.bottom() - 72, PHOTO_RECT.width(), 72))
    # маленькая плашка «для тебя»
    pill = QRectF(PHOTO_RECT.left() + 14, PHOTO_RECT.bottom() - 43, 99, 28)
    p.setBrush(QColor(255, 250, 242, 230))
    p.setPen(_pen(QColor(255, 255, 255, 145), 1.4))
    p.drawRoundedRect(pill, 14, 14)
    draw_heart(p, QPointF(pill.left() + 17, pill.center().y() + 0.6), 11, '#ff91ab')
    p.setFont(handwritten(14.3))
    p.setPen(QColor('#573b50'))
    p.drawText(QRectF(pill.left() + 29, pill.top() - 1, pill.width() - 32, pill.height() + 2),
               Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "для тебя")
    p.restore()
    # тонкая рамка фотографии
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor('#eccbd5'), 1.7))
    p.drawRoundedRect(PHOTO_RECT, 21, 21)

    # декоративный скотч сверху
    p.save()
    p.translate(210, 17)
    p.rotate(-2.4)
    tape = QRectF(-51, -12, 102, 25)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 207, 189, 195))
    p.drawRoundedRect(tape, 3.5, 3.5)
    p.setBrush(QColor(255, 255, 255, 55))
    for x in range(-40, 42, 16):
        stripe = QPainterPath()
        stripe.moveTo(x, 10)
        stripe.lineTo(x + 8, -10)
        stripe.lineTo(x + 13, -10)
        stripe.lineTo(x + 5, 10)
        stripe.closeSubpath()
        p.drawPath(stripe)
    p.setBrush(QColor(255, 248, 239, 190))
    for cx in (-30, 0, 30):
        draw_heart(p, QPointF(cx, -0.3), 6.5, QColor(255, 250, 242, 215))
    p.restore()

    # наклейка-сердечко на уголке фото
    p.save()
    p.translate(375, 354)
    p.rotate(7)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(75, 49, 68, 34))
    p.drawEllipse(QPointF(2, 4), 22, 22)
    p.setBrush(QColor('#fffbf5'))
    p.setPen(_pen(QColor('#e5bdcb'), 2.0))
    p.drawEllipse(QPointF(0, 0), 20.5, 20.5)
    draw_heart(p, QPointF(0, 0.4), 24, '#ff91ad' , '#d66e89', 1.8)
    draw_sparkle(p, QPointF(14, -15), 7, '#ffe18a', 15)
    p.restore()


def _paint_caption(p: QPainter, quote: str) -> None:
    f, lines, line_h = _caption_layout(quote)
    fm = QFontMetricsF(f)
    # большой полупрозрачный знак кавычки слева
    p.save()
    p.setFont(font(58, QFont.Weight.Bold, 'Georgia', italic=True))
    p.setPen(QColor(255, 174, 195, 117))
    p.drawText(QPointF(34, 447), "“")
    p.restore()
    total_h = line_h * len(lines)
    top = 400.0 + (101.0 - total_h) / 2.0
    p.setFont(f)
    p.setPen(QColor('#4b3346'))
    for i, line in enumerate(lines):
        tw = fm.horizontalAdvance(line)
        baseline = top + fm.ascent() + i * line_h
        p.drawText(QPointF((CARD_DESIGN_W - tw) / 2.0 + 3.0, baseline), line)
    # подпись
    sign = "твои малышата"
    sf = handwritten(15.5)
    sfm = QFontMetricsF(sf)
    sw = sfm.horizontalAdvance(sign)
    # Сердечки рисуются только по сторонам подписи и с заметным зазором: раньше правое
    # сердечко стояло ровно на последних буквах и «слипалось» с текстом.
    left_size, right_size = 10.5, 8.0
    left_gap, right_gap = 12.0, 10.5
    left_half, right_half = left_size * 0.775, right_size * 0.775
    total = left_half * 2.0 + left_gap + sw + right_gap + right_half * 2.0
    sx = (CARD_DESIGN_W - total) / 2.0
    sy = 526.0
    left_cx = sx + left_half
    text_x = left_cx + left_half + left_gap
    right_cx = text_x + sw + right_gap + right_half
    p.setFont(sf)
    p.setPen(QColor('#8f6a81'))
    p.drawText(QPointF(text_x, sy), sign)
    draw_heart(p, QPointF(left_cx, sy - 4.0), left_size, '#ff9ab4', rotation=-10)
    draw_heart(p, QPointF(right_cx, sy - 3.5), right_size, '#ffbfd0', rotation=9)


def _paint_close(p: QPainter, hover: bool, t: float) -> None:
    cx, cy, r = CLOSE_CENTER.x(), CLOSE_CENTER.y(), CLOSE_RADIUS
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for rr, a in ((r + 6, 18), (r + 3, 28)):
        p.setBrush(QColor(63, 38, 57, a))
        p.drawEllipse(QPointF(cx + 1.0, cy + 3.0), rr, rr)
    if hover:
        p.setBrush(QColor('#ff8fa9'))
        p.setPen(_pen(QColor('#d26985'), 2.2))
    else:
        p.setBrush(QColor(255, 252, 247, 246))
        p.setPen(_pen(QColor('#e2b9ca'), 2.2))
    p.drawEllipse(QPointF(cx, cy), r, r)
    ink = QColor('#ffffff') if hover else INK
    p.setPen(_pen(ink, 3.15))
    k = 5.2
    p.drawLine(QPointF(cx - k, cy - k), QPointF(cx + k, cy + k))
    p.drawLine(QPointF(cx + k, cy - k), QPointF(cx - k, cy + k))
    p.restore()


def paint_card(p: QPainter, card, photo: QPixmap | None, t: float) -> None:
    """Рисует открытку. card.w/h — итоговый размер (может быть чуть меньше 420×552)."""
    if card.phase in ('fetch', 'straining'):
        # Фото ещё не вытянуто: сначала виден только котик с верёвочкой.
        return
    quote = ''
    try:
        from .world import ROMANTIC_QUOTES
        quote = ROMANTIC_QUOTES[card.quote_idx]
    except Exception:
        quote = ''

    alpha = 1.0
    rot = 0.0
    scale_x = 1.0
    scale_y = 1.0
    dy = 0.0
    if card.phase == 'pulling':
        rot = math.sin(card.state_t * 4.3 + card.side * 1.7) * 1.25
        dy = math.sin(card.state_t * 8.6) * 1.5
    elif card.phase == 'settled':
        u = max(0.0, t - card.settle_t)
        e = math.exp(-4.2 * u)
        rot = math.sin(u * 12.5) * 1.45 * e
        scale_x = 1.0 + 0.018 * math.cos(u * 13.0) * e
        scale_y = 1.0 - 0.022 * math.cos(u * 13.0) * e
        dy = 5.5 * math.sin(u * 12.5) * e
    elif card.phase == 'closing':
        u = max(0.0, min(1.0, card.closing_t / 0.24))
        alpha = 1.0 - u * u
        scale_x = 1.0 - 0.06 * u
        scale_y = 1.0 - 0.06 * u
        rot = -2.8 * u
    if card.flip_t > 0:
        prog = 1.0 - card.flip_t / 0.42
        scale_x *= 1.0 - 0.065 * math.sin(math.pi * max(0.0, min(1.0, prog)))

    p.save()
    if alpha < 1.0:
        p.setOpacity(max(0.0, alpha))
    p.translate(card.x + card.w / 2.0, card.y + card.h / 2.0 + dy)
    p.rotate(rot)
    p.scale((card.w / CARD_DESIGN_W) * scale_x, (card.h / CARD_DESIGN_H) * scale_y)
    p.translate(-CARD_DESIGN_W / 2.0, -CARD_DESIGN_H / 2.0)
    _paint_background(p)
    _paint_photo(p, photo)
    _paint_caption(p, quote)
    _paint_close(p, bool(getattr(card, 'hover_close', False)), t)
    p.restore()
