"""Генерация встроенных иллюстраций: портрет для открытки и иконки приложения."""
from __future__ import annotations

import math
import os
import sys
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == 'nt':
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import QApplication

from malyshata.cat_style import style_for_slot
from malyshata.theme import draw_heart, draw_sparkle


def _pen(color, width):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _daisy(p: QPainter, cx: float, cy: float, r: float, petal: str = '#fffaf2', center: str = '#f4bf55', n: int = 10, rot: float = 0.0):
    p.save()
    p.translate(cx, cy)
    p.rotate(math.degrees(rot))
    for i in range(n):
        a = i * 360.0 / n
        p.save()
        p.rotate(a)
        p.setPen(_pen(QColor(155, 119, 125, 100), 1.4))
        p.setBrush(QColor(petal))
        p.drawEllipse(QRectF(-r * 0.30, -r * 0.98, r * 0.60, r * 0.86))
        p.setBrush(QColor(255, 255, 255, 90))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(-r * 0.12, -r * 0.86, r * 0.18, r * 0.44))
        p.restore()
    p.setBrush(QColor(center))
    p.setPen(_pen(QColor(151, 105, 50, 170), 1.6))
    p.drawEllipse(QPointF(0, 0), r * 0.38, r * 0.38)
    for i in range(8):
        a = i * math.tau / 8
        p.setBrush(QColor(255, 229, 142, 190))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(math.cos(a) * r * 0.16, math.sin(a) * r * 0.16), r * 0.055, r * 0.055)
    p.restore()


def _leaf(p: QPainter, x: float, y: float, length: float, width: float, rot: float, color: str = '#a7bd98'):
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    path = QPainterPath()
    path.moveTo(0, 0)
    path.quadTo(length * 0.38, -width * 0.72, length, 0)
    path.quadTo(length * 0.42, width * 0.64, 0, 0)
    path.closeSubpath()
    p.setBrush(QColor(color))
    p.setPen(_pen(QColor(98, 120, 91, 150), 1.8))
    p.drawPath(path)
    p.setPen(_pen(QColor(231, 238, 211, 135), 1.6))
    p.drawLine(QPointF(length * 0.12, 0), QPointF(length * 0.82, 0))
    p.restore()


def _sprig(p: QPainter, stem_pts: list[tuple[float, float]], leaves: list[tuple[float, float, float, float, float, str]],
           flowers: list[tuple[float, float, float, str, str, float]]):
    path = QPainterPath()
    path.moveTo(*stem_pts[0])
    for i in range(1, len(stem_pts)):
        if i == 1:
            path.lineTo(*stem_pts[i])
        else:
            prev = stem_pts[i - 1]
            path.quadTo(prev[0], prev[1], stem_pts[i][0], stem_pts[i][1])
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor(126, 148, 112, 195), 3.0))
    p.drawPath(path)
    for lx, ly, ll, lw, lr, lc in leaves:
        _leaf(p, lx, ly, ll, lw, lr, lc)
    for fx, fy, fr, petal, center, frot in flowers:
        _daisy(p, fx, fy, fr, petal, center, 10, frot)


def draw_portrait(p: QPainter, w: int, h: int) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    # Тёплый закатный фон
    bg = QLinearGradient(0, 0, w * 0.22, h)
    bg.setColorAt(0.0, QColor('#ffe8d4'))
    bg.setColorAt(0.45, QColor('#fbd5d2'))
    bg.setColorAt(1.0, QColor('#eac1d8'))
    p.fillRect(QRectF(0, 0, w, h), bg)

    # Сияние вокруг головы
    halo = QRadialGradient(w * 0.5, h * 0.40, h * 0.56)
    halo.setColorAt(0.0, QColor(255, 251, 225, 210))
    halo.setColorAt(0.55, QColor(255, 244, 213, 100))
    halo.setColorAt(1.0, QColor(255, 242, 219, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(w * 0.5, h * 0.40), h * 0.56, h * 0.56)

    # Боке-кружки
    rng = random.Random(77)
    for _ in range(26):
        x, y = rng.uniform(-20, w + 20), rng.uniform(0, h * 0.85)
        r = rng.uniform(10, 38)
        p.setBrush(QColor(255, 249, 225, rng.randint(18, 48)))
        p.drawEllipse(QPointF(x, y), r, r)

    # Задний план: веточки и цветы по краям
    _sprig(p,
           [(0, 242), (70, 160), (128, 95), (220, 34)],
           [(36, 188, 76, 28, -74, '#a7bd98'), (86, 142, 72, 29, -22, '#b4c7a4'),
            (112, 112, 71, 25, 24, '#9eb68f'), (166, 69, 66, 24, 14, '#adc19e'),
            (168, 98, 67, 24, 94, '#b6c8a3'), (54, 210, 62, 25, -120, '#9fb792')],
           [(112, 100, 24, '#fff8ef', '#f4bf55', 0.2), (72, 142, 18, '#ffe4e1', '#f1b74f', 0.7),
            (170, 44, 19, '#fff6e5', '#eeb952', 0.4), (206, 54, 13, '#ffd5db', '#f0b44c', 0.2)])
    _sprig(p,
           [(744, 208), (664, 133), (590, 74), (498, 26)],
           [(688, 155, 74, 28, -100, '#a9bf9a'), (637, 114, 70, 27, -55, '#b4c6a3'),
            (590, 85, 62, 24, -96, '#a4ba94'), (533, 53, 69, 24, -18, '#aec29d'),
            (569, 110, 61, 24, 108, '#9db592'), (695, 195, 60, 23, -160, '#aec39e')],
           [(644, 106, 23, '#fff8ef', '#f5bf56', 0.2), (701, 151, 18, '#ffe0d8', '#f2b94e', 0.4),
            (535, 36, 20, '#fff4e6', '#eeb750', 0.3), (577, 62, 14, '#fff0d8', '#efb84f', 0.5)])
    _sprig(p,
           [(8, 530), (38, 460), (78, 396), (120, 342)],
           [(34, 478, 76, 28, -32, '#9fb790'), (65, 428, 69, 25, -5, '#b0c4a1'),
            (70, 464, 67, 25, 26, '#98b48e'), (102, 374, 65, 22, 5, '#a9c09b'),
            (118, 402, 56, 22, 46, '#b4c6a4')],
           [(58, 457, 23, '#fff8ef', '#f0b84f', 0.3), (116, 355, 19, '#ffe0df', '#efb34c', 0.7),
            (22, 512, 15, '#fff0dc', '#ecb149', 0.3)])
    _sprig(p,
           [(736, 555), (700, 492), (660, 430), (624, 376)],
           [(710, 509, 76, 27, -150, '#a3bb96'), (679, 458, 71, 25, -185, '#b1c5a1'),
            (670, 495, 65, 24, -210, '#9bb48d'), (640, 410, 64, 23, -170, '#afc39e'),
            (609, 415, 57, 23, 148, '#a4bb95')],
           [(686, 480, 23, '#fff8ef', '#f3bf55', 0.6), (628, 380, 19, '#ffe3df', '#efb750', 0.1),
            (721, 534, 15, '#ffecdc', '#eeb14d', 0.3)])

    # ---- волосы сзади
    hair_back = QPainterPath()
    hair_back.moveTo(372, 120)
    hair_back.cubicTo(458, 112, 543, 158, 559, 262)
    hair_back.cubicTo(573, 345, 552, 417, 569, 500)
    hair_back.cubicTo(580, 562, 607, 634, 585, 700)
    hair_back.lineTo(476, 700)
    hair_back.cubicTo(500, 624, 495, 510, 478, 432)
    hair_back.cubicTo(462, 357, 491, 264, 462, 208)
    hair_back.lineTo(282, 208)
    hair_back.cubicTo(255, 262, 281, 354, 266, 432)
    hair_back.cubicTo(251, 510, 240, 626, 267, 700)
    hair_back.lineTo(155, 700)
    hair_back.cubicTo(135, 631, 164, 554, 177, 499)
    hair_back.cubicTo(192, 430, 172, 365, 182, 272)
    hair_back.cubicTo(192, 170, 274, 118, 372, 120)
    hair_back.closeSubpath()
    hgrad = QLinearGradient(230, 130, 550, 680)
    hgrad.setColorAt(0.0, QColor('#4e3440'))
    hgrad.setColorAt(0.45, QColor('#3d2934'))
    hgrad.setColorAt(1.0, QColor('#31212c'))
    p.setBrush(hgrad)
    p.setPen(_pen(QColor('#33212c'), 4.0))
    p.drawPath(hair_back)
    # тёплые волны-пряди на задних волосах
    p.setBrush(Qt.BrushStyle.NoBrush)
    for pts, col, ww in (
        ([(198, 343), (190, 444), (180, 531), (182, 644)], '#6e4a57', 6.0),
        ([(549, 343), (552, 448), (565, 523), (560, 636)], '#65424f', 6.2),
        ([(491, 458), (505, 550), (499, 624), (481, 683)], '#5e3d4b', 4.5),
        ([(260, 463), (254, 544), (258, 615), (252, 675)], '#61404d', 4.6),
    ):
        path = QPainterPath()
        path.moveTo(*pts[0])
        path.cubicTo(*pts[1], *pts[2], *pts[3])
        p.setPen(_pen(col, ww))
        p.drawPath(path)

    # ---- шея
    neck = QPainterPath()
    neck.moveTo(334, 404)
    neck.cubicTo(336, 446, 341, 477, 324, 506)
    neck.cubicTo(350, 535, 398, 535, 420, 506)
    neck.cubicTo(403, 475, 409, 443, 411, 404)
    neck.closeSubpath()
    skin_grad = QLinearGradient(0, 380, 0, 520)
    skin_grad.setColorAt(0.0, QColor('#edc0a6'))
    skin_grad.setColorAt(0.6, QColor('#f5cfb7'))
    skin_grad.setColorAt(1.0, QColor('#f0c0a5'))
    p.setBrush(skin_grad)
    p.setPen(_pen(QColor('#8b5d6a'), 3.0))
    p.drawPath(neck)
    # тень под подбородком
    p.setBrush(QColor(158, 93, 89, 60))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(372, 443), 54, 27)

    # ---- свитер
    sweater = QPainterPath()
    sweater.moveTo(153, 700)
    sweater.cubicTo(160, 620, 210, 566, 300, 539)
    sweater.cubicTo(331, 529, 414, 529, 445, 539)
    sweater.cubicTo(535, 566, 584, 620, 591, 700)
    sweater.closeSubpath()
    sgrad = QLinearGradient(0, 530, 0, 700)
    sgrad.setColorAt(0.0, QColor('#f8cfc1'))
    sgrad.setColorAt(0.48, QColor('#f3beb5'))
    sgrad.setColorAt(1.0, QColor('#e5a49f'))
    p.setBrush(sgrad)
    p.setPen(_pen(QColor('#845667'), 3.3))
    p.drawPath(sweater)

    # вырез-сердечко: открытая кожа шеи и ключиц
    chest = QPainterPath()
    chest.moveTo(322, 523)
    chest.cubicTo(337, 549, 359, 570, 372, 603)
    chest.cubicTo(385, 570, 407, 549, 422, 523)
    chest.cubicTo(397, 537, 346, 537, 322, 523)
    chest.closeSubpath()
    p.setBrush(sgrad)
    p.setBrush(QColor('#f4cbb3'))
    p.setPen(_pen(QColor('#8b5d6a'), 2.7))
    p.drawPath(chest)
    # воротничок-рубашка
    for sign in (-1, 1):
        collar = QPainterPath()
        collar.moveTo(372, 607)
        collar.cubicTo(372 + sign * 22, 588, 372 + sign * 48, 554, 372 + sign * 63, 521)
        collar.cubicTo(372 + sign * 39, 514, 372 + sign * 28, 530, 372 + sign * 22, 548)
        collar.cubicTo(372 + sign * 18, 570, 372 + sign * 7, 592, 372, 607)
        collar.closeSubpath()
        collar_grad = QLinearGradient(0, 520, 0, 610)
        collar_grad.setColorAt(0.0, QColor('#fffaf0'))
        collar_grad.setColorAt(1.0, QColor('#f4e3d7'))
        p.setBrush(collar_grad)
        p.setPen(_pen(QColor('#ba8c90'), 2.4))
        p.drawPath(collar)
    # трикотажные полосы на плечах
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor(194, 122, 126, 95), 2.0))
    for q in range(0, 7):
        yoff = 566 + q * 19
        p.drawArc(QRectF(168, yoff - 7, 130, 30), 190 * 16, 70 * 16)
        p.drawArc(QRectF(448, yoff - 7, 127, 30), -80 * 16, 70 * 16)
    # фактурные точки на свитере
    p.setPen(Qt.PenStyle.NoPen)
    for x, y, a in ((235, 603, 42), (270, 571, 36), (482, 579, 40), (526, 628, 40), (190, 668, 35), (554, 679, 35)):
        p.setBrush(QColor(255, 247, 237, a))
        p.drawEllipse(QPointF(x, y), 3.0, 3.0)

    # цепочка с сердечком
    chain = QPainterPath()
    chain.moveTo(314, 479)
    chain.cubicTo(332, 537, 410, 537, 430, 479)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor('#c79654'), 2.4))
    p.drawPath(chain)
    p.setPen(_pen(QColor('#ffe8af'), 1.0))
    p.drawPath(chain)
    draw_heart(p, QPointF(372, 543), 21, '#f5c672','#9d6b42', 1.8)
    p.setBrush(QColor(255, 255, 255, 100))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(367, 538), 3.0, 2.2)

    # ---- уши
    for cx in (253, 492):
        p.setBrush(QColor('#f2c8ae'))
        p.setPen(_pen(QColor('#8b5d6a'), 3.2))
        p.drawEllipse(QPointF(cx, 324), 24, 34)
        p.setBrush(QColor('#e7aa95'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx + (3 if cx < 372 else -3), 326), 11, 20)
    # жемчужные серьги
    for cx in (251, 493):
        p.setBrush(QColor(255, 249, 238, 235))
        p.setPen(_pen(QColor('#d6a05e'), 2.4))
        p.drawEllipse(QPointF(cx, 365), 8.0, 9.0)
        p.setBrush(QColor(255, 255, 255, 190))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx - 2.3, 362), 2.4, 3.0)

    # ---- лицо
    face = QPainterPath()
    face.moveTo(372, 169)
    face.cubicTo(437, 167, 487, 213, 491, 285)
    face.cubicTo(494, 355, 454, 420, 372, 438)
    face.cubicTo(290, 420, 250, 355, 253, 285)
    face.cubicTo(257, 213, 307, 167, 372, 169)
    face.closeSubpath()
    face_grad = QLinearGradient(0, 174, 0, 442)
    face_grad.setColorAt(0.0, QColor('#f9d9c2'))
    face_grad.setColorAt(0.55, QColor('#f6ceb5'))
    face_grad.setColorAt(1.0, QColor('#ecba9f'))
    p.setBrush(face_grad)
    p.setPen(_pen(QColor('#895d6b'), 3.4))
    p.drawPath(face)

    # мягкие тени у висков и под подбородком
    p.save()
    p.setClipPath(face)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(190, 120, 114, 42))
    p.drawEllipse(QPointF(252, 301), 19, 88)
    p.drawEllipse(QPointF(492, 301), 19, 88)
    p.setBrush(QColor(177, 105, 103, 60))
    p.drawEllipse(QPointF(372, 432), 66, 20)
    # лёгкое сияние на лбу и щеках
    p.setBrush(QColor(255, 245, 231, 80))
    p.drawEllipse(QPointF(339, 251), 65, 31)
    p.drawEllipse(QPointF(312, 341), 29, 11)
    p.restore()

    # румянец
    for cx, cy, rx, ry in ((300, 353, 30, 17), (445, 353, 29, 17)):
        rg = QRadialGradient(cx, cy, rx)
        rg.setColorAt(0.0, QColor(255, 124, 147, 110))
        rg.setColorAt(0.6, QColor(255, 137, 156, 52))
        rg.setColorAt(1.0, QColor(255, 160, 170, 0))
        p.setBrush(rg)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), rx, ry)

    # веснушки
    p.setPen(Qt.PenStyle.NoPen)
    for fx, fy in ((290, 366), (306, 360), (322, 373), (300, 379), (440, 369), (457, 361), (472, 372), (452, 380)):
        p.setBrush(QColor(166, 104, 91, 125))
        p.drawEllipse(QPointF(fx, fy), 1.8, 1.6)

    # ---- глаза
    for cx, outer in ((322, -1), (426, 1)):
        cy = 310
        eye = QPainterPath()
        eye.moveTo(cx - 25, cy + 2)
        eye.cubicTo(cx - 14, cy - 17, cx + 13, cy - 17, cx + 25, cy + 1)
        eye.cubicTo(cx + 14, cy + 14, cx - 12, cy + 15, cx - 25, cy + 2)
        eye.closeSubpath()
        p.setBrush(QColor('#fffaf5'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(eye)
        p.save()
        p.setClipPath(eye)
        icx, icy = cx + 1.0, cy - 0.4
        ig = QRadialGradient(icx - 3, icy + 2, 18)
        ig.setColorAt(0.0, QColor('#b08058'))
        ig.setColorAt(0.55, QColor('#82533e'))
        ig.setColorAt(1.0, QColor('#4b2d2b'))
        p.setBrush(ig)
        p.setPen(_pen(QColor('#3c2529'), 2.2))
        p.drawEllipse(QPointF(icx, icy), 15.3, 16.5)
        p.setBrush(QColor('#2f1f28'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(icx + 0.8, icy + 0.5), 6.2, 8.8)
        p.setBrush(QColor(255, 255, 255, 245))
        p.drawEllipse(QPointF(icx - 5.2, icy - 5.2), 4.0, 4.7)
        p.setBrush(QColor(255, 255, 255, 195))
        p.drawEllipse(QPointF(icx + 5.7, icy + 5.0), 1.8, 2.2)
        p.restore()
        # верхнее веко и стрелка
        lid = QPainterPath()
        lid.moveTo(cx - 26, cy + 2)
        lid.cubicTo(cx - 14, cy - 20, cx + 14, cy - 20, cx + 26, cy + 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(QColor('#4c303b'), 4.3))
        p.drawPath(lid)
        # стрелка-ресничка
        wing = QPainterPath()
        wing.moveTo(cx + outer * 25, cy - 0)
        wing.quadTo(cx + outer * 31, cy - 4, cx + outer * 34, cy - 9)
        p.setPen(_pen(QColor('#4c303b'), 3.0))
        p.drawPath(wing)
        # нижнее веко
        low = QPainterPath()
        low.moveTo(cx - 20, cy + 5)
        low.quadTo(cx, cy + 16, cx + 20, cy + 5)
        p.setPen(_pen(QColor(137, 84, 85, 145), 1.8))
        p.drawPath(low)
        # реснички у внешнего уголка
        for i in range(2):
            p.setPen(_pen(QColor('#4c303b'), 2.1))
            p.drawLine(QPointF(cx + outer * (29 + i * 3), cy - 2 - i * 3),
                       QPointF(cx + outer * (34 + i * 4), cy - 7 - i * 4))

    # брови
    p.setBrush(Qt.BrushStyle.NoBrush)
    for cx, outer in ((320, -1), (428, 1)):
        brow = QPainterPath()
        brow.moveTo(cx - outer * 27, 274)
        brow.quadTo(cx, 258, cx + outer * 25, 270)
        p.setPen(_pen(QColor('#5f3f49'), 5.0))
        p.drawPath(brow)

    # нос
    nose_shadow = QPainterPath()
    nose_shadow.moveTo(367, 336)
    nose_shadow.cubicTo(370, 348, 367, 356, 376, 358)
    nose_shadow.cubicTo(385, 357, 388, 351, 383, 351)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor(174, 108, 97, 190), 2.8))
    p.drawPath(nose_shadow)
    p.setBrush(QColor(255, 234, 216, 160))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(372, 340), 3.0, 6.0)
    # блик на кончике носа
    p.setBrush(QColor(255, 250, 239, 140))
    p.drawEllipse(QPointF(373, 349), 3.5, 2.4)

    # губы
    lips_top = QPainterPath()
    lips_top.moveTo(348, 383)
    lips_top.cubicTo(356, 378, 364, 375, 372, 379)
    lips_top.cubicTo(381, 375, 390, 379, 398, 383)
    lips_top.cubicTo(386, 387, 358, 387, 348, 383)
    lips_top.closeSubpath()
    lips_bottom = QPainterPath()
    lips_bottom.moveTo(350, 386)
    lips_bottom.cubicTo(359, 389, 365, 392, 373, 393)
    lips_bottom.cubicTo(382, 392, 389, 389, 396, 386)
    lips_bottom.cubicTo(391, 401, 381, 405, 373, 405)
    lips_bottom.cubicTo(364, 404, 355, 398, 350, 386)
    lips_bottom.closeSubpath()
    p.setBrush(QColor('#d47786'))
    p.setPen(_pen(QColor('#844c5c'), 2.4))
    p.drawPath(lips_top)
    p.setBrush(QColor('#e38f98'))
    p.drawPath(lips_bottom)
    p.setBrush(QColor(255, 245, 233, 125))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(371, 394), 10.5, 3.2)
    # уголки улыбки
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(QColor('#844c5c'), 2.4))
    for sign in (-1, 1):
        smile = QPainterPath()
        smile.moveTo(373 + sign * 24, 382)
        smile.quadTo(373 + sign * 30, 379, 373 + sign * 33, 375)
        p.drawPath(smile)

    # ---- передние волосы, чёлка
    hgrad2 = QLinearGradient(0, 130, 0, 330)
    hgrad2.setColorAt(0.0, QColor('#4c3240'))
    hgrad2.setColorAt(0.55, QColor('#422c38'))
    hgrad2.setColorAt(1.0, QColor('#392430'))
    # левая прядь чёлки
    bang_l = QPainterPath()
    bang_l.moveTo(390, 148)
    bang_l.cubicTo(339, 142, 285, 169, 250, 226)
    bang_l.cubicTo(266, 214, 285, 213, 300, 223)
    bang_l.cubicTo(321, 237, 335, 221, 350, 236)
    bang_l.cubicTo(366, 207, 392, 180, 422, 162)
    bang_l.cubicTo(410, 154, 400, 150, 390, 148)
    bang_l.closeSubpath()
    p.setBrush(hgrad2)
    p.setPen(_pen(QColor('#33212c'), 3.2))
    p.drawPath(bang_l)
    # правая прядь
    bang_r = QPainterPath()
    bang_r.moveTo(394, 145)
    bang_r.cubicTo(446, 144, 500, 177, 524, 236)
    bang_r.cubicTo(498, 224, 480, 228, 462, 216)
    bang_r.cubicTo(440, 201, 425, 226, 410, 247)
    bang_r.cubicTo(404, 211, 399, 177, 394, 145)
    bang_r.closeSubpath()
    p.setBrush(hgrad2)
    p.setPen(_pen(QColor('#33212c'), 3.2))
    p.drawPath(bang_r)
    # длинные передние локоны, обрамляющие лицо
    lock_l = QPainterPath()
    lock_l.moveTo(260, 225)
    lock_l.cubicTo(231, 300, 233, 390, 265, 463)
    lock_l.cubicTo(284, 515, 278, 583, 244, 651)
    lock_l.cubicTo(290, 597, 303, 525, 287, 454)
    lock_l.cubicTo(273, 384, 277, 314, 304, 256)
    lock_l.cubicTo(287, 241, 273, 234, 260, 225)
    lock_l.closeSubpath()
    p.setBrush(hgrad2)
    p.setPen(_pen(QColor('#33212c'), 3.2))
    p.drawPath(lock_l)
    lock_r = QPainterPath()
    lock_r.moveTo(486, 222)
    lock_r.cubicTo(515, 293, 513, 386, 489, 455)
    lock_r.cubicTo(470, 524, 479, 594, 517, 657)
    lock_r.cubicTo(468, 599, 455, 521, 470, 451)
    lock_r.cubicTo(485, 379, 473, 302, 447, 251)
    lock_r.cubicTo(460, 240, 472, 230, 486, 222)
    lock_r.closeSubpath()
    p.setBrush(hgrad2)
    p.setPen(_pen(QColor('#33212c'), 3.2))
    p.drawPath(lock_r)

    # блики на волосах
    p.setBrush(Qt.BrushStyle.NoBrush)
    for path_pts, col, ww, alpha in (
        ([(296, 174), (332, 161), (374, 154), (420, 158), (464, 172)], '#8a6470', 6.5, 155),
        ([(263, 273), (253, 332), (259, 393)], '#77505e', 5.0, 140),
        ([(499, 270), (508, 334), (501, 398)], '#76505d', 5.0, 135),
        ([(288, 476), (288, 540), (270, 601)], '#5d3d4b', 4.0, 160),
        ([(494, 480), (489, 544), (502, 604)], '#5d3d4b', 4.0, 160),
    ):
        hs = QPainterPath()
        hs.moveTo(*path_pts[0])
        if len(path_pts) == 5:
            hs.cubicTo(*path_pts[1], *path_pts[2], *path_pts[3])
            hs.quadTo(*path_pts[3], *path_pts[4])
        elif len(path_pts) == 4:
            hs.cubicTo(*path_pts[1], *path_pts[2], *path_pts[3])
        else:
            hs.quadTo(*path_pts[1], *path_pts[2])
        p.setPen(_pen(QColor(col[0:7] if isinstance(col, str) else col), ww))
        p.drawPath(hs)

    # цветы-заколки у виска
    _leaf(p, 281, 215, 42, 16, 142, '#a1b993')
    _leaf(p, 295, 228, 38, 14, 218, '#b3c5a2')
    _daisy(p, 278, 205, 18, '#fff8eb', '#f1b852', 10, 0.2)
    _daisy(p, 307, 193, 12, '#ffe3df', '#efb651', 9, 0.7)

    # маленькая бабочка в левом верхнем углу
    _butterfly(p, 230, 118, 12, '#ffb4c5', -14)

    # передние цветы и листья в нижних углах (поверх свитера)
    _sprig(p,
           [(0, 700), (34, 650), (74, 608), (124, 581)],
           [(30, 668, 92, 36, -64, '#9bb48e'), (64, 634, 80, 31, -14, '#aec3a0'),
            (74, 653, 68, 27, 38, '#90ad87'), (110, 601, 71, 27, 4, '#aac19a')],
           [(68, 603, 30, '#fff9ee', '#f3bd52', 0.2), (24, 682, 20, '#ffe4df', '#eeb74f', 0.5)])
    _sprig(p,
           [(744, 700), (706, 650), (665, 616), (615, 589)],
           [(710, 665, 96, 37, -118, '#9bb58f'), (679, 635, 80, 32, -163, '#aec19e'),
            (666, 655, 67, 27, -210, '#93ae87'), (634, 610, 70, 26, -178, '#a7bd96')],
           [(676, 613, 29, '#fff8ef', '#f2bc51', 0.1), (719, 679, 20, '#ffe0df', '#efb54e', 0.4)])

    # тёплые искорки
    for sx, sy, ss in ((94, 280, 16), (660, 300, 13), (184, 56, 11), (565, 306, 9), (694, 457, 12), (50, 380, 9), (130, 470, 8)):
        draw_sparkle(p, QPointF(sx, sy), ss, '#fff3c4', rotation=12)
    # лёгкая тёплая вуаль по краям
    overlay = QRadialGradient(w * 0.5, h * 0.45, w * 0.62)
    overlay.setColorAt(0.7, QColor(255, 235, 222, 0))
    overlay.setColorAt(1.0, QColor(185, 110, 143, 38))
    p.setBrush(overlay)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(QRectF(0, 0, w, h))


def _butterfly(p: QPainter, x: float, y: float, s: float, color: str, rot: float) -> None:
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    for sign in (-1, 1):
        wing = QPainterPath()
        wing.moveTo(0, 0)
        wing.cubicTo(sign * s * 1.5, -s * 1.55, sign * s * 2.1, -s * 0.45, sign * s * 0.56, s * 0.05)
        wing.cubicTo(sign * s * 1.9, s * 0.34, sign * s * 1.4, s * 1.15, 0, s * 0.25)
        wing.closeSubpath()
        p.setBrush(QColor(color))
        p.setPen(_pen(QColor(137, 88, 112, 180), 1.6))
        p.drawPath(wing)
        p.setBrush(QColor(255, 242, 235, 150))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(sign * s * 0.95, -s * 0.55), s * 0.33, s * 0.44)
    p.setBrush(QColor('#6b4a59'))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, 1), s * 0.15, s * 0.65)
    p.restore()


def make_portrait(path: str) -> None:
    w, h = 744, 700
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor('#fbd8d2'))
    p = QPainter(img)
    draw_portrait(p, w, h)
    p.end()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    print('portrait:', path, img.size())


def make_app_icon(path_png: str, path_ico: str) -> None:
    from types import SimpleNamespace
    from malyshata.pixel_art import pixel_cat_pixmap, paint_pixel_heart
    from malyshata.cat_style import STYLES

    size = 512
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    for grow, a in ((22, 12), (15, 20), (9, 28)):
        p.setBrush(QColor(63, 35, 57, a))
        p.drawRoundedRect(QRectF(34 - grow, 34 - grow + 14, 444 + grow * 2, 444 + grow * 2), 112 + grow, 112 + grow)
    grad = QLinearGradient(60, 50, 440, 470)
    grad.setColorAt(0.0, QColor('#fff0ec'))
    grad.setColorAt(0.5, QColor('#ffd5e2'))
    grad.setColorAt(1.0, QColor('#f6b9d6'))
    p.setBrush(grad)
    p.setPen(_pen(QColor('#fffaf5'), 13.0))
    p.drawRoundedRect(QRectF(36, 36, 440, 440), 112, 112)
    # пиксельные пятнышки-пиксели на фоне
    p.setPen(Qt.PenStyle.NoPen)
    for gx, gy, cell, alpha in ((122, 118, 20, 46), (154, 150, 12, 32), (391, 385, 24, 40),
                                 (359, 407, 14, 32), (94, 377, 14, 32), (420, 171, 12, 34)):
        p.setBrush(QColor(255, 255, 255, alpha))
        p.drawRect(gx, gy, cell, cell)
    paint_pixel_heart(p, 422, 128, 31, '#ff8fa9')
    paint_pixel_heart(p, 92, 399, 21, '#ffabc1')
    proxy = SimpleNamespace(
        style=STYLES[0], seed=1.37, x=0, y=0, scale=1.0, facing=1, mode='sit', phase=0.0,
        hop_offset=0.0, state_t=0.0, pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0,
        sleep_on_icon=False, look_front_until=999.0, blink_until=-1.0, next_blink_at=99.0,
    )
    pm = pixel_cat_pixmap(proxy, 0.5)
    # Котик в логотипе и на ярлыке должен быть крупным. Раньше вписывался весь
    # холст спрайта вместе с прозрачными полями, и мордочка занимала лишь треть
    # иконки. Теперь обрезаем прозрачные поля по альфа-каналу и вписываем сам
    # рисунок почти во всю внутреннюю площадь (запас 18 px до светлой рамки).
    cat_img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    left, top, right, bottom = cat_img.width(), cat_img.height(), -1, -1
    for yy in range(cat_img.height()):
        for xx in range(cat_img.width()):
            if ((cat_img.pixel(xx, yy) >> 24) & 0xFF) >= 8:
                left = min(left, xx); top = min(top, yy)
                right = max(right, xx); bottom = max(bottom, yy)
    if right <= left or bottom <= top:
        left, top, right, bottom = 0, 0, cat_img.width() - 1, cat_img.height() - 1
    cropped = QPixmap.fromImage(cat_img.copy(left, top, right - left + 1, bottom - top + 1))
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    box = 404.0
    k = min(box / cropped.width(), box / cropped.height())
    tw, th = cropped.width() * k, cropped.height() * k
    p.drawPixmap(QRectF((size - tw) / 2.0, (size - th) / 2.0, tw, th), cropped,
                 QRectF(0, 0, cropped.width(), cropped.height()))
    p.end()
    img.save(path_png)
    print('icon png:', path_png, img.size())
    from PIL import Image
    im = Image.open(path_png).convert('RGBA')
    im.save(path_ico, format='ICO', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('icon ico:', path_ico)


def main() -> None:
    app = QApplication(sys.argv)
    assets = os.path.join(ROOT, 'malyshata', 'assets')
    os.makedirs(assets, exist_ok=True)
    make_portrait(os.path.join(assets, 'default_photo.png'))
    make_app_icon(os.path.join(assets, 'app_icon.png'), os.path.join(assets, 'app_icon.ico'))
    print('fonts:', len(__import__('PySide6.QtGui', fromlist=['QFontDatabase']).QFontDatabase.families()))

if __name__ == '__main__':
    if '--icon-only' in sys.argv:
        # Быстро пересобрать только иконку (и .ico для ярлыка), не трогая портрет.
        _app = QApplication(sys.argv)
        _assets = os.path.join(ROOT, 'malyshata', 'assets')
        make_app_icon(os.path.join(_assets, 'app_icon.png'), os.path.join(_assets, 'app_icon.ico'))
    else:
        main()