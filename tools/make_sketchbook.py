"""Новые концепт-эскизы и покадровые раскадровки белых малышат."""
from __future__ import annotations

import math
import os
import random
import sys
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
if os.name == 'nt':
    os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QApplication

from malyshata.pixel_art import _ART as PIXEL_ART, paint_pixel_zzz
from malyshata.cat_style import STYLES, style_for_slot
from malyshata.theme import draw_heart, draw_sparkle, draw_star_path, font, handwritten
from malyshata.world import World, ROMANTIC_QUOTES

INK = QColor('#5b3f30')
SOFT = QColor('#9a7e6c')
PAPER = QColor('#fcf7ed')
BLUSH = QColor('#ff91ad')


def _pen(color, width, style=Qt.PenStyle.SolidLine):
    p = QPen(QColor(color), width, style, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    return p


def paper_page(w: int, h: int, seed: int = 3) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    bg = QLinearGradient(0, 0, w * 0.25, h)
    bg.setColorAt(0.0, QColor('#fdf8ef'))
    bg.setColorAt(0.55, QColor('#fcf4e8'))
    bg.setColorAt(1.0, QColor('#f8ede1'))
    p0 = QPainter(img)
    p0.fillRect(0, 0, w, h, bg)
    # лёгкая клетка, как в блокноте
    p0.setPen(QPen(QColor(180, 149, 128, 18), 1.0))
    step = 48
    for x in range(90, w - 70, step):
        p0.drawLine(x, 47, x, h - 47)
    for y in range(96, h - 60, step):
        p0.drawLine(59, y, w - 59, y)
    # крапинки бумаги
    rng = random.Random(seed)
    p0.setPen(Qt.PenStyle.NoPen)
    for _ in range(420):
        x, y = rng.uniform(40, w - 40), rng.uniform(40, h - 40)
        p0.setBrush(QColor(141, 103, 76, rng.randint(8, 25)))
        p0.drawEllipse(QPointF(x, y), rng.uniform(0.6, 1.7), rng.uniform(0.6, 1.7))
    # тёплые пятнышки акварели по краям
    for cx, cy, r, col, alpha in ((w - 100, 120, 310, '#ffd8df', 50), (120, h - 110, 300, '#dce5ee', 42),
                                 (w * 0.55, h * 0.38, 380, '#fff1d5', 48)):
        rg = QRadialGradient(cx, cy, r)
        c = QColor(col); c.setAlpha(alpha)
        rg.setColorAt(0.0, c)
        c2 = QColor(col); c2.setAlpha(0)
        rg.setColorAt(1.0, c2)
        p0.setBrush(rg)
        p0.drawEllipse(QPointF(cx, cy), r, r)
    # скетчбук-рамка
    p0.setBrush(Qt.BrushStyle.NoBrush)
    p0.setPen(_pen(QColor('#cdb8a3'), 2.3))
    p0.drawRoundedRect(QRectF(26, 26, w - 52, h - 52), 30, 30)
    p0.setPen(_pen(QColor('#e5d5c5'), 1.3))
    p0.drawRoundedRect(QRectF(38, 38, w - 76, h - 76), 23, 23)
    # скотч в уголках
    for cx, cy, rot, colw in ((140, 40, -6, 116), (w - 150, 40, 5, 116), (60, h - 50, 4, 100), (w - 60, h - 50, -5, 100)):
        p0.save()
        p0.translate(cx, cy)
        p0.rotate(rot)
        p0.setPen(Qt.PenStyle.NoPen)
        p0.setBrush(QColor(236, 207, 167, 145))
        p0.drawRoundedRect(QRectF(-colw / 2, -15, colw, 30), 3, 3)
        p0.setPen(_pen(QColor(255, 250, 231, 125), 1.2))
        for dx in range(-int(colw / 2) + 12, int(colw / 2) - 4, 18):
            p0.drawLine(QPointF(dx, -10), QPointF(dx, 10))
        p0.restore()
    p0.end()
    return img


def dtext(p: QPainter, x: float, y: float, text: str, f: QFont, color=INK, anchor='left'):
    p.save()
    p.setFont(f)
    p.setPen(QColor(color))
    fm = p.fontMetrics()
    tw = fm.horizontalAdvance(text)
    if anchor == 'center':
        x -= tw / 2
    elif anchor == 'right':
        x -= tw
    p.drawText(QPointF(x, y), text)
    p.restore()


def arrow(p: QPainter, pts: list[tuple[float, float]], color=SOFT, width: float = 2.4, dashed: bool = True):
    path = QPainterPath()
    path.moveTo(*pts[0])
    for i in range(1, len(pts)):
        a = pts[i - 1]; b = pts[i]
        path.quadTo((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 12, b[0], b[1])
    p.save()
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = _pen(color, width)
    if dashed:
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setDashPattern([5, 5])
    p.setPen(pen)
    p.drawPath(path)
    a, b = pts[-2], pts[-1]
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    p.translate(*b)
    p.rotate(math.degrees(ang))
    p.setPen(_pen(color, width))
    p.drawLine(QPointF(0, 0), QPointF(-15, -7))
    p.drawLine(QPointF(0, 0), QPointF(-15, 7))
    p.restore()


def proxy(slot: int, mode: str = 'sit', x: float = 0, y: float = 0, scale: float = 1.0,
          facing: int = 1, phase: float = 0.0, **kw):
    d = dict(style=style_for_slot(slot), seed=slot * 1.34 + 0.55, x=x, y=y, scale=scale,
             facing=facing, mode=mode, phase=phase, hop_offset=0.0, state_t=0.0,
             pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False)
    d.update(kw)
    return SimpleNamespace(**d)


def paint_cat(p: QPainter, cat, t: float, *, draw_shadow: bool = True) -> None:
    """Рисует настоящий пиксельный спрайт в точке cat.x/cat.y (низ котика)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    p.translate(cat.x, cat.y + getattr(cat, 'hop_offset', 0.0))
    p.scale(cat.scale * (-1 if getattr(cat, 'facing', 1) < 0 else 1), cat.scale)
    local = SimpleNamespace(**vars(cat))
    local.x = 0; local.y = 0; local.facing = 1; local.scale = 1; local.hop_offset = 0
    PIXEL_ART.draw(p, local, t)
    p.restore()


def paint_zzz(p: QPainter, cat, t: float) -> None:
    paint_pixel_zzz(p, cat, t)


def tag(p: QPainter, x: float, y: float, text: str, accent='#ff91ad', size: float = 18, fg='#5b3f30'):
    f = handwritten(size)
    from PySide6.QtGui import QFontMetricsF
    fm2 = QFontMetricsF(f)
    tw = fm2.horizontalAdvance(text)
    r = QRectF(x - tw / 2 - 17, y - fm2.height() / 2 - 5, tw + 34, fm2.height() + 10)
    p.setBrush(QColor(accent)); p.setPen(Qt.PenStyle.NoPen); p.setOpacity(0.20)
    p.drawRoundedRect(r, 13, 13)
    p.setOpacity(1.0)
    p.setFont(f); p.setPen(QColor(fg))
    p.drawText(QRectF(r.left(), r.top() - 1, r.width(), r.height() + 2), Qt.AlignmentFlag.AlignCenter, text)


def paint_big_cat(p: QPainter, slot: int, x: float, y: float, scale: float = 2.6, *,
                  halo: str | None = None, halo_alpha: int = 130) -> None:
    if halo:
        rg = QRadialGradient(x - 10, y - 115 * scale, 190 * scale)
        c = QColor(halo); c.setAlpha(halo_alpha)
        rg.setColorAt(0.0, c)
        c2 = QColor(halo); c2.setAlpha(0)
        rg.setColorAt(1.0, c2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rg)
        p.drawEllipse(QPointF(x - 5, y - 85 * scale), 155 * scale, 140 * scale)
    cat = proxy(slot, 'sit', x=x, y=y, scale=scale, facing=1, seed=1.6)
    # Для большого концепта рисуем без кэша, чуть увеличенной кистью (масштаб уже в paint_cat).
    paint_cat(p, cat, 1.2)


def make_concept_sheet(path: str) -> None:
    w, h = 1800, 1200
    img = paper_page(w, h, seed=11)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    # Заголовок
    dtext(p, 86, 112, 'МАЛЫШАТА · PIXEL', handwritten(61), INK)
    dtext(p, 88, 156, 'концепт-лист 01  ·  белые пухлые малышата  ·  пиксель-арт 104×104 → ×2', font(22, QFont.Weight.Medium), SOFT)
    draw_heart(p, QPointF(1728, 92), 30, '#ff95b0', INK, 2.2, rotation=10)
    draw_sparkle(p, QPointF(1700, 129), 16, '#f6c866', 12)
    p.setPen(_pen(QColor('#d3baa4'), 2.2))
    p.drawLine(QPointF(86, 177), QPointF(1716, 177))

    # Большой герой слева
    paint_big_cat(p, 0, 388, 880, 2.62, halo='#ffd8df', halo_alpha=170)
    # подпись и стрелки к деталям
    dtext(p, 96, 292, 'пухляш-малыш', handwritten(30), INK)
    arrow(p, [(330, 304), (420, 360), (438, 470)], SOFT, 2.4)
    dtext(p, 494, 376, 'ушки торчком,', handwritten(25), INK)
    dtext(p, 494, 406, 'а внутри — розовый!', handwritten(25), INK)
    arrow(p, [(528, 424), (512, 500), (498, 582)], SOFT, 2.4)
    dtext(p, 92, 985, 'глазки-бусинки', handwritten(24), INK)
    arrow(p, [(236, 960), (288, 788), (337, 632)], SOFT, 2.4)
    dtext(p, 520, 970, 'румянец в точечку', handwritten(24), INK)
    arrow(p, [(540, 946), (516, 810), (467, 684)], SOFT, 2.4)

    # характеры справа
    dtext(p, 920, 238, 'три характера — один вайб', handwritten(29), INK)
    chars = (
        (0, 1010, 'Мия', 'соня и неженка', '#ffd3e1', 'любит спать на значках'),
        (1, 1280, 'Луна', 'мечтательница', '#ded3f5', 'убегает за рыбкой'),
        (2, 1550, 'Тофу', 'обжорка-добряк', '#ffe5b4', 'всегда приходит к миске'),
    )
    for slot, cx, name, sub, ac, note in chars:
        # мягкое цветное пятно за персонажем
        rg = QRadialGradient(cx, 710, 180)
        cc = QColor(ac); cc.setAlpha(45)
        rg.setColorAt(0, cc); cc2 = QColor(ac); cc2.setAlpha(0); rg.setColorAt(1, cc2)
        p.setBrush(rg); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QPointF(cx, 695), 178, 200)
        paint_big_cat(p, slot, cx, 840, 1.52, halo=None)
        dtext(p, cx, 898, name, handwritten(31), INK, 'center')
        tag(p, cx, 935, sub, ac, 18)
        dtext(p, cx, 977, note, handwritten(18), SOFT, 'center')

    # линия-разделитель
    p.setPen(_pen(QColor('#d7c1ab'), 1.8))
    p.drawLine(QPointF(878, 263), QPointF(878, 994))

    # мини-выражения
    p.setPen(_pen(QColor('#d7c1ab'), 1.8))
    p.drawLine(QPointF(876, 1005), QPointF(1716, 1005))
    dtext(p, 916, 1047, 'состояния', handwritten(26), INK)
    states = (('спокойствие', proxy(0, 'sit', seed=1.4), 0.20),
              ('радость', proxy(0, 'sit', seed=1.4, pet_until=999.0), 0.20),
              ('сон', proxy(0, 'sleep', seed=1.4), 0.35),
              ('ой!', proxy(0, 'wake', seed=1.4, hop_offset=-10.0), 0.20),
              ('ням!', proxy(0, 'eat', seed=1.4, phase=1.2), 0.20))
    for i, (lab, cv, tv) in enumerate(states):
        cx = 1010 + i * 144
        p.save()
        p.translate(cx, 1142)
        p.scale(0.47, 0.47)
        local = SimpleNamespace(**vars(cv)); local.x = 0; local.y = 0; local.facing = 1; local.scale = 1
        PIXEL_ART.draw(p, local, tv)
        p.restore()
        dtext(p, cx, 1162, lab, handwritten(17), SOFT, 'center')

    # палитра внизу слева
    dtext(p, 90, 1081, 'палитра', handwritten(25), INK)
    pal = (('#fffef8', 'молоко'), ('#6f4628', 'контур'), ('#ffd3e4', 'ушки'),
           ('#ffb6d0', 'румянец'), ('#eadfd3', 'тень'), ('#e9a0bb', 'язычок'))
    for i, (col, nm) in enumerate(pal):
        x = 92 + i * 114
        p.setBrush(QColor(col)); p.setPen(_pen(INK, 1.8))
        p.drawRoundedRect(QRectF(x, 1105, 62, 37), 11, 11)
        dtext(p, x + 31, 1167, nm, handwritten(16.5), SOFT, 'center')

    # мелкие звёздочки и сердечки-дудлы
    for x, y, s, col in ((742, 300, 18, '#f3c35e'), (824, 438, 12, '#ffb1c8'), (1680, 698, 15, '#f3c35e'),
                         (900, 78, 14, '#f3c35e'), (718, 970, 16, '#ffb3c8'), (1684, 986, 14, '#f3c35e')):
        draw_sparkle(p, QPointF(x, y), s, col, rotation=12)
    draw_heart(p, QPointF(820, 330), 20, '#ffb4c8', rotation=-14)
    draw_heart(p, QPointF(1682, 742), 17, '#ffb4c8', rotation=12)

    dtext(p, 1714, 153, 'малышата от Artisha Studio  ·  лист 1 / 3', handwritten(18), SOFT, 'right')
    p.end()
    img.save(path)
    print('concept:', path)



def _badge(p: QPainter, x: float, y: float, label: str, accent='#ff91ad', r: float = 18.0) -> None:
    p.setBrush(QColor(accent)); p.setPen(Qt.PenStyle.NoPen); p.setOpacity(0.20)
    p.drawEllipse(QPointF(x, y), r, r)
    p.setOpacity(1.0)
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(_pen(accent, 2.0))
    p.drawEllipse(QPointF(x, y), r, r)
    dtext(p, x, y + 6.0, label, font(16, QFont.Weight.Bold), INK, 'center')


def _ground_line(p: QPainter, x1: float, x2: float, y: float) -> None:
    pen = _pen(QColor('#d1bda9'), 1.8)
    pen.setStyle(Qt.PenStyle.DashLine); pen.setDashPattern([2.5, 6.0])
    p.setPen(pen); p.drawLine(QPointF(x1, y), QPointF(x2, y))


def _bubble(p: QPainter, x: float, y: float, text: str, accent='#ff91ad', scale: float = 1.0) -> None:
    from PySide6.QtGui import QFontMetricsF
    f = handwritten(21 * scale)
    fm = QFontMetricsF(f)
    tw = fm.horizontalAdvance(text)
    w = tw + 28 * scale; h = fm.height() + 13 * scale
    rect = QRectF(x - w / 2, y - h, w, h)
    p.save()
    p.setBrush(QColor(255, 252, 245, 246)); p.setPen(_pen(INK, 2.0))
    tail = QPainterPath()
    tail.moveTo(x - 8 * scale, y - 2); tail.lineTo(x - 1, y + 11 * scale); tail.lineTo(x + 8 * scale, y - 2); tail.closeSubpath()
    p.drawPath(tail); p.drawRoundedRect(rect, 13 * scale, 13 * scale)
    p.setBrush(QColor(255, 252, 245, 246)); p.setPen(Qt.PenStyle.NoPen); p.drawPath(tail)
    p.setPen(QColor(INK)); p.setFont(f)
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
    p.setBrush(accent); p.setPen(Qt.PenStyle.NoPen); p.setOpacity(0.22)
    p.drawEllipse(QPointF(rect.left() + 18 * scale, rect.center().y()), 12 * scale, 12 * scale)
    p.restore()


def _puff(p: QPainter, x: float, y: float, s: float = 1.0) -> None:
    p.save(); p.setPen(Qt.PenStyle.NoPen)
    for dx, dy, r, a in ((-20, 0, 9, 34), (-6, -5, 11, 48), (9, 1, 8, 34)):
        p.setBrush(QColor(121, 93, 75, a))
        p.drawEllipse(QPointF(x + dx * s, y + dy * s), r * s, r * 0.68 * s)
    p.restore()


def _cursor_arrow(p: QPainter, x: float, y: float, s: float = 1.15) -> None:
    path = QPainterPath()
    pts = ((0, 0), (0, 22), (6.2, 16.7), (10.6, 26), (14.2, 24.2), (9.8, 15.4), (17.4, 15.2))
    path.moveTo(x + pts[0][0] * s, y + pts[0][1] * s)
    for px, py in pts[1:]:
        path.lineTo(x + px * s, y + py * s)
    path.closeSubpath()
    p.save(); p.setBrush(QColor('#fffdf7')); p.setPen(_pen(INK, 2.3)); p.drawPath(path); p.restore()


def _sheet_header(p: QPainter, w: int, title: str, subtitle: str, sheet: str) -> None:
    dtext(p, 84, 106, title, handwritten(55), INK)
    dtext(p, 86, 145, subtitle, font(22, QFont.Weight.Medium), SOFT)
    dtext(p, 1714, 143, f'малышата от Artisha Studio  ·  лист {sheet}', handwritten(18), SOFT, 'right')
    p.setPen(_pen(QColor('#d3baa4'), 2.0)); p.drawLine(QPointF(82, 164), QPointF(1718, 164))
    draw_heart(p, QPointF(1732, 76), 24, '#ff95b0', INK, 2.0, rotation=10)


def _row_label(p: QPainter, x: float, y: float, num: str, title: str, note: str = '', w: int = 1800) -> None:
    _badge(p, x + 15, y - 11, num, '#ff91ad', 19)
    dtext(p, x + 47, y, title, handwritten(27), INK)
    if note:
        dtext(p, w - 84, y - 1, note, handwritten(19), SOFT, 'right')
    p.setPen(_pen(QColor('#dac6b3'), 1.4))
    p.drawLine(QPointF(x, y + 19), QPointF(w - 84, y + 19))


def make_motion_sheet(path: str) -> None:
    w, h = 1800, 1240
    img = paper_page(w, h, seed=23); p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    _sheet_header(p, w, 'Анимация · движение', 'покадровые эскизы белого пухляша  ·  циклы и переходы состояний', '2 / 3')

    # --- 01 прогулка
    _row_label(p, 82, 218, '01', 'Прогулка', '8 фаз  ·  цикл 0,65 с  ·  лапки по диагонали')
    gy = 448
    _ground_line(p, 100, 1700, gy + 4)
    for i in range(8):
        cx = 176 + i * 194
        c = proxy(0, 'walk', x=cx, y=gy, scale=0.82, facing=1, phase=i * math.tau / 8, seed=1.3)
        paint_cat(p, c, 1.1)
        _badge(p, cx - 64, gy - 126, str(i + 1), '#ff91ad', 15.5)
    arrow(p, [(1614, 277), (1665, 305), (1665, 335)], '#e5a0b0', 2.2)
    dtext(p, 1694, 360, 'хвост', handwritten(18), SOFT, 'center')
    dtext(p, 1694, 385, 'качается', handwritten(18), SOFT, 'center')

    # --- 02 бег и прыжок
    _row_label(p, 82, 528, '02', 'Бег и прыжок-цап', 'ушки назад  ·  тело вытягивается  ·  пыль из-под лап')
    gy = 758
    _ground_line(p, 100, 1700, gy + 4)
    for i in range(6):
        cx = 172 + i * 178
        c = proxy(0, 'chase_cursor', x=cx, y=gy, scale=0.80, facing=1, phase=i * math.tau / 6, seed=2.2)
        c.hop_offset = -4.5 * abs(math.sin(i * math.tau / 6))
        paint_cat(p, c, 1.1)
        _badge(p, cx - 61, gy - 116, str(i + 1), '#efb25c', 15.5)
        if i in (1, 3):
            _puff(p, cx - 62, gy - 4, 0.85)
    for j, (cx, hop, ph) in enumerate(((1300, -13, 0.9), (1535, -20, 1.9))):
        c = proxy(0, 'chase_cursor', x=cx, y=gy, scale=0.86, facing=1, phase=ph, seed=2.2)
        c.hop_offset = hop
        paint_cat(p, c, 1.1)
        _bubble(p, cx + 40, gy - 150 + hop, 'цап!' if j else 'прыг!', '#ff91ad', 0.92)
        _badge(p, cx - 68, gy - 126, str(7 + j), '#efb25c', 15.5)
        _puff(p, cx - 45, gy - 3, 1.0)
    dtext(p, 1420, 793, 'прыжок: 0,30 с', handwritten(18), SOFT, 'center')

    # --- 03 сон → пробуждение → бег
    _row_label(p, 82, 852, '03', 'Сон → «!» → бег', 'тронули соню: 0,34 с на пробуждение, потом 1,3 с бега в сторону от пальца')
    gy = 1120
    _ground_line(p, 100, 1700, gy + 4)
    xs = (250, 505, 748, 985, 1220, 1470)
    # 1 сон
    c = proxy(0, 'sleep', x=xs[0], y=gy, scale=0.86, facing=1, sleep_on_icon=True, seed=1.4)
    paint_cat(p, c, 0.9); paint_zzz(p, c, 0.9)
    _badge(p, xs[0] - 70, gy - 112, '1', '#aa94e8', 15.5)
    # 2–3 пробуждение
    for idx, (xx, tt, hop) in enumerate(((xs[1], 0.20, -13), (xs[2], 0.33, -21)), start=2):
        c = proxy(0, 'wake', x=xx, y=gy, scale=0.86, facing=1, seed=1.4, hop_offset=hop, state_t=tt, state_dur=0.34)
        paint_cat(p, c, 1.1)
        _bubble(p, xx + 46, gy - 143 + hop, '!', '#aa94e8', 0.90)
        _badge(p, xx - 68, gy - 120, str(idx), '#aa94e8', 15.5)
    # 4–5 бег
    for idx, (xx, ph) in enumerate(((xs[3], 0.7), (xs[4], 2.8)), start=4):
        c = proxy(0, 'flee', x=xx, y=gy, scale=0.86, facing=1, seed=1.4, phase=ph, state_t=0.5, state_dur=1.2)
        paint_cat(p, c, 1.1)
        _puff(p, xx - 65, gy - 4, 1.0); _puff(p, xx - 92, gy - 12, 0.72)
        _badge(p, xx - 68, gy - 126, str(idx), '#aa94e8', 15.5)
    # 6 «фух»
    c = proxy(0, 'sit', x=xs[5], y=gy, scale=0.86, facing=1, seed=1.4, pet_until=5.0)
    paint_cat(p, c, 1.0)
    draw_heart(p, QPointF(xs[5] + 50, gy - 128), 14, '#ff95b0', rotation=12)
    draw_heart(p, QPointF(xs[5] + 62, gy - 110), 9, '#ffb4c8', rotation=-10)
    _badge(p, xs[5] - 68, gy - 122, '6', '#aa94e8', 15.5)
    # соединительные стрелки-пунктир
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(p, [(a + 76, gy - 64), (a + 116, gy - 86), (b - 76, gy - 64)], '#bfa48e', 1.8)
    dtext(p, 250, 1180, 'сон', handwritten(21), SOFT, 'center')
    dtext(p, 505, 1180, '«!»', handwritten(21), SOFT, 'center')
    dtext(p, 748, 1180, 'прыжок', handwritten(21), SOFT, 'center')
    dtext(p, 985, 1180, 'бег', handwritten(21), SOFT, 'center')
    dtext(p, 1220, 1180, 'пыль', handwritten(21), SOFT, 'center')
    dtext(p, 1470, 1180, '«фух!»', handwritten(21), SOFT, 'center')

    dtext(p, 1716, 1200, 'МАЛЫШАТА · покадровая раскадровка · часть 2', handwritten(17), SOFT, 'right')
    p.end(); img.save(path); print('motion:', path)


def make_interaction_sheet(path: str) -> None:
    from malyshata.bowl_art import paint_bowl
    from malyshata.fishing_art import paint_fishing
    from malyshata.card_art import paint_card, prepare_photo_cover
    from malyshata.config import default_photo_path
    from malyshata.world import CardState

    w, h = 1800, 1410
    img = paper_page(w, h, seed=31); p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    _sheet_header(p, w, 'Анимация · взаимодействия', 'миски, удочка с рыбкой и романтическая открытка  ·  ключевые фазы', '3 / 3')
    photo = prepare_photo_cover(str(default_photo_path()), width=372, height=350, dpr=1.5)

    # --- 01 корм и водичка
    _row_label(p, 82, 214, '01', 'Корм и водичка', 'миска появляется с пружинкой · котик подбегает, ест или лакает, потом довольно щурится')
    gy = 407
    _ground_line(p, 100, 1700, gy + 5)
    xs = (265, 700, 1135, 1515)
    # 1 — спешит к корму
    bowl = SimpleNamespace(kind='food', x=xs[0] + 75, y=gy, amount=0.9, pop=0.0, ripple_phase=0.4, id=1, born=0, last_used=0)
    paint_bowl(p, bowl, 1.2)
    c = proxy(0, 'walk', x=xs[0] - 45, y=gy, scale=0.86, facing=1, phase=1.3, seed=1.4)
    paint_cat(p, c, 1.2)
    draw_heart(p, QPointF(xs[0] + 36, gy - 104), 12, '#ffafc4', rotation=10)
    _badge(p, xs[0] - 142, gy - 102, '1', '#ff91ad', 15.5)
    dtext(p, xs[0], gy + 33, 'спешит к миске', handwritten(20), SOFT, 'center')
    # 2 — ест
    bowl = SimpleNamespace(kind='food', x=xs[1] + 22, y=gy, amount=0.62, pop=0.0, ripple_phase=1.0, id=2, born=0, last_used=0)
    paint_bowl(p, bowl, 1.2)
    c = proxy(0, 'eat', x=bowl.x - 52, y=gy + 3, scale=0.86, facing=1, phase=1.4, seed=1.4)
    paint_cat(p, c, 1.2)
    _badge(p, xs[1] - 132, gy - 102, '2', '#ff91ad', 15.5)
    dtext(p, xs[1], gy + 33, 'ням-ням', handwritten(20), SOFT, 'center')
    # 3 — пьёт
    bowl = SimpleNamespace(kind='water', x=xs[2] + 22, y=gy, amount=0.64, pop=0.0, ripple_phase=2.2, id=3, born=0, last_used=0)
    paint_bowl(p, bowl, 1.2)
    c = proxy(1, 'drink', x=bowl.x - 52, y=gy + 3, scale=0.86, facing=1, phase=2.0, seed=2.1)
    paint_cat(p, c, 1.2)
    _badge(p, xs[2] - 132, gy - 102, '3', '#76bfe8', 15.5)
    dtext(p, xs[2], gy + 33, 'лакает водичку', handwritten(20), SOFT, 'center')
    # 4 — довольный
    bowl = SimpleNamespace(kind='water', x=xs[3] + 80, y=gy, amount=0.42, pop=0.0, ripple_phase=2.8, id=4, born=0, last_used=0)
    paint_bowl(p, bowl, 1.2)
    c = proxy(2, 'sit', x=xs[3] - 38, y=gy, scale=0.86, facing=1, seed=0.8, pet_until=5.0)
    c.groom_until = -1.0
    paint_cat(p, c, 1.2)
    _badge(p, xs[3] - 128, gy - 102, '4', '#ff91ad', 15.5)
    dtext(p, xs[3], gy + 33, '«ещё!»', handwritten(20), SOFT, 'center')
    for hx, hy, hs in ((xs[3] - 80, gy - 115, 16), (xs[3] + 2, gy - 125, 11), (xs[3] + 40, gy - 90, 9)):
        draw_heart(p, QPointF(hx, hy), hs, '#ff9ab5', rotation=8)

    # --- 02 удочка с рыбкой
    _row_label(p, 82, 512, '02', 'Удочка с рыбкой', 'рыбка живёт на пружинке и правда качается · котик прыгает за ней, когда она близко')
    gy = 770
    _ground_line(p, 100, 1700, gy + 5)
    xs = (225, 655, 1085, 1510)
    labels = ('рыбка манит', 'прыжок-цап', 'разворот', 'поймал!')
    for i, cx in enumerate(xs):
        cursor = QPointF(cx + 60, gy - 214 + (10 if i % 2 else 0))
        anchor = QPointF(cursor.x() - 52, cursor.y() - 18)
        fish = QPointF(anchor.x() + 4 * math.sin(i * 1.7), anchor.y() + 82)
        c = proxy(i % 3, 'chase_toy', x=cx - 80, y=gy, scale=0.86, facing=1, phase=0.8 + i * 1.25, seed=1.5 + i)
        if i == 1:
            c.hop_offset = -15
        paint_cat(p, c, 1.2 + i * 0.23)
        fw = SimpleNamespace(fishing=True, t=2.1 + i * 0.31, cursor=cursor, fish_anchor=anchor, fish_pos=fish,
                             fish_vx=(20 if i == 0 else 170 if i == 3 else -90), fish_kick_until=(10.0 if i == 3 else -100.0))
        paint_fishing(p, fw)
        _cursor_arrow(p, cursor.x(), cursor.y(), 0.95)
        _badge(p, cx - 165, gy - 106, str(i + 1), '#efb25c', 15.5)
        dtext(p, cx - 15, gy + 34, labels[i], handwritten(20), SOFT, 'center')
        if i == 3:
            draw_sparkle(p, QPointF(fish.x() - 20, fish.y() - 35), 14, '#ffe18b', 12)
            draw_heart(p, QPointF(cx - 135, gy - 140), 12, '#ff9ab5', rotation=8)

    # --- 03 романтическая открытка
    _row_label(p, 82, 868, '03', 'Романтическая открытка', 'котик прибегает к краю, тянет открытку за ленточку, ставит её в центр — и она ждёт своего крестика')
    xs = (330, 885, 1450)
    # 1 — за открыткой
    c = proxy(0, 'fetch_card', x=xs[0] + 63, y=1208, scale=0.92, facing=1, phase=1.6, seed=1.4)
    paint_cat(p, c, 1.2)
    _bubble(p, xs[0] + 108, 1030, 'за открыткой!', '#ff91ad', 0.95)
    _badge(p, xs[0] - 110, 1090, '1', '#aa94e8', 15.5)
    dtext(p, xs[0], 1318, 'бежит к краю экрана', handwritten(20), SOFT, 'center')
    # 2 — тянет
    cw, ch = 270, 355
    card2 = CardState(phase='pulling', x=xs[1] - 8, y=922, w=cw, h=ch, target_x=xs[1] - cw / 2,
                      target_y=922, quote_idx=0, side=1, carrier_id=1, state_t=1.6)
    cat_x = card2.x - 28; cat_y = card2.y + ch * 0.77
    c = proxy(1, 'pull_card', x=cat_x, y=cat_y, scale=0.88, facing=-1, phase=2.2, seed=2.0)
    paint_cat(p, c, 1.2)
    rope = QPainterPath(); rope.moveTo(card2.x + 10, card2.y + ch * 0.61)
    rope.quadTo((card2.x + cat_x) / 2, card2.y + ch * 0.68, cat_x - 20, cat_y - 60);
    p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(_pen(INK, 4.6)); p.drawPath(rope)
    p.setPen(_pen(QColor('#f5c985'), 2.3)); p.drawPath(rope)
    draw_heart(p, QPointF(card2.x + 10, card2.y + ch * 0.61 + 3), 15, '#ff97b1', INK, 1.8, rotation=8)
    paint_card(p, card2, photo, 2.2)
    _badge(p, xs[1] - 182, 1090, '2', '#aa94e8', 15.5)
    dtext(p, xs[1], 1318, 'тянет за ленточку', handwritten(20), SOFT, 'center')
    # 3 — готова
    cw, ch = 286, 375
    card3 = CardState(phase='settled', x=xs[2] - cw / 2, y=898, w=cw, h=ch, target_x=xs[2] - cw / 2,
                      target_y=898, quote_idx=0, side=1, carrier_id=1, settle_t=0.0)
    c = proxy(0, 'sit', x=xs[2] - cw / 2 - 64, y=1247, scale=0.82, facing=1, seed=1.4)
    paint_cat(p, c, 2.6)
    paint_card(p, card3, photo, 4.0)
    _badge(p, xs[2] - 246, 1090, '3', '#efb25c', 15.5)
    dtext(p, xs[2], 1318, 'готова! крестик — закрыть', handwritten(20), SOFT, 'center')
    for hx, hy, hs in ((xs[2] - 160, 935, 16), (xs[2] + 160, 950, 11), (xs[2] + 180, 980, 8)):
        draw_heart(p, QPointF(hx, hy), hs, '#ff9ab5', rotation=8)
    draw_sparkle(p, QPointF(xs[2] - 182, 973), 15, '#f4c664', 12)

    dtext(p, 1716, 1356, 'МАЛЫШАТА · покадровая раскадровка · часть 3', handwritten(17), SOFT, 'right')
    p.end(); img.save(path); print('interaction:', path)


def make_sheets() -> None:
    out = os.path.join(ROOT, 'screenshots')
    os.makedirs(out, exist_ok=True)
    make_concept_sheet(os.path.join(out, 'concept_sheet.png'))
    make_motion_sheet(os.path.join(out, 'animation_sketchbook_1.png'))
    make_interaction_sheet(os.path.join(out, 'animation_sketchbook_2.png'))


def main() -> None:
    app = QApplication(sys.argv)
    make_sheets()


if __name__ == '__main__':
    main()
