from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QTransform

from .theme import BLUSH, INK, draw_heart, draw_sparkle, font, handwritten


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _alpha_ratio(p) -> float:
    if p.max_life <= 0:
        return 0.0
    left = p.life / p.max_life
    # быстрый вход, плавное растворение
    appear = min(1.0, (1.0 - left) * 7.0)
    fade = min(1.0, left * 2.2)
    return max(0.0, min(1.0, appear * fade))


def particle_bounds(part) -> QRectF:
    """Честный прямоугольник частицы для перерисовки — с учётом всей надписи и наклона."""
    kind = part.kind
    if kind == 'text':
        f = handwritten(max(14.0, part.size))
        fm = QFontMetricsF(f)
        text = part.text or '...'
        w = fm.horizontalAdvance(text) + 23.0
        h = fm.height() + 8.0
        # Тень, хвостик, перо и запас под сглаживание — с обеих сторон.
        local = QRectF(-w / 2.0 - 4.0, -h / 2.0 - 4.0, w + 10.0, h + 18.0)
        bounds = QRectF()
        # При рисовании облачко покачивается примерно на ±1.8°.
        for angle in (-1.8, 1.8):
            t = QTransform()
            t.rotate(angle)
            bounds = bounds.united(t.mapRect(local))
        return bounds.translated(part.x, part.y).adjusted(-2.0, -2.0, 2.0, 2.0)
    if kind == 'bubble':
        # Кружок с хвостиком и наклоном до 6° — на всякий случай по описанной окружности.
        r = part.size * 0.68
        half = r * 1.82 + 4.0
        return QRectF(part.x - half, part.y - half, half * 2.0, half * 2.0)
    half = max(24.0, part.size * 1.7 + 5.0)
    return QRectF(part.x - half, part.y - half, half * 2.0, half * 2.0)

def paint_particles(p: QPainter, world, *, only_speech: bool = False) -> None:
    for part in world.particles:
        # В режиме экономии декоративные искры не рисуются, но реплики котиков
        # остаются видимыми — иначе кажется, что они перестали говорить.
        if only_speech and part.kind not in ('text', 'bubble'):
            continue
        ratio = _alpha_ratio(part)
        if ratio <= 0.01:
            continue
        p.save()
        p.setOpacity(ratio)
        kind = part.kind
        if kind == 'heart':
            grow = 0.78 + 0.22 * min(1.0, (1.0 - part.life / max(0.01, part.max_life)) * 6.0)
            draw_heart(p, QPointF(part.x, part.y), part.size * grow, part.color, rotation=part.rot)
        elif kind == 'sparkle':
            draw_sparkle(p, QPointF(part.x, part.y), part.size, part.color, part.rot)
        elif kind == 'puff':
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(part.color))
            p.setOpacity(ratio * 0.56)
            p.drawEllipse(QRectF(part.x - part.size, part.y - part.size * 0.62, part.size * 2, part.size * 1.24))
            p.setBrush(QColor(255, 255, 255, 80))
            p.setOpacity(ratio * 0.56)
            p.drawEllipse(QRectF(part.x - part.size * 0.45, part.y - part.size * 0.48, part.size * 0.8, part.size * 0.55))
        elif kind == 'crumb':
            p.translate(part.x, part.y)
            p.rotate(part.rot)
            p.setBrush(QColor(part.color))
            p.setPen(_pen(QColor(73, 44, 31, 160), 1.0))
            p.drawRoundedRect(QRectF(-part.size, -part.size * 0.7, part.size * 2, part.size * 1.4), 1.6, 1.6)
        elif kind == 'drop':
            p.translate(part.x, part.y)
            p.rotate(part.rot)
            s = part.size
            drop = QPainterPath()
            drop.moveTo(0, -s * 1.25)
            drop.cubicTo(s * 0.9, -s * 0.25, s * 0.95, s * 0.55, 0, s * 0.9)
            drop.cubicTo(-s * 0.95, s * 0.55, -s * 0.9, -s * 0.25, 0, -s * 1.25)
            drop.closeSubpath()
            p.setBrush(QColor(part.color))
            p.setPen(_pen(QColor('#4d8eb8'), 1.2))
            p.drawPath(drop)
            p.setBrush(QColor(255, 255, 255, 180))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(-s * 0.32, -s * 0.15, s * 0.32, s * 0.44))
        elif kind == 'bubble':
            p.translate(part.x, part.y)
            p.rotate(-4 + math.sin(world.t * 12.0 + part.x) * 2.0)
            r = part.size * 0.68
            p.setBrush(QColor(255, 252, 246, 245))
            p.setPen(_pen(INK, 2.6))
            tail = QPainterPath()
            tail.moveTo(-r * 0.42, r * 0.80)
            tail.lineTo(-r * 0.78, r * 1.50)
            tail.lineTo(-r * 0.12, r * 0.98)
            tail.closeSubpath()
            p.drawPath(tail)
            p.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
            p.setPen(_pen(INK, 2.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(tail)
            p.setBrush(QColor(255, 252, 246, 245))
            p.drawEllipse(QRectF(-r + 1.5, -r + 1.5, r * 2 - 3, r * 2 - 3))
            p.setPen(_pen(INK, 4.2))
            f = font(part.size * 0.9, 900)
            fm = QFontMetricsF(f)
            tw = fm.horizontalAdvance(part.text or '!')
            p.setFont(f)
            p.drawText(QPointF(-tw / 2.0, fm.capHeight() * 0.43), part.text or '!')
        elif kind == 'text':
            f = handwritten(max(14.0, part.size))
            p.setFont(f)
            fm = QFontMetricsF(f)
            text = part.text or '...'
            tw = fm.horizontalAdvance(text)
            w = tw + 23.0
            h = fm.height() + 8.0
            p.translate(part.x, part.y)
            p.rotate(math.sin(world.t * 1.7 + part.x * 0.03) * 1.8)
            # лёгкая тень
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(66, 41, 58, 32))
            p.drawRoundedRect(QRectF(-w / 2 + 2, -h / 2 + 3, w, h), 13, 13)
            bubble = QPainterPath()
            bubble.addRoundedRect(QRectF(-w / 2, -h / 2, w, h), 13, 13)
            # хвостик облачка
            tail = QPainterPath()
            tail.moveTo(-5, h / 2 - 1)
            tail.lineTo(2, h / 2 + 8)
            tail.lineTo(7, h / 2 - 1)
            tail.closeSubpath()
            p.setBrush(QColor(255, 251, 245, 233))
            p.setPen(_pen(QColor(75, 51, 70, 230), 1.6))
            p.drawPath(tail)
            p.drawPath(bubble)
            p.setBrush(QColor(255, 251, 245, 233))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(bubble)
            p.setPen(QColor(part.color))
            p.drawText(QPointF(-tw / 2.0, fm.ascent() - fm.height() / 2.0 + 1.0), text)
        p.restore()


def paint_toast(p: QPainter, world) -> None:
    if not world.toast_text or world.t >= world.toast_until:
        return
    age = world.t - world.toast_started
    left = world.toast_until - world.t
    appear = min(1.0, age / 0.22)
    vanish = min(1.0, left / 0.35)
    alpha = max(0.0, min(appear, vanish))
    if alpha <= 0.0:
        return
    text = world.toast_text
    f = font(16.5, 500)
    fm = QFontMetricsF(f)
    max_w = min(760.0, world.W - 90.0)
    # перенос по словам
    lines: list[str] = []
    current = ''
    for word in text.split():
        trial = word if not current else current + ' ' + word
        if fm.horizontalAdvance(trial) <= max_w - 50.0:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    if not lines:
        return
    line_h = fm.height() + 1.0
    bw = max(fm.horizontalAdvance(line) for line in lines) + 68.0
    bh = line_h * len(lines) + 25.0
    x = (world.W - bw) / 2.0
    base_y = 18.0 - (1.0 - appear) * 10.0 + (1.0 - vanish) * 8.0
    # Появляется сверху по центру; под панелью/открыткой не мешает.
    if world.card is not None and world.card.phase in ('settled', 'closing'):
        base_y = max(18.0, world.card.y - bh - 16.0)
    y = max(10.0, base_y)
    p.save()
    p.setOpacity(alpha)
    p.setPen(Qt.PenStyle.NoPen)
    for i, (grow, a) in enumerate(((8, 9), (4, 18), (0, 30))):
        p.setBrush(QColor(63, 38, 55, a))
        p.drawRoundedRect(QRectF(x - grow + 2, y - grow + 5, bw + grow * 2, bh + grow * 2), 23 + grow, 23 + grow)
    p.setBrush(QColor(255, 252, 246, 246))
    p.setPen(_pen(QColor('#eac7d3'), 2.2))
    p.drawRoundedRect(QRectF(x, y, bw, bh), 22, 22)
    # маленькое сердечко слева
    draw_heart(p, QPointF(x + 30, y + bh / 2.0), 17, '#ff9eb7')
    draw_sparkle(p, QPointF(x + 21, y + bh / 2.0 - 11), 6, '#ffe18b')
    p.setFont(f)
    p.setPen(QColor('#4b3346'))
    for i, line in enumerate(lines):
        tw = fm.horizontalAdvance(line)
        p.drawText(QPointF(x + 53 + (bw - 83 - tw) / 2.0, y + 15.0 + fm.ascent() + i * line_h), line)
    p.restore()
