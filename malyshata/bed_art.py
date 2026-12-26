"""Мягкая лежанка для малышат — рисуется под котиком."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen

from .theme import INK, draw_heart, draw_sparkle


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def paint_bed(p: QPainter, bed, t: float) -> None:
    """Большая уютная овальная лежанка. bed.x/bed.y — точка пола под котиком."""
    p.save()
    p.translate(bed.x, bed.y)
    grow = 1.0 + 0.025 * math.sin(t * 1.9 + bed.id * 0.7)
    p.scale(grow, grow)

    # мягкая тень
    p.setPen(Qt.PenStyle.NoPen)
    for rx, ry, alpha in ((68, 23, 16), (60, 18, 24), (52, 14, 32)):
        p.setBrush(QColor(45, 25, 43, alpha))
        p.drawEllipse(QPointF(0.0, -21.0), rx, ry)

    # пухлый бортик
    outer = QRectF(-68.0, -62.0, 136.0, 65.0)
    grad = QLinearGradient(0.0, -63.0, 0.0, 3.0)
    grad.setColorAt(0.0, QColor('#ffecf0'))
    grad.setColorAt(0.55, QColor('#f7c3d3'))
    grad.setColorAt(1.0, QColor('#e79ab6'))
    p.setBrush(grad)
    p.setPen(_pen(INK, 3.0))
    p.drawEllipse(outer)

    # внутренняя подушка
    inner = QRectF(-51.0, -54.0, 102.0, 44.0)
    p.setBrush(QColor('#fff8ef'))
    p.setPen(_pen('#d69bb1', 2.1))
    p.drawEllipse(inner)
    stitched = QRectF(-46.0, -51.0, 92.0, 38.0)
    pen = _pen(QColor('#dfa8b8'), 1.7)
    pen.setStyle(Qt.PenStyle.DashLine)
    pen.setDashPattern([2.2, 2.2])
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)
    p.drawEllipse(stitched)
    # блик на подушке
    p.setBrush(QColor(255, 255, 255, 120))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-32.0, -46.0, 44.0, 11.0))

    # маленькое сердечко-вышивка на бортике
    draw_heart(p, QPointF(0.0, -5.7), 14.0, '#e97096', INK, 1.7, rotation=-4.0)
    draw_sparkle(p, QPointF(53.0, -51.0), 5.0, '#fff3b2', 11)
    draw_sparkle(p, QPointF(-55.0, -34.0), 4.0, '#fff3b2', -8)

    # крошечные лапки-стежки по бокам
    for sign in (-1, 1):
        p.setPen(_pen(QColor('#e48fac'), 1.8))
        p.setBrush(QColor('#fff9f3'))
        for i in range(2):
            x = sign * (55.0 - i * 5.0)
            y = -44.0 + i * 9.0
            p.drawEllipse(QPointF(x, y), 3.0, 2.4)
            p.drawEllipse(QPointF(x, y - 4.0), 1.5, 1.5)
    p.restore()


__all__ = ['paint_bed']
