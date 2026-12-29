from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from .theme import INK, INK_SOFT, draw_heart, draw_sparkle, font

# Постоянная кнопка «+» рядом с миской — единственный способ досыпать корм.
BOWL_PLUS_DX = 37.0
BOWL_PLUS_DY = -52.0
BOWL_PLUS_R = 13.5


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def paint_bowl(p: QPainter, bowl, t: float) -> None:
    """Миска с кормом или водичкой; bowl.x/bowl.y — точка на «полу» под миской."""
    amount = _clamp(float(bowl.amount))
    pop = _clamp(float(getattr(bowl, 'pop', 0.0)))
    is_food = bowl.kind == 'food'
    is_treat = bowl.kind == 'treat'
    if is_treat:
        accent, accent_dark, inner_color = QColor('#ffca72'), QColor('#d8933e'), QColor('#f7e2b3')
    elif is_food:
        accent, accent_dark, inner_color = QColor('#ff9db6'), QColor('#d96f8b'), QColor('#ead6c7')
    else:
        accent, accent_dark, inner_color = QColor('#84c4ea'), QColor('#579fcb'), QColor('#b8e4f6')

    # Мягкая тень на «полу» (не прыгает вместе с анимацией появления)
    p.save()
    p.setPen(QPen(Qt.PenStyle.NoPen))
    for rx, ry, a in ((55, 14, 18), (44, 10, 32), (34, 7, 40)):
        p.setBrush(QColor(57, 33, 53, a))
        p.drawEllipse(QRectF(bowl.x - rx, bowl.y - ry + 2, rx * 2, ry * 2))
    p.restore()

    scale = 1.0 + 0.11 * math.sin(pop * math.pi) + 0.025 * pop
    p.save()
    p.translate(bowl.x, bowl.y - 10.0 * pop)
    p.scale(scale, scale)

    cy = -24.0
    # Тело миски
    body = QPainterPath()
    body.moveTo(-41, cy)
    body.cubicTo(-41, -10, -31, 3, -19, 4)
    body.lineTo(19, 4)
    body.cubicTo(31, 3, 41, -10, 41, cy)
    body.closeSubpath()
    grad = QLinearGradient(0, -24, 0, 6)
    grad.setColorAt(0.0, QColor('#fffdf9'))
    grad.setColorAt(0.55, QColor('#fff5ef'))
    grad.setColorAt(1.0, QColor('#ecdbe3'))
    p.setBrush(grad)
    p.setPen(_pen(INK, 3.0))
    p.drawPath(body)

    # Цветная полоса и лапка на боку
    p.save()
    p.setClipPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 185))
    p.drawRect(QRectF(-44, -21, 88, 7))
    p.setBrush(QColor(255, 255, 255, 70))
    p.drawRect(QRectF(-44, -21, 88, 2.2))
    p.restore()

    # Лапка
    paw = accent_dark
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(paw.red(), paw.green(), paw.blue(), 170))
    p.drawEllipse(QRectF(-6.5, -7.0, 13.0, 11.0))
    for dx, dy, rx, ry in ((-9.2, -8.2, 3.2, 4.0), (-2.8, -11.2, 3.2, 4.2), (3.0, -11.0, 3.2, 4.2), (8.6, -7.8, 3.1, 3.8)):
        p.drawEllipse(QRectF(dx - rx, dy - ry, rx * 2, ry * 2))

    # Блик на боку
    p.setBrush(Qt.BrushStyle.NoBrush)
    highlight = QPainterPath()
    highlight.moveTo(-32, -11)
    highlight.cubicTo(-31, -4, -26, 0, -20, 1)
    p.setPen(_pen(QColor(255, 255, 255, 180), 2.1))
    p.drawPath(highlight)

    # Ободок миски
    rim_rect = QRectF(-42, cy - 13.0, 84, 26.5)
    p.setBrush(QColor('#fffdfa'))
    p.setPen(_pen(INK, 3.0))
    p.drawEllipse(rim_rect)
    inner_rect = QRectF(-35.0, cy - 9.0, 70.0, 18.0)
    p.setBrush(QColor('#e9dee5'))
    p.setPen(_pen(INK, 2.2))
    p.drawEllipse(inner_rect)

    # Содержимое
    if is_food:
        if amount > 0.015:
            half = 13.0 + 16.0 * amount
            h = 4.0 + 10.5 * amount
            mound = QPainterPath()
            mound.moveTo(-half, cy - 0.5)
            mound.cubicTo(-half * 0.72, cy - h - 1.2, half * 0.70, cy - h - 1.2, half, cy - 0.5)
            mound.cubicTo(half * 0.72, cy + 7.5, -half * 0.72, cy + 7.5, -half, cy - 0.5)
            mound.closeSubpath()
            fgrad = QLinearGradient(0, cy - h, 0, cy + 7)
            fgrad.setColorAt(0.0, QColor('#d7a36d'))
            fgrad.setColorAt(0.55, QColor('#ba7f4b'))
            fgrad.setColorAt(1.0, QColor('#966137'))
            p.setBrush(fgrad)
            p.setPen(_pen(INK, 2.4))
            p.drawPath(mound)
            kibbles = (
                (-20, -2.8, '#e1b282', -18), (-8, -7.0, '#d59a63', 14), (4, -9.1, '#e8be8f', -9),
                (15, -6.2, '#c88b55', 21), (-15, -5.3, '#c98d5c', 35), (23, -2.4, '#e2b684', -25),
                (-1, -4.3, '#b27445', 8), (10, -2.6, '#dcaa77', -30), (-10, -1.2, '#eed0a8', 16),
                (19, 0.0, '#b67b49', 8), (1, 0.3, '#c58a56', -12), (-23, 0.0, '#b77d4c', 14),
            )
            n = max(1, min(len(kibbles), int(round(amount * 14))))
            for i in range(n):
                kx, ky, kc, kr = kibbles[i]
                y = cy + ky * (0.55 + 0.45 * amount) - 1.3
                x = kx * (0.72 + 0.28 * amount)
                p.save()
                p.translate(x, y)
                p.rotate(kr)
                p.setBrush(QColor(kc))
                p.setPen(_pen(QColor(78, 48, 35, 210), 1.4))
                p.drawRoundedRect(QRectF(-4.2, -2.9, 8.4, 5.8), 2.5, 2.5)
                p.setBrush(QColor(255, 255, 255, 70))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QRectF(-2.6, -2.0, 2.8, 1.5))
                p.restore()
        else:
            p.setBrush(QColor('#e2d5da'))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-17, cy - 3.2, 34, 6.5))
            draw_heart(p, QPointF(0, cy + 0.5), 7.5, QColor('#e6b7c6'))
    elif is_treat:
        # Вкусняшки: золотистое печенье с шоколадными капельками.
        if amount > 0.015:
            treats = ((-23, -2.0, 5.6, -14), (-10, -7.0, 6.4, 8), (4, -7.0, 5.9, -5), (18, -3.0, 5.7, 13),
                      (-16, 1.0, 4.9, 4), (-1, -1.0, 5.3, -9), (12, 1.0, 5.0, 7), (25, 0.5, 4.4, -4))
            n = max(1, min(len(treats), int(round(amount * 8))))
            for tx, ty, rr, rot in treats[:n]:
                p.save()
                p.translate(tx, cy + ty - 1.5)
                p.rotate(rot)
                p.setBrush(QColor('#ffd489'))
                p.setPen(_pen(INK, 2.0))
                p.drawEllipse(QRectF(-rr, -rr * 0.72, rr * 2.0, rr * 1.44))
                p.setBrush(QColor(255, 255, 255, 95))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QRectF(-rr * 0.58, -rr * 0.52, rr * 0.85, rr * 0.40))
                p.setBrush(QColor('#b97855'))
                p.drawEllipse(QRectF(-rr * 0.35, -rr * 0.08, rr * 0.34, rr * 0.34))
                p.drawEllipse(QRectF(rr * 0.15, rr * 0.05, rr * 0.28, rr * 0.28))
                p.restore()
        else:
            p.setBrush(QColor('#ecd9c6'))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-17, cy - 3.0, 34, 6.0))
            draw_heart(p, QPointF(0, cy + 0.5), 7.0, QColor('#f0caa2'))
    else:
        # Водичка
        p.save()
        clip = QPainterPath()
        clip.addEllipse(inner_rect.adjusted(0.8, 0.8, -0.8, -0.8))
        p.setClipPath(clip)
        p.fillRect(inner_rect, QColor('#e6f4fa'))
        if amount > 0.015:
            sq = math.sqrt(amount)
            wcx, wcy = 0.0, cy + (1.0 - amount) * 4.5
            wrx, wry = 10.0 + 23.0 * sq, 2.2 + 5.1 * sq
            wgrad = QRadialGradient(wcx - 7, wcy - 1, wrx)
            wgrad.setColorAt(0.0, QColor('#d5f1ff'))
            wgrad.setColorAt(0.55, QColor('#a7dcf4'))
            wgrad.setColorAt(1.0, QColor('#6bb7e3'))
            p.setBrush(wgrad)
            p.setPen(_pen(QColor('#4b88af'), 1.7))
            p.drawEllipse(QRectF(wcx - wrx, wcy - wry, wrx * 2, wry * 2))
            # блики и круги на воде
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(_pen(QColor(255, 255, 255, 190), 1.8))
            p.drawArc(QRectF(wcx - wrx * 0.58, wcy - wry * 0.55, wrx * 0.9, wry * 0.95), 190 * 16, 82 * 16)
            p.setPen(_pen(QColor(255, 255, 255, 105), 1.5))
            phase = getattr(bowl, 'ripple_phase', 0.0)
            for j in range(2):
                frac = (phase * 0.26 + j * 0.48) % 1.0
                rr = wrx * (0.30 + 0.45 * frac)
                rry = wry * (0.30 + 0.45 * frac)
                p.drawEllipse(QRectF(-rr, wcy - rry + 1, rr * 2, rry * 2))
        else:
            p.setBrush(QColor('#e4d9e0'))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-17, cy - 3.0, 34, 6.0))
        p.restore()
        # маленькая капелька-блик на ободке
        if amount > 0.03:
            p.setBrush(QColor(255, 255, 255, 195))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-29, cy + 1.0, 5.0, 2.2))

    p.restore()


def paint_bowl_hint(p: QPainter, bowl, t: float) -> None:
    """Маленький плюсик у миски, если её можно досыпать."""
    if bowl.amount > 0.82:
        return
    bob = math.sin(t * 3.0 + bowl.id) * 2.0
    cx, cy = bowl.x + 31.0, bowl.y - 49.0 + bob
    p.save()
    p.setBrush(QColor(255, 251, 243, 238))
    p.setPen(_pen(QColor('#e7bfce'), 2.0))
    p.drawEllipse(QRectF(cx - 10.5, cy - 10.5, 21, 21))
    p.setPen(_pen(INK_SOFT, 2.6))
    p.drawLine(QPointF(cx - 4.5, cy), QPointF(cx + 4.5, cy))
    p.drawLine(QPointF(cx, cy - 4.5), QPointF(cx, cy + 4.5))
    p.restore()


def bowl_plus_center(bowl):
    """Центр кнопки пополнения в координатах оверлея."""
    return bowl.x + BOWL_PLUS_DX, bowl.y + BOWL_PLUS_DY


def bowl_plus_hit(bowl, point) -> bool:
    """Попал ли клик в кнопку «+» (вместе с плашкой цены)."""
    cx, cy = bowl_plus_center(bowl)
    x, y = point.x(), point.y()
    if (x - cx) ** 2 + (y - cy) ** 2 <= (BOWL_PLUS_R + 3.0) ** 2:
        return True
    return abs(x - cx) <= 17.0 and cy + 7.0 <= y <= cy + 32.0


def paint_bowl_plus(p: QPainter, bowl, t: float, hover: bool = False, cost: int | None = None) -> None:
    """Круглая кнопка-плюсик с ценой в малышариках. Всегда видна рядом с миской."""
    cx, cy = bowl_plus_center(bowl)
    cy += math.sin(t * 2.6 + bowl.id * 0.9) * 1.4
    if bowl.kind == 'water':
        accent, soft = '#69b7e6', '#e3f4fd'
    elif bowl.kind == 'treat':
        accent, soft = '#e0a03d', '#fff1d6'
    else:
        accent, soft = '#e77f9c', '#fff0f4'
    rr = BOWL_PLUS_R + (1.6 if hover else 0.0)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(66, 40, 60, 34))
    p.drawEllipse(QRectF(cx - rr, cy - rr + 2.6, rr * 2.0, rr * 2.0))
    p.setBrush(QColor(255, 252, 246, 250))
    p.setPen(_pen(QColor(accent), 2.1 if not hover else 2.7))
    p.drawEllipse(QRectF(cx - rr, cy - rr, rr * 2.0, rr * 2.0))
    if hover:
        p.setBrush(soft)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(cx - rr + 3.0, cy - rr + 3.0, (rr - 3.0) * 2.0, (rr - 3.0) * 2.0))
    ink = QColor(accent).darker(135)
    p.setPen(_pen(ink, 3.2))
    p.drawLine(QPointF(cx - 5.2, cy), QPointF(cx + 5.2, cy))
    p.drawLine(QPointF(cx, cy - 5.2), QPointF(cx, cy + 5.2))
    if cost is not None:
        p.setFont(font(9.0, QFont.Weight.DemiBold))
        label = str(int(cost))
        bw = 15.0 + 5.6 * len(label)
        badge = QRectF(cx - bw / 2.0, cy + 11.0, bw, 14.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(65, 38, 57, 30))
        p.drawRoundedRect(badge.translated(0.0, 1.4), 7.0, 7.0)
        p.setBrush(QColor(255, 247, 232, 252))
        p.setPen(_pen(QColor('#e6bd7c'), 1.3))
        p.drawRoundedRect(badge, 7.0, 7.0)
        # маленькая монетка-малышарик
        p.setBrush(QColor('#ffd36f'))
        p.setPen(_pen(QColor('#c78d2f'), 1.0))
        p.drawEllipse(QRectF(badge.left() + 4.0, badge.center().y() - 3.4, 6.8, 6.8))
        p.setPen(QColor('#8a5c22'))
        p.drawText(badge.adjusted(10.0, -0.5, 0.0, 0.0), Qt.AlignmentFlag.AlignCenter, label)
    p.restore()
