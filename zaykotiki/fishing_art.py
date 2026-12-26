from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient

from .theme import BUTTER, INK, INK_SOFT, draw_heart, draw_sparkle


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def fish_angle(world, t: float | None = None) -> float:
    if t is None:
        t = world.t
    angle = _clamp(world.fish_vx * 0.055, -31.0, 31.0) + math.sin(t * 4.8) * 4.6
    return angle


def _rot(pt: tuple[float, float], deg: float) -> QPointF:
    a = math.radians(deg)
    return QPointF(pt[0] * math.cos(a) - pt[1] * math.sin(a),
                   pt[0] * math.sin(a) + pt[1] * math.cos(a))


def paint_fishing(p: QPainter, world) -> None:
    if not world.fishing:
        return
    t = world.t
    c = world.cursor
    tip = world.fish_anchor
    angle = fish_angle(world, t)
    fish = world.fish_pos
    hook_off = _rot((0.0, -22.0), angle)
    hook = QPointF(fish.x() + hook_off.x(), fish.y() + hook_off.y())

    # Леска (снизу вверх: сначала тёмная обводка, потом светлая нить)
    line = QPainterPath()
    line.moveTo(tip)
    ctrl_x = (tip.x() + hook.x()) / 2.0 + _clamp(world.fish_vx * 0.025, -14.0, 14.0)
    ctrl_y = (tip.y() + hook.y()) / 2.0 + 6.0
    line.quadTo(QPointF(ctrl_x, ctrl_y), hook)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.2))
    p.drawPath(line)
    p.setPen(_pen(QColor('#fff9f0'), 1.5))
    p.drawPath(line)

    # Удочка
    h0 = QPointF(c.x() + 12.0, c.y() + 15.0)
    rod = QPainterPath()
    rod.moveTo(h0)
    rod.quadTo(QPointF(c.x() - 18.0, c.y() - 10.0), tip)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 7.8))
    p.drawPath(rod)
    p.setPen(_pen(QColor('#b8835d'), 4.5))
    p.drawPath(rod)
    p.setPen(_pen(QColor('#e5b797'), 1.5))
    p.drawPath(rod)

    # Ручка и катушка
    grip_vec = QPointF(c.x() - 1.0, c.y() + 6.0) - h0
    glen = max(0.01, math.hypot(grip_vec.x(), grip_vec.y()))
    grip_end = QPointF(h0.x() + grip_vec.x() / glen * 32.0, h0.y() + grip_vec.y() / glen * 32.0)
    p.setPen(_pen(INK, 10.5))
    p.drawLine(h0, grip_end)
    p.setPen(_pen(QColor('#ff96ae'), 6.8))
    p.drawLine(h0, grip_end)
    p.setPen(_pen(QColor(255, 255, 255, 110), 1.6))
    p.drawLine(QPointF(h0.x() + grip_vec.x() / glen * 6, h0.y() + grip_vec.y() / glen * 6 - 1.5),
               QPointF(h0.x() + grip_vec.x() / glen * 23, h0.y() + grip_vec.y() / glen * 23 - 1.5))
    # деления на рукоятке
    for u in (0.30, 0.52, 0.74):
        px = h0.x() + grip_vec.x() * u
        py = h0.y() + grip_vec.y() * u
        p.setPen(_pen(QColor(255, 255, 255, 130), 1.2))
        p.drawLine(QPointF(px - 2.2, py - 2.2), QPointF(px + 2.2, py + 2.2))
    reel_c = QPointF(c.x() - 2.0, c.y() - 7.0)
    p.setBrush(QColor('#fff8ef'))
    p.setPen(_pen(INK, 2.5))
    p.drawEllipse(QRectF(reel_c.x() - 9.0, reel_c.y() - 9.0, 18.0, 18.0))
    p.setBrush(QColor('#ffd17a'))
    p.drawEllipse(QRectF(reel_c.x() - 4.5, reel_c.y() - 4.5, 9.0, 9.0))
    p.setPen(_pen(INK, 2.0))
    p.drawLine(QPointF(reel_c.x() + 5.0, reel_c.y() - 5.0), QPointF(reel_c.x() + 12.0, reel_c.y() - 10.0))
    p.setBrush(QColor('#ff96ae'))
    p.drawEllipse(QRectF(reel_c.x() + 9.5, reel_c.y() - 14.0, 7.0, 7.0))

    # Рыбка-приманка
    p.save()
    p.translate(fish)
    p.rotate(angle)
    flap = math.sin(t * 9.4) * 5.5

    # хвостик
    tail = QPainterPath()
    tail.moveTo(19, 0)
    tail.cubicTo(31, -13 + flap, 45, -19 + flap, 42, -2 + flap * 0.3)
    tail.cubicTo(38, 7, 33, 8, 42, 2 + flap * 0.3)
    tail.cubicTo(45, 19 + flap, 31, 13 + flap, 19, 0)
    tail.closeSubpath()
    p.setBrush(QColor('#ffc16f'))
    p.setPen(_pen(INK, 3.0))
    p.drawPath(tail)

    # плавнички
    topfin = QPainterPath()
    topfin.moveTo(-10, -15)
    topfin.quadTo(0, -30, 12, -15)
    topfin.closeSubpath()
    p.setBrush(QColor('#ffb25e'))
    p.drawPath(topfin)
    botfin = QPainterPath()
    botfin.moveTo(-4, 15)
    botfin.quadTo(4, 27, 13, 14)
    botfin.closeSubpath()
    p.drawPath(botfin)

    body = QPainterPath()
    body.moveTo(-33, 0)
    body.cubicTo(-32, -17, -12, -21, 7, -17)
    body.cubicTo(22, -14, 28, -6, 27, 0)
    body.cubicTo(28, 6, 22, 14, 7, 17)
    body.cubicTo(-12, 21, -32, 17, -33, 0)
    body.closeSubpath()
    grad = QLinearGradient(0, -20, 0, 22)
    grad.setColorAt(0.0, QColor('#ffa1b8'))
    grad.setColorAt(0.58, QColor('#ff8da9'))
    grad.setColorAt(1.0, QColor('#ffb4c3'))
    p.setBrush(grad)
    p.setPen(_pen(INK, 3.1))
    p.drawPath(body)

    p.save()
    p.setClipPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 238, 238, 170))
    p.drawEllipse(QRectF(-21, 5, 38, 15))
    # чешуйки
    p.setBrush(Qt.BrushStyle.NoBrush)
    for sx, sy in ((5, -7), (12, -2), (3, 1), (11, 6), (-2, 8)):
        arc = QPainterPath()
        arc.moveTo(sx - 4, sy - 2)
        arc.quadTo(sx, sy + 3.5, sx + 4, sy - 2)
        p.setPen(_pen(QColor(170, 73, 105, 115), 1.6))
        p.drawPath(arc)
    # солнечный блик
    p.setBrush(QColor(255, 255, 255, 85))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-17, -14, 22, 5.5))
    p.restore()

    # Глаз
    eye_c = QPointF(-18.5, -3.5)
    if t < world.fish_kick_until:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 3.0))
        cross = QPainterPath()
        cross.moveTo(eye_c.x() - 5.0, eye_c.y() - 5.0)
        cross.lineTo(eye_c.x() + 5.0, eye_c.y() + 5.0)
        cross.moveTo(eye_c.x() + 5.0, eye_c.y() - 5.0)
        cross.lineTo(eye_c.x() - 5.0, eye_c.y() + 5.0)
        p.drawPath(cross)
    else:
        p.setBrush(QColor('#fffdf8'))
        p.setPen(_pen(INK, 2.5))
        p.drawEllipse(QRectF(eye_c.x() - 7.5, eye_c.y() - 8.0, 15.0, 16.0))
        p.setBrush(INK)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(eye_c.x() - 4.2, eye_c.y() - 3.5, 7.0, 9.0))
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QRectF(eye_c.x() - 2.5, eye_c.y() - 2.6, 2.8, 3.3))
    # румянец и ротик
    p.setBrush(QColor(255, 111, 139, 115))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-28.0, 5.0, 9.5, 5.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 2.1))
    mouth = QPainterPath()
    mouth.moveTo(-30.0, 5.0)
    mouth.quadTo(-26.0, 9.0, -22.0, 5.3)
    p.drawPath(mouth)

    # колечко на спинке, за которое держит леска
    p.setBrush(QColor('#ffe08b'))
    p.setPen(_pen(INK, 2.3))
    p.drawEllipse(QRectF(-4.5, -24.2, 9.0, 9.0))
    p.setBrush(QColor('#7b5a3e'))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-1.8, -21.4, 3.6, 3.6))

    p.restore()

    # Золотая бусинка на конце удочки
    p.setBrush(QColor('#ffdf86'))
    p.setPen(_pen(INK, 2.2))
    p.drawEllipse(QRectF(tip.x() - 5.0, tip.y() - 5.0, 10.0, 10.0))
    p.setBrush(QColor(255, 255, 255, 170))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(tip.x() - 2.6, tip.y() - 2.8, 3.0, 3.0))

    if t < world.fish_kick_until:
        draw_sparkle(p, QPointF(fish.x() - 24, fish.y() - 26), 13, '#ffe18b', rotation=15)
        draw_sparkle(p, QPointF(fish.x() + 26, fish.y() - 8), 9, '#fff3bd', rotation=-20)
