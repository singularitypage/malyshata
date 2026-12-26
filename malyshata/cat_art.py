"""Векторная мультяшная анимация пухлых малышат с разными шубками."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen

from .cat_style import CatStyle
from .theme import draw_heart, draw_sparkle, draw_star_path, lighten

# Тёплый коричневый контур — как на референсах.
INK = QColor('#65412e')
INK_SOFT = QColor('#987767')


def _pen(color: QColor | str, width: float, alpha: int | None = None) -> QPen:
    c = QColor(color) if isinstance(color, str) else QColor(color)
    if alpha is not None:
        c.setAlpha(alpha)
    return QPen(c, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _ellipse(cx: float, cy: float, rx: float, ry: float) -> QRectF:
    return QRectF(cx - rx, cy - ry, rx * 2, ry * 2)


def _no_pen(p: QPainter) -> None:
    p.setPen(QPen(Qt.PenStyle.NoPen))


# ---------------------------------------------------------------------------
# Ушки, широкая мордочка и простые глазки-бусинки
# ---------------------------------------------------------------------------

def _ear_outer(width: float, length: float, bend: float) -> QPainterPath:
    """Короткое округлое ушко-треугольничек в стиле референсов."""
    w, h = width, length
    path = QPainterPath()
    path.moveTo(-w * 0.48, 3)
    path.cubicTo(-w * 0.65, -h * 0.22, -w * 0.42, -h * 0.70, -w * 0.22, -h * 0.90)
    path.cubicTo(-w * 0.10, -h * 1.01, w * 0.16, -h * 1.02, w * 0.25, -h * 0.89)
    path.cubicTo(w * 0.46, -h * 0.68, w * 0.67, -h * 0.25, w * 0.48, 3)
    path.quadTo(0, 7, -w * 0.48, 3)
    path.closeSubpath()
    return path


def _draw_ear(p: QPainter, style: CatStyle, root: QPointF, angle: float,
              length: float = 29, width: float = 27, bend: float = 0.0) -> None:
    p.save()
    p.translate(root)
    p.rotate(angle)
    outer = _ear_outer(width, length, bend)
    p.setBrush(QColor(style.ear_base))
    p.setPen(_pen(INK, 3.0))
    p.drawPath(outer)
    inner = _ear_outer(width * 0.53, max(12.0, length - 8.0), bend * 0.4)
    p.save()
    p.translate(0, -2.6)
    p.setBrush(QColor(style.ear_inner))
    p.setPen(_pen(lighten(QColor(style.ear_inner), 108), 1.0, 150))
    p.drawPath(inner)
    p.setBrush(QColor(255, 255, 255, 55))
    _no_pen(p)
    p.drawEllipse(QRectF(-width * 0.10, -length * 0.66, width * 0.11, length * 0.27))
    p.restore()
    p.restore()


def _head_path() -> QPainterPath:
    """Круглая кошачья мордочка с мягкими щёчками — без «маски»."""
    path = QPainterPath()
    path.moveTo(0, -34)
    path.cubicTo(18, -34, 31, -26, 35, -10)
    path.cubicTo(38, -1, 37, 10, 32, 20)
    path.cubicTo(25, 30, 14, 34, 0, 34)
    path.cubicTo(-14, 34, -25, 30, -32, 20)
    path.cubicTo(-37, 10, -38, -1, -35, -10)
    path.cubicTo(-31, -26, -18, -34, 0, -34)
    path.closeSubpath()
    return path


def _face_patch(style: CatStyle) -> QPainterPath:
    # Цветные пятна теперь рисуются отдельными узорами ниже.
    return QPainterPath()


def _crescent_path(cx: float, cy: float, r: float) -> QPainterPath:
    outer = QPainterPath()
    outer.addEllipse(_ellipse(cx, cy, r, r))
    cut = QPainterPath()
    cut.addEllipse(_ellipse(cx + r * 0.40, cy - r * 0.30, r * 0.86, r * 0.86))
    return outer.subtracted(cut)


def _draw_head_pattern(p: QPainter, style: CatStyle) -> None:
    """Узор шубки на мордочке. Вызывается внутри клипа головы, до глаз и носа."""
    kind = style.pattern
    if kind == 'none':
        return
    pc, pc2 = QColor(style.pattern_color), QColor(style.pattern_color2)
    p.save()
    p.setOpacity(1.0)
    if kind == 'tabby':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pc, 4.0, 205))
        for xt, xb in ((-12.0, -8.0), (0.0, 0.0), (12.0, 8.0)):
            path = QPainterPath()
            path.moveTo(xt, -34.0)
            path.cubicTo(xt, -28.0, xb, -24.0, xb, -14.0)
            p.drawPath(path)
        for sign in (-1, 1):
            for yy in (-8.0, 0.0, 8.0):
                path = QPainterPath()
                path.moveTo(sign * 40.0, yy - 1.0)
                path.quadTo(sign * 33.0, yy + 1.0, sign * 25.0, yy + 3.0)
                p.drawPath(path)
    elif kind == 'spots':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        for cx, cy, rx, ry in ((-21.0, -20.0, 8.5, 7.8), (17.0, -24.0, 7.2, 6.0),
                              (-5.0, -29.0, 3.8, 3.2), (29.0, -4.0, 5.0, 5.5),
                              (-29.0, 7.0, 4.5, 4.0), (22.0, 17.0, 4.0, 3.5)):
            p.drawEllipse(_ellipse(cx, cy, rx, ry))
        p.setBrush(pc2)
        for cx, cy, rx, ry in ((-30.0, -9.0, 2.6, 2.4), (9.0, -29.0, 2.4, 2.2), (31.0, 16.0, 2.8, 2.6)):
            p.drawEllipse(_ellipse(cx, cy, rx, ry))
    elif kind == 'patches':
        p.setBrush(pc)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_ellipse(-20.0, -19.0, 18.0, 16.5))
        p.drawEllipse(_ellipse(26.0, 7.0, 9.0, 8.5))
        p.setBrush(pc2)
        p.drawEllipse(_ellipse(-29.0, 17.0, 5.5, 4.5))
    elif kind == 'tuxedo':
        # Белая манишка-мордочка и маленькая звёздочка на лбу.
        p.setBrush(pc)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(_ellipse(0.0, 23.0, 25.5, 17.0))
        p.drawEllipse(_ellipse(0.0, 10.0, 9.0, 13.5))
        p.drawEllipse(_ellipse(-21.0, -24.0, 5.7, 7.4))
    elif kind == 'calico':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        p.drawEllipse(_ellipse(-21.0, -22.0, 17.0, 15.0))
        p.drawEllipse(_ellipse(24.0, 18.0, 8.0, 7.0))
        p.setBrush(pc2)
        p.drawEllipse(_ellipse(20.0, -24.0, 15.0, 12.0))
        p.drawEllipse(_ellipse(-27.0, 12.0, 6.0, 5.0))
    elif kind == 'moons':
        p.setBrush(pc)
        p.setPen(Qt.PenStyle.NoPen)
        for cx, cy, rr in ((-19.0, -18.0, 8.8), (17.0, -22.0, 5.8), (27.0, 7.0, 3.8), (-29.0, 10.0, 3.1)):
            p.drawPath(_crescent_path(cx, cy, rr))
        p.setBrush(pc2)
        for cx, cy, rr in ((-31.0, -8.0, 1.7), (4.0, -29.0, 1.9), (29.0, -8.0, 1.5)):
            p.drawEllipse(_ellipse(cx, cy, rr, rr))
    p.restore()


def _draw_body_pattern(p: QPainter, style: CatStyle, cx: float, cy: float, rx: float, ry: float) -> None:
    """Узор на туловище (вызывается внутри клипа тела)."""
    kind = style.pattern
    if kind == 'none' or rx <= 0 or ry <= 0:
        return
    pc, pc2 = QColor(style.pattern_color), QColor(style.pattern_color2)
    p.save()
    p.setOpacity(1.0)
    if kind == 'tabby':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pc, 4.2, 180))
        for i in range(4):
            yy = cy - ry * 0.45 + ry * 0.30 * i
            path = QPainterPath()
            path.moveTo(cx - rx * 1.15, yy + ry * 0.05)
            path.cubicTo(cx - rx * 0.42, yy - ry * 0.22, cx + rx * 0.22, yy + ry * 0.20, cx + rx * 1.15, yy - ry * 0.03)
            p.drawPath(path)
    elif kind == 'spots':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        for fx, fy, sw, sh in ((-0.56, -0.24, 0.18, 0.18), (0.12, -0.55, 0.16, 0.15),
                               (-0.05, 0.30, 0.22, 0.17), (0.55, 0.12, 0.15, 0.14),
                               (-0.55, 0.43, 0.09, 0.09)):
            p.drawEllipse(_ellipse(cx + rx * fx, cy + ry * fy, rx * sw, ry * sh))
    elif kind == 'patches':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        p.drawEllipse(_ellipse(cx - rx * 0.45, cy - ry * 0.20, rx * 0.50, ry * 0.56))
        p.drawEllipse(_ellipse(cx + rx * 0.33, cy + ry * 0.24, rx * 0.24, ry * 0.30))
        p.setBrush(pc2)
        p.drawEllipse(_ellipse(cx + rx * 0.52, cy - ry * 0.38, rx * 0.16, ry * 0.19))
    elif kind == 'tuxedo':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        p.drawEllipse(_ellipse(cx + rx * 0.32, cy + ry * 0.10, rx * 0.44, ry * 0.62))
        p.drawEllipse(_ellipse(cx + rx * 0.05, cy - ry * 0.16, rx * 0.25, ry * 0.32))
    elif kind == 'calico':
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(pc)
        p.drawEllipse(_ellipse(cx - rx * 0.42, cy - ry * 0.16, rx * 0.50, ry * 0.52))
        p.drawEllipse(_ellipse(cx + rx * 0.15, cy + ry * 0.33, rx * 0.24, ry * 0.25))
        p.setBrush(pc2)
        p.drawEllipse(_ellipse(cx + rx * 0.26, cy + ry * 0.02, rx * 0.34, ry * 0.44))
    elif kind == 'moons':
        p.setBrush(pc)
        p.setPen(Qt.PenStyle.NoPen)
        for fx, fy, rr in ((-0.35, -0.05, 0.30), (0.30, -0.35, 0.20), (0.28, 0.35, 0.15)):
            p.drawPath(_crescent_path(cx + rx * fx, cy + ry * fy, rr * min(rx, ry)))
    p.restore()


def _draw_tail_pattern(p: QPainter, path: QPainterPath, style: CatStyle, width: float) -> None:
    """Полоски/пятнышки прямо на хвосте, не выходящие за контур."""
    kind = style.pattern
    if kind == 'none' or path.isEmpty():
        return
    pc, pc2 = QColor(style.pattern_color), QColor(style.pattern_color2)
    stroker = QPainterPathStroker()
    stroker.setWidth(max(4.0, width - 2.5))
    stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.save()
    p.setClipPath(stroker.createStroke(path))
    p.setOpacity(1.0)
    if kind == 'tabby':
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(pc, 3.8, 205))
        for t in (0.30, 0.49, 0.68, 0.86):
            pt = path.pointAtPercent(t)
            a = path.pointAtPercent(max(0.0, t - 0.02))
            b = path.pointAtPercent(min(1.0, t + 0.02))
            p.save()
            p.translate(pt)
            p.rotate(math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x())))
            p.drawLine(QPointF(0.0, -width * 0.8), QPointF(0.0, width * 0.8))
            p.restore()
    else:
        p.setPen(Qt.PenStyle.NoPen)
        for i, t in enumerate((0.28, 0.50, 0.72, 0.90)):
            pt = path.pointAtPercent(t)
            if kind == 'moons':
                p.setBrush(pc)
                p.drawPath(_crescent_path(pt.x(), pt.y(), width * 0.28))
            else:
                p.setBrush(pc if i % 2 == 0 else pc2) if kind == 'calico' else p.setBrush(pc)
                p.drawEllipse(_ellipse(pt.x(), pt.y(), width * 0.30, width * 0.28))
    p.restore()

def _draw_eye(p: QPainter, cx: float, cy: float, state: str, style: CatStyle,
              near: bool = True) -> None:
    """Глазки-бусинки: тёплые карие точки, дуги и сонные чёрточки."""
    if state == "happy":
        path = QPainterPath()
        path.moveTo(cx - 6.2, cy + 2.0)
        path.quadTo(cx, cy - 6.4, cx + 6.2, cy + 2.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 3.2))
        p.drawPath(path)
        return
    if state == "sleep":
        path = QPainterPath()
        path.moveTo(cx - 5.4, cy - 0.4)
        path.quadTo(cx, cy + 3.6, cx + 5.4, cy - 0.4)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 3.0))
        p.drawPath(path)
        return
    if state == "blink":
        path = QPainterPath()
        path.moveTo(cx - 5.4, cy + 1.0)
        path.quadTo(cx, cy + 2.8, cx + 5.4, cy + 1.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 3.0))
        p.drawPath(path)
        return
    if state == "wide":
        p.setBrush(QColor("#fffefa"))
        p.setPen(_pen(INK, 2.7))
        p.drawEllipse(_ellipse(cx, cy - 0.5, 8.2, 9.6))
        p.setBrush(QColor(style.eye))
        _no_pen(p)
        p.drawEllipse(_ellipse(cx + 0.7, cy - 0.1, 3.5, 4.3))
        p.setBrush(QColor(255, 255, 255, 240))
        p.drawEllipse(_ellipse(cx + 1.7, cy - 1.8, 1.25, 1.45))
        return
    # Большой круглый кошачий глаз с чистым белым бликом (без розовых пикселей).
    p.setBrush(QColor(style.eye))
    _no_pen(p)
    p.drawEllipse(_ellipse(cx, cy, 5.05, 6.05))
    p.setBrush(QColor("#fffdf8"))
    p.drawEllipse(_ellipse(cx - 1.75, cy - 2.45, 1.80, 2.00))
    p.drawEllipse(_ellipse(cx + 1.9, cy + 2.45, 0.82, 0.95))


def _draw_charm(p: QPainter, style: CatStyle, cx: float, cy: float, size: float = 7.4) -> None:
    """Маленький аксессуар-заколка, по которому узнаётся характер."""
    kind = style.accessory
    ac = QColor(style.accent)
    if kind == "heart":
        draw_heart(p, QPointF(cx, cy), size * 1.55, ac, INK, 1.8)
    elif kind == "star":
        p.setBrush(ac)
        p.setPen(_pen(INK, 1.8))
        p.drawPath(draw_star_path(cx, cy, size))
    elif kind == "bell":
        p.setBrush(ac)
        p.setPen(_pen(INK, 2.0))
        p.drawEllipse(_ellipse(cx, cy + 0.8, size * 0.82, size * 0.88))
        p.setBrush(QColor(255, 255, 255, 80))
        _no_pen(p)
        p.drawEllipse(_ellipse(cx - size * 0.25, cy - size * 0.2, size * 0.20, size * 0.28))
        p.setBrush(INK)
        p.drawEllipse(_ellipse(cx, cy + size * 0.50, 1.25, 1.25))
        p.setPen(_pen(INK, 1.4))
        p.drawLine(QPointF(cx - size * 0.4, cy + size * 0.4), QPointF(cx + size * 0.4, cy + size * 0.4))
    elif kind == "flower":
        for i in range(5):
            a = -math.pi / 2 + i * 2 * math.pi / 5
            p.setBrush(QColor("#fffdf1"))
            p.setPen(_pen(INK, 1.3))
            p.drawEllipse(_ellipse(cx + math.cos(a) * size * 0.55, cy + math.sin(a) * size * 0.55, size * 0.50, size * 0.50))
        p.setBrush(ac)
        p.setPen(_pen(INK, 1.4))
        p.drawEllipse(_ellipse(cx, cy, size * 0.42, size * 0.42))
    elif kind == "moon":
        p.setBrush(ac)
        p.setPen(_pen(INK, 1.8))
        path = QPainterPath()
        path.moveTo(cx + size * 0.35, cy - size * 0.8)
        path.cubicTo(cx - size * 0.9, cy - size * 0.5, cx - size * 0.9, cy + size * 0.6, cx + size * 0.35, cy + size * 0.8)
        path.cubicTo(cx - size * 0.22, cy + size * 0.2, cx - size * 0.22, cy - size * 0.2, cx + size * 0.35, cy - size * 0.8)
        path.closeSubpath()
        p.drawPath(path)
    else:  # bow
        for sign in (-1, 1):
            path = QPainterPath()
            path.moveTo(cx, cy)
            path.cubicTo(cx + sign * size * 1.25, cy - size, cx + sign * size * 1.38, cy + size * 0.85, cx, cy + size * 0.15)
            path.closeSubpath()
            p.setBrush(ac)
            p.setPen(_pen(INK, 1.8))
            p.drawPath(path)
        p.setBrush(QColor("#fff8e5"))
        p.setPen(_pen(INK, 1.7))
        p.drawEllipse(_ellipse(cx, cy + size * 0.05, size * 0.38, size * 0.42))


def _draw_bandana(p: QPainter, style: CatStyle, cx: float, cy: float, scale: float = 1.0) -> None:
    # Шейные платочки убраны: узор шубки говорит сам за себя.
    return


def draw_head(p: QPainter, style: CatStyle, *, cx: float, cy: float, t: float, seed: float,
              tilt: float = 0.0, eyes: str = "open", mouth: str = "closed",
              ear_l: float = -12.0, ear_r: float = 12.0, ear_len: float = 56.0,
              ear_sway: float = 2.6, tongue: bool = False, sparkles: bool = False,
              blush_boost: float = 0.0) -> None:
    p.save()
    p.translate(cx, cy)
    p.rotate(tilt)

    # Ушки стали короткими и округлыми; старые вызовы с длиной 52–58 подстраиваются.
    short_len = max(20.0, min(29.5, float(ear_len) * 0.52))
    sway = math.sin(t * 2.35 + seed * 1.7) * ear_sway
    _draw_ear(p, style, QPointF(-22.0, -23.0), ear_l + sway * 0.70, short_len, 27.0, -3.0)
    _draw_ear(p, style, QPointF(21.0, -24.0), ear_r + sway, short_len, 27.0, 3.2)

    head = _head_path()
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(head)

    # Лёгкая бежевая тень внизу и мягкий блик — как на референсах.
    p.save()
    p.setClipPath(head)
    shade_grad = QLinearGradient(0, 10, 0, 35)
    shade_grad.setColorAt(0.0, QColor(style.shade).lighter(103))
    shade_grad.setColorAt(1.0, QColor(style.shade))
    p.setOpacity(0.58)
    p.setBrush(shade_grad)
    _no_pen(p)
    p.drawEllipse(_ellipse(0, 34, 35, 17))
    p.setOpacity(1.0)
    p.setBrush(QColor(255, 255, 255, 74))
    p.drawEllipse(QRectF(-24, -30, 26, 8))
    # мягкие подушечки-щёчки вокруг носика — придают объём живой мордочке
    p.setOpacity(0.55)
    p.setBrush(QColor(style.shade))
    p.drawEllipse(_ellipse(-6.5, 13.0, 6.6, 5.7))
    p.drawEllipse(_ellipse(6.5, 13.0, 6.6, 5.7))
    p.setOpacity(1.0)
    _draw_head_pattern(p, style)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.15))
    p.drawPath(head)

    # Румянец с маленькими розовыми точками — по бокам круглых щёчек.
    blush_alpha = int(72 + 44 * blush_boost)
    p.setBrush(QColor(255, 160, 189, blush_alpha))
    _no_pen(p)
    p.drawEllipse(_ellipse(-24.0, 12.5, 8.4, 5.2))
    p.drawEllipse(_ellipse(24.0, 12.5, 8.4, 5.2))
    for bx in (-27.0, -24.0, -21.0, 21.0, 24.0, 27.0):
        p.setBrush(QColor(255, 125, 161, min(200, 125 + int(28 * blush_boost))))
        p.drawEllipse(_ellipse(bx, 13.3 + (abs(bx) % 2.0) * 0.7, 0.95, 0.95))

    # Глазки-бусинки
    eye_state = eyes
    if eye_state == "open" and not sparkles:
        blink = ((t + seed * 1.93) % 4.35) < 0.13
        if blink:
            eye_state = "blink"
    _draw_eye(p, -14.5, -2.0, eye_state, style, near=False)
    _draw_eye(p, 14.5, -2.0, eye_state, style, near=True)

    # Крошечный розовый носик и ротик «w»
    nx, ny = 0.0, 7.7
    nose = QPainterPath()
    nose.moveTo(nx - 3.2, ny - 1.5)
    nose.quadTo(nx, ny - 3.3, nx + 3.2, ny - 1.5)
    nose.quadTo(nx + 2.8, ny + 1.5, nx, ny + 2.7)
    nose.quadTo(nx - 2.8, ny + 1.5, nx - 3.2, ny - 1.5)
    nose.closeSubpath()
    p.setBrush(QColor("#ff9ab5"))
    p.setPen(_pen(QColor(INK.red(), INK.green(), INK.blue(), 150), 1.2))
    p.drawPath(nose)
    p.setBrush(QColor("#fffdf8"))
    _no_pen(p)
    p.drawEllipse(_ellipse(nx - 1.0, ny - 0.9, 1.0, 0.7))

    if mouth in ("open", "yawn"):
        mh = 5.0 if mouth == "open" else 7.0
        p.setBrush(QColor("#7e4853"))
        p.setPen(_pen(INK, 2.0))
        p.drawEllipse(_ellipse(nx, ny + 8.5, 3.8, mh))
        p.setBrush(QColor("#ffa0b7"))
        _no_pen(p)
        p.drawEllipse(_ellipse(nx, ny + 9.4, 2.3, min(3.5, mh - 1.8)))
    elif mouth == "drink":
        p.setBrush(QColor("#ff9ab3"))
        p.setPen(_pen(INK, 1.9))
        tongue = QPainterPath()
        tongue.moveTo(nx - 2.4, ny + 4.2)
        tongue.quadTo(nx, ny + 13.6, nx + 2.4, ny + 4.2)
        tongue.closeSubpath()
        p.drawPath(tongue)
        p.setPen(_pen(INK_SOFT, 1.2))
        p.drawLine(QPointF(nx, ny + 7.0), QPointF(nx, ny + 10.0))
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 2.2))
        p.drawLine(QPointF(nx, ny + 2.7), QPointF(nx, ny + 5.4))
        left = QPainterPath()
        left.moveTo(nx, ny + 5.4)
        left.quadTo(nx - 3.0, ny + 8.8, nx - 5.8, ny + 6.4)
        right = QPainterPath()
        right.moveTo(nx, ny + 5.4)
        right.quadTo(nx + 3.0, ny + 8.8, nx + 5.8, ny + 6.4)
        p.drawPath(left)
        p.drawPath(right)
        if tongue:
            p.setBrush(QColor("#ff9ab5"))
            p.setPen(_pen(INK_SOFT, 1.3))
            p.drawEllipse(_ellipse(nx + 1.0, ny + 8.2, 2.0, 2.5))

    if sparkles:
        draw_sparkle(p, QPointF(-27, -15), 9.0, "#ffe38d", rotation=10)
        draw_sparkle(p, QPointF(31, -8), 5.0, "#fff2b8", rotation=-12)

    p.restore()


# ---------------------------------------------------------------------------
# Общие детали тела
# ---------------------------------------------------------------------------

def _draw_leg(p: QPainter, hx: float, hy: float, fx: float, fy: float, fill: QColor | str,
              width: float = 11.0, toes: bool = True) -> None:
    path = QPainterPath()
    path.moveTo(hx, hy)
    c1x, c1y = hx * 0.62 + fx * 0.38, hy * 0.50 + fy * 0.50
    path.quadTo(c1x, c1y, fx, fy)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, width + 3.6))
    p.drawPath(path)
    p.setPen(_pen(fill, width))
    p.drawPath(path)
    p.setBrush(QColor(fill))
    p.setPen(_pen(INK, 2.3))
    p.drawEllipse(_ellipse(fx + 1.0, fy + 0.2, width * 0.83, max(4.3, width * 0.42)))
    if toes:
        p.setPen(_pen(INK_SOFT, 1.3, 150))
        p.drawLine(QPointF(fx + width * 0.60, fy - 0.4), QPointF(fx + width * 0.72, fy + 2.0))
        p.drawLine(QPointF(fx + width * 0.28, fy + 0.8), QPointF(fx + width * 0.35, fy + 3.1))


def _stroke_tail(p: QPainter, path: QPainterPath, style: CatStyle, tip: QPointF,
                 width: float = 13.2) -> None:
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, width + 4.6))
    p.drawPath(path)
    p.setPen(_pen(QColor(style.base), width))
    p.drawPath(path)
    _draw_tail_pattern(p, path, style, width)
    p.setBrush(QColor(style.patch))
    p.setPen(_pen(INK, 2.5))
    p.drawEllipse(_ellipse(tip.x(), tip.y(), width * 0.53, width * 0.56))
    p.setBrush(QColor(255, 255, 255, 47))
    _no_pen(p)
    p.drawEllipse(_ellipse(tip.x() - 2.0, tip.y() - 2.4, width * 0.20, width * 0.16))


def _tail_path(style: CatStyle, mode: str, t: float, seed: float, bob: float = 0.0) -> tuple[QPainterPath, QPointF]:
    path = QPainterPath()
    fast = mode in ("flee", "chase_cursor", "chase_toy", "fetch_card")
    if fast:
        wig = math.sin(t * 9.0 + seed) * 4.5
        path.moveTo(-25, -58 + bob)
        path.cubicTo(-44, -62 + bob, -62, -58 + bob + wig, -82, -72 + bob + wig)
        return path, QPointF(-82, -72 + bob + wig)
    if mode in ("walk", "to_food", "to_water", "pull_card"):
        wig = math.sin(t * 4.3 + seed) * 5.0
    else:
        wig = math.sin(t * 2.2 + seed) * 5.5
    path.moveTo(-26, -57 + bob)
    path.cubicTo(-48, -50 + bob, -70, -62 + bob, -64 + wig * 0.45, -87 + bob + wig)
    path.quadTo(-62 + wig * 0.55, -94 + bob + wig, -55 + wig * 0.75, -90 + bob + wig)
    return path, QPointF(-55 + wig * 0.75, -90 + bob + wig)


# ---------------------------------------------------------------------------
# Четвероногие позы: прогулка, бег, еда, перенос открытки
# ---------------------------------------------------------------------------

def _draw_quadruped(p: QPainter, style: CatStyle, t: float, seed: float, mode: str,
                    phase: float, *, pet: bool = False, sparkle_eyes: bool = False,
                    tongue: bool = False, happy_eyes: bool = False) -> None:
    fast = mode in ("flee", "chase_cursor", "chase_toy", "fetch_card")
    walking = mode in ("walk", "to_food", "to_water", "pull_card", "drag_icon") or fast
    if fast:
        amp, lift_amp, step_w = 20.0, 12.0, 1.0
    elif walking:
        amp, lift_amp, step_w = 10.5, 5.0, 1.0
    else:
        amp, lift_amp, step_w = 0.0, 0.0, 0.0
    bob = 0.0
    if fast:
        bob = -5.0 * abs(math.sin(phase))
    elif walking:
        bob = -1.8 * abs(math.sin(phase))
    elif pet:
        bob = -1.2 + 1.2 * math.sin(t * 5.0 + seed)
    body_cy = -54.0 + bob

    # Хвост (позади всего)
    tail, tip = _tail_path(style, mode, t, seed, bob)
    _stroke_tail(p, tail, style, tip)

    # Лапы: дальние — чуть темнее, ближние — основного цвета
    legs = (
        ("far", -28.0, -19.0, 0.0),
        ("far", 8.0, 15.0, math.pi),
        ("near", -18.0, -25.0, math.pi),
        ("near", 20.0, 22.0, 0.0),
    )
    # Порядок: дальние задняя, передняя; ближние задняя, передняя
    for which, hip_x, foot_x, off in legs:
        if fast:
            dx = amp * math.sin(phase + off)
            lift = max(0.0, math.cos(phase + off)) * lift_amp
        elif walking:
            dx = amp * math.sin(phase + off)
            lift = max(0.0, math.cos(phase + off)) * lift_amp
        else:
            dx, lift = 0.0, 0.0
        fy = -3.0 - lift
        far = which == "far"
        _draw_leg(p, hip_x, -35 + bob * 0.6, foot_x + dx, fy,
                  style.shade if far else style.base, 10.2 if far else 11.2)

    # Туловище
    body = QPainterPath()
    if fast:
        body.addEllipse(_ellipse(0, body_cy, 38.0, 25.0))
    else:
        body.addEllipse(_ellipse(0, body_cy, 36.0, 26.5))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setBrush(QColor(style.shade))
    p.setOpacity(0.65)
    p.drawEllipse(_ellipse(-2, body_cy + 27, 38, 12))
    p.setOpacity(1.0)
    p.setBrush(QColor(255, 255, 255, 95 if style.key != "tofu" else 70))
    p.drawEllipse(_ellipse(14, body_cy + 9, 22, 14))
    _draw_body_pattern(p, style, 0.0, body_cy, 37.0, 26.0)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.2))
    p.drawPath(body)

    # Косынка
    _draw_bandana(p, style, 25.0, body_cy - 11.5, 1.0)

    # Голова (наклон вперёд, когда тянет открытку)
    lean = -6.0 if mode == "pull_card" else (5.0 if (fast or mode == "drag_icon") else 0.0)
    head_tilt = (lean + 4.0 * math.sin(t * 1.6 + seed)) if walking else 2.5 * math.sin(t * 1.2 + seed) * 0.5
    # Бег: обычные круглые глазки с бликами — никаких безумных «широких» глаз.
    eyes = "happy" if (pet or happy_eyes) else "open"
    if mode == "pull_card":
        eyes = "open"  # упорно тянет, глаза открыты
    ear_l, ear_r, ear_len = (-30.0, -15.0, 55.0) if fast else ((-12.0, 6.0, 56.0) if mode == "pull_card" else (-10.0, 8.0, 56.0))
    if pet:
        ear_l, ear_r = -6.0, 6.0
    open_mouth = bool(tongue)
    mouth = "open" if open_mouth else "closed"
    draw_head(
        p, style, cx=30.0 + (1.0 if fast else 0.0), cy=-99.0 + bob + (1.5 if fast else 0.0),
        t=t, seed=seed, tilt=head_tilt, eyes=eyes, mouth="open" if mouth == "open" else "closed",
        ear_l=ear_l, ear_r=ear_r, ear_len=ear_len, ear_sway=3.2 if not fast else 2.4,
        tongue=bool(tongue), sparkles=sparkle_eyes, blush_boost=0.7 if (pet or happy_eyes) else 0.0,
    )


def _draw_eating(p: QPainter, style: CatStyle, t: float, seed: float, mode: str,
                 phase: float, pet: bool = False) -> None:
    """Котик припал к миске: спина выше, голова опущена, ест или лакает."""
    drinking = mode == "drink"
    bob = -1.7 * abs(math.sin(phase * 0.55))
    tail, tip = _tail_path(style, "walk", t, seed, bob * 0.3)
    _stroke_tail(p, tail, style, tip)
    # лапы
    _draw_leg(p, -25.0, -32.0, -17.0, -3.0, style.shade, 10.3)
    _draw_leg(p, -15.0, -31.0, -23.0, -3.0, style.shade, 10.3)
    _draw_leg(p, 19.0, -31.0, 23.0, -3.0, style.base, 11.0)
    _draw_leg(p, 7.0, -32.0, 11.0, -4.0, style.base, 10.5)

    body = QPainterPath()
    body.addEllipse(_ellipse(-3, -43.0 + bob, 35.0, 24.0))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setBrush(QColor(style.shade))
    p.setOpacity(0.6)
    p.drawEllipse(_ellipse(-2, -22.0 + bob, 36.0, 12.0))
    _draw_body_pattern(p, style, -3.0, -43.0 + bob, 35.0, 24.0)
    p.restore()
    p.setOpacity(1.0)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.2))
    p.drawPath(body)
    _draw_bandana(p, style, 15.0, -60.0 + bob, 0.87)

    # Голова опущена к миске и мерно покачивается
    if drinking:
        head_y = -53.0 + 1.6 * math.sin(t * 12.0 + seed)
        mouth = "drink"
        eyes = "happy"
        tilt = 25.0
        chew = 0.0
    else:
        chew = math.sin(t * 13.0 + seed)
        head_y = -56.0 + 1.5 * chew
        mouth = "open" if chew > 0.15 else "closed"
        eyes = "happy"
        tilt = 22.0 + 3.0 * chew
    draw_head(
        p, style, cx=37.0, cy=head_y, t=t, seed=seed, tilt=tilt, eyes=eyes,
        mouth=mouth, ear_l=-11.0, ear_r=6.0, ear_len=55.0, ear_sway=2.0,
        tongue=False, sparkles=False, blush_boost=0.6 if not drinking else 0.3,
    )


# ---------------------------------------------------------------------------
# Сидячая поза и сон
# ---------------------------------------------------------------------------

def _draw_sitting(p: QPainter, style: CatStyle, t: float, seed: float, mode: str,
                  *, pet: bool = False, sparkle_eyes: bool = False, groom: bool = False,
                  wake_progress: float = -1.0, curious: bool = False) -> None:
    # Поза для пробуждения тоже сидячая, но с широко распахнутыми глазами
    breath = math.sin(t * 1.9 + seed)
    bob = 0.8 * breath
    # Хвост, свёрнутый у лап
    tail = QPainterPath()
    tail.moveTo(-22, -19)
    tail.cubicTo(-40, -3, -63, -5, -60, -18)
    tail.quadTo(-58, -26, -49, -21)
    _stroke_tail(p, tail, style, QPointF(-49, -21))

    # Задняя лапка и пушистый бок
    p.setBrush(QColor(style.shade))
    p.setPen(_pen(INK, 3.2))
    p.drawEllipse(_ellipse(-14, -24 + bob * 0.4, 33, 27))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawEllipse(_ellipse(-17, -23 + bob * 0.4, 28, 22))
    # Задняя лапа-подушечка
    p.setBrush(QColor(style.base))
    p.setPen(_pen(INK, 2.6))
    p.drawEllipse(_ellipse(-11, -5.0, 18, 7.0))
    p.setPen(_pen(INK_SOFT, 1.4, 150))
    p.drawLine(QPointF(-10, -5), QPointF(-8, -2))
    p.drawLine(QPointF(-4, -5), QPointF(-2, -2))

    # Грудка
    chest = QPainterPath()
    chest.addEllipse(_ellipse(7, -44 + bob * 0.5, 30.5, 37.5))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(chest)
    p.save()
    p.setClipPath(chest)
    p.setBrush(QColor(style.shade))
    p.setOpacity(0.40)
    p.drawEllipse(_ellipse(7, -21, 36, 21))
    p.setOpacity(1.0)
    p.setBrush(QColor(255, 255, 255, 100 if style.key != "tofu" else 70))
    p.drawEllipse(_ellipse(20, -33, 16, 28))
    _draw_body_pattern(p, style, 7.0, -44.0 + bob * 0.5, 30.5, 37.5)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.2))
    p.drawPath(chest)

    # Передние лапки
    if mode != "wake":
        _draw_leg(p, 9.0, -32.0, 9.0, -3.0, style.base, 11.4)
        if not groom:
            _draw_leg(p, 25.0, -33.0, 26.0, -3.0, style.base, 11.8)
    else:
        _draw_leg(p, 8.0, -31.0, 4.0, -4.0, style.base, 11.5)
        _draw_leg(p, 25.0, -32.0, 32.0, -5.0, style.base, 11.5)

    _draw_bandana(p, style, 16.0, -61.0 + bob * 0.5, 0.98)

    # Голова
    eyes = "wide" if mode == "wake" else ("happy" if (pet or groom or sparkle_eyes) else "open")
    head_tilt = (4.5 * math.sin(t * 1.25 + seed * 0.7) + 2.0 if curious
                 else 2.0 * math.sin(t * 1.1 + seed))
    ear_l, ear_r = -10.0, 8.0
    if curious:
        ear_l, ear_r = -12.0, 9.5
    if mode == "wake":
        ear_l, ear_r = -3.0, 2.5
    elif pet:
        ear_l, ear_r = -7.0, 5.5
    head_x = 22.0 + (1.0 * math.sin(t * 1.2 + seed) if not wake_progress >= 0 else 0.0)
    mouth = "open" if mode == "wake" else ("open" if (groom and math.sin(t * 9.1) > 0.36) else "closed")
    draw_head(
        p, style, cx=head_x, cy=-92.0 + bob * 0.7, t=t, seed=seed,
        tilt=head_tilt, eyes=eyes, mouth=mouth, ear_l=ear_l, ear_r=ear_r,
        ear_len=58.0 if mode == "wake" else 56.0, ear_sway=2.5,
        tongue=False, sparkles=sparkle_eyes,
        blush_boost=0.8 if (pet or sparkle_eyes) else (0.5 if mode == "wake" else 0.0),
    )

    # Лапка у рта при умывании
    if groom:
        reach = 0.5 + 0.5 * math.sin(t * 8.2 + seed)
        reach = max(0.0, reach) ** 0.7
        px = 26.0 + (39.0 - 26.0) * reach
        py = -31.0 + (-67.0 + 31.0) * reach
        _draw_leg(p, 25.0, -32.0, px, py, style.base, 11.2, toes=False)
        if reach > 0.7:
            draw_sparkle(p, QPointF(px + 9, py - 8), 7, "#fff0ad")


def _draw_belly_toes(p: QPainter, fx: float, fy: float, size: float) -> None:
    """Маленькие розовые подушечки на поднятых кверху лапках."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor('#ffa7bd'))
    p.drawEllipse(_ellipse(fx + 1.0, fy + 0.7, size * 0.34, size * 0.24))
    for dx, dy, rr in ((-0.42, -0.18, 0.15), (0.0, -0.31, 0.16), (0.42, -0.18, 0.15)):
        p.drawEllipse(_ellipse(fx + 1.0 + dx * size, fy - 0.2 + dy * size, size * rr, size * rr))
    p.restore()


def _draw_belly(p: QPainter, style: CatStyle, t: float, seed: float, *, pet: bool = False,
                sparkle_eyes: bool = False) -> None:
    """Котик лежит на спинке: белое пузико, лапки кверху и розовые подушечки."""
    breath = math.sin(t * 2.1 + seed * 0.8)
    p.save()
    p.translate(0.0, breath * 0.7)

    # Хвост заботливо свёрнут сбоку
    tail = QPainterPath()
    tail.moveTo(-24.0, -13.0)
    tail.cubicTo(-38.0, -7.0, -59.0, -10.0, -62.0, -24.0)
    tail.quadTo(-61.0, -36.0, -51.0, -33.0)
    _stroke_tail(p, tail, style, QPointF(-51.0, -33.0), 12.4)

    # Дальние лапки
    _draw_leg(p, -22.0, -24.0, -43.0, -51.0, style.shade, 10.4)
    _draw_leg(p, 22.0, -24.0, 43.0, -51.0, style.shade, 10.4)
    _draw_belly_toes(p, -43.0, -51.0, 10.4)
    _draw_belly_toes(p, 43.0, -51.0, 10.4)

    # Круглое туловище
    body = QPainterPath()
    body.addEllipse(_ellipse(0.0, -27.0, 32.0, 29.0))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setOpacity(0.32)
    p.setBrush(QColor(style.shade))
    p.drawEllipse(_ellipse(0.0, 4.0, 32.0, 15.0))
    p.setOpacity(1.0)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.1))
    p.drawPath(body)

    # Ближние лапки торчат кверху
    _draw_leg(p, -18.0, -30.0, -33.0, -69.0, style.base, 11.2)
    _draw_leg(p, 18.0, -30.0, 33.0, -69.0, style.base, 11.2)
    _draw_belly_toes(p, -33.0, -69.0, 11.2)
    _draw_belly_toes(p, 33.0, -69.0, 11.2)

    # Большое светлое пузико с сердечком
    belly = QPainterPath()
    belly.addEllipse(_ellipse(0.0, -28.0, 25.5, 18.5))
    bg = QLinearGradient(0.0, -47.0, 0.0, -10.0)
    bg.setColorAt(0.0, QColor('#fffef9'))
    bg.setColorAt(0.72, QColor('#fff3ee'))
    bg.setColorAt(1.0, QColor('#ffe4e9'))
    p.setBrush(bg)
    p.setPen(_pen(QColor('#c38f9f'), 1.8))
    p.drawPath(belly)
    p.save()
    p.setClipPath(belly)
    p.setBrush(QColor(255, 255, 255, 120))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-16.0, -43.0, 24.0, 8.0))
    p.restore()
    heart_col = QColor(style.accent).lighter(112)
    draw_heart(p, QPointF(0.0, -27.0), 14.0, heart_col, QColor(INK_SOFT), 1.2)
    p.setPen(_pen(QColor('#d7a5b4'), 1.4, 190))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for sign in (-1, 1):
        for k in range(2):
            path = QPainterPath()
            path.moveTo(sign * (17.0 + k * 3.0), -37.0 + k * 8.0)
            path.quadTo(sign * (20.0 + k * 2.0), -33.0 + k * 8.0, sign * (18.0 + k * 2.0), -28.0 + k * 8.0)
            p.drawPath(path)

    # Голова сверху — счастливая, когда пузико чешут
    draw_head(
        p, style, cx=0.0, cy=-81.0, t=t, seed=seed, tilt=4.0 + math.sin(t * 1.2 + seed) * 2.0,
        eyes='happy' if (pet or sparkle_eyes) else 'open',
        mouth='open' if pet else 'closed',
        ear_l=-18.0, ear_r=18.0, ear_len=54.0, ear_sway=2.1, sparkles=sparkle_eyes,
        blush_boost=0.9 if pet else 0.25,
    )
    if pet:
        draw_sparkle(p, QPointF(45.0, -42.0), 6.5, '#ffe38d', rotation=12)
        draw_sparkle(p, QPointF(-45.0, -42.0), 4.5, '#fff2b8', rotation=-10)
    p.restore()

def _draw_sleep(p: QPainter, style: CatStyle, t: float, seed: float, on_icon: bool = False) -> None:
    breath = math.sin(t * 1.65 + seed * 0.8)
    p.save()
    p.translate(0, 2.0)
    p.scale(1.0 + 0.008 * breath, 1.0 + 0.020 * breath)
    p.translate(0, -2.0)

    # Подушечка под головой, если котик улёгся на значок
    if on_icon:
        p.save()
        p.translate(24, -8)
        p.rotate(-5)
        p.setBrush(QColor("#fff5f7"))
        p.setPen(_pen(QColor("#dbb7cb"), 2.4))
        p.drawRoundedRect(QRectF(-43, -8, 86, 19), 9, 9)
        p.setPen(_pen(QColor("#ecc6d8"), 1.5, 190))
        for dx in (-27, -15, 27):
            p.drawLine(QPointF(dx, -4), QPointF(dx + 2, 6))
        p.restore()

    # Свернувшееся тельце
    body = QPainterPath()
    body.addEllipse(_ellipse(-7, -31, 50, 28))
    p.setBrush(QColor(style.base))
    _no_pen(p)
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setBrush(QColor(style.shade))
    p.setOpacity(0.6)
    p.drawEllipse(_ellipse(-11, -12, 53, 20))
    p.setOpacity(1.0)
    p.setBrush(QColor(255, 255, 255, 70))
    p.drawEllipse(QRectF(-40, -53, 42, 13))
    _draw_body_pattern(p, style, -7.0, -31.0, 50.0, 28.0)
    p.setOpacity(1.0)
    p.restore()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(INK, 3.2))
    p.drawPath(body)

    # Плед, если спит на значке
    if on_icon:
        blanket = QPainterPath()
        blanket.moveTo(-39, -31)
        blanket.quadTo(-19, -48, 2, -33)
        blanket.quadTo(10, -23, 0, -10)
        blanket.quadTo(-22, -5, -39, -16)
        blanket.closeSubpath()
        p.setBrush(QColor(style.accent))
        p.setPen(_pen(INK, 2.5))
        p.drawPath(blanket)
        # горошек на пледике
        p.setBrush(QColor(255, 250, 242, 165))
        _no_pen(p)
        for dx, dy in ((-29, -25), (-13, -30), (-24, -16)):
            p.drawEllipse(_ellipse(dx, dy, 2.2, 2.2))
        for dx, dy in ((-12, -17), (-3, -26)):
            draw_heart(p, QPointF(dx, dy), 5, QColor(255, 250, 242, 200))

    # Хвост, обвивающий лапки
    tail = QPainterPath()
    tail.moveTo(-43, -19)
    tail.cubicTo(-41, -3, -5, 0, 23, 0)
    tail.cubicTo(36, 0, 37, -9, 27, -7)
    _stroke_tail(p, tail, style, QPointF(27, -7), 12.0 if not on_icon else 11.0)

    # Передние лапки — под щёчкой
    p.setBrush(QColor(style.base))
    p.setPen(_pen(INK, 2.5))
    p.drawEllipse(_ellipse(22, -6.5, 16, 6.0))
    p.drawEllipse(_ellipse(33, -5.0, 12, 5.2))
    p.setPen(_pen(INK_SOFT, 1.3, 140))
    p.drawLine(QPointF(24, -6.0), QPointF(26, -3.0))
    p.drawLine(QPointF(31, -5.4), QPointF(33, -2.5))

    # Голова, лежащая на лапках, ушки разложены вдоль спинки
    twitch = 4.0 * max(0.0, math.sin(t * 0.85 + seed * 2.0)) ** 14
    _draw_twitching_head(p, style, t, seed, twitch, breath)
    p.restore()


def _draw_twitching_head(p: QPainter, style: CatStyle, t: float, seed: float, twitch: float, breath: float) -> None:
    # Слегка наклонённая голова; при рисовании в этой же системе координат
    # переиспользуем draw_head, но с закрытыми глазами и опущенными ушами.
    # Немного приподнимаем голову на вдохе.
    draw_head(
        p, style, cx=29.0, cy=-34.0 - breath * 0.7, t=t, seed=seed, tilt=5.0,
        eyes="sleep", mouth="closed", ear_l=-72.0 + twitch, ear_r=-46.0 + twitch,
        ear_len=52.0, ear_sway=0.8, sparkles=False, blush_boost=0.45,
    )


# ---------------------------------------------------------------------------
# Публичная точка входа
# ---------------------------------------------------------------------------

def paint_cat_shadow(p: QPainter, cat, t: float) -> None:
    s = cat.scale
    if cat.mode == "sleep":
        rx, ry = 68.0 * s, 15.0 * s
    else:
        rx, ry = 49.0 * s, 11.0 * s
    lift = max(0.0, -cat.hop_offset) if hasattr(cat, "hop_offset") else 0.0
    alpha = max(18, 46 - int(lift * 1.4))
    p.save()
    p.setPen(QPen(Qt.PenStyle.NoPen))
    for i, scale in enumerate((1.22, 1.0, 0.78)):
        p.setBrush(QColor(45, 25, 43, max(8, alpha // (3 + i * 2))))
        p.drawEllipse(_ellipse(cat.x + 3 * s, cat.y + 3.5 * s, rx * scale, ry * scale))
    p.restore()


def paint_cat(p: QPainter, cat, t: float, *, draw_shadow: bool = True) -> None:
    """Рисует котика в мировых координатах оверлея. cat — объект с полями из world.Cat."""
    style: CatStyle = cat.style
    seed = cat.seed
    scale = cat.scale
    facing = -1 if cat.facing < 0 else 1
    if draw_shadow:
        paint_cat_shadow(p, cat, t)

    p.save()
    p.translate(cat.x, cat.y + getattr(cat, "hop_offset", 0.0))
    p.scale(facing * scale, scale)
    # маленький наклон при беге и потягивании
    mode = cat.mode
    pet = getattr(cat, "pet_until", 0.0) > t
    sparkle_eyes = getattr(cat, "sparkle_until", 0.0) > t
    groom = getattr(cat, "groom_until", 0.0) > t and mode == "sit"

    if mode == "sleep":
        _draw_sleep(p, style, t, seed, bool(getattr(cat, "sleep_on_icon", False)))
    elif mode in ("eat", "drink"):
        _draw_eating(p, style, t, seed, mode, getattr(cat, "phase", 0.0), pet)
    elif mode in ("sit", "wake", "curious"):
        _draw_sitting(p, style, t, seed, mode, pet=pet, sparkle_eyes=sparkle_eyes,
                      groom=groom, curious=(mode == "curious"),
                      wake_progress=getattr(cat, "state_t", 0.0) if mode == "wake" else -1.0)
    elif mode == "belly":
        _draw_belly(p, style, t, seed, pet=pet, sparkle_eyes=sparkle_eyes)
    elif mode == "joy":
        _draw_quadruped(p, style, t, seed, mode, getattr(cat, "phase", 0.0),
                        pet=True, sparkle_eyes=sparkle_eyes, happy_eyes=True)
    else:
        _draw_quadruped(p, style, t, seed, mode, getattr(cat, "phase", 0.0),
                        pet=pet, sparkle_eyes=sparkle_eyes, tongue=(mode == "drink"))
    p.restore()


def paint_zzz(p: QPainter, cat, t: float) -> None:
    """Парящие «z-z-z» и пузырёк сна над спящим котиком."""
    if cat.mode != "sleep":
        return
    s = cat.scale
    base_x = cat.x + 27 * s * (1 if cat.facing >= 0 else -1)
    base_y = cat.y - 87 * s
    p.save()
    for i in range(3):
        phase = (t * 0.55 + i / 3 + cat.seed * 0.07) % 1.0
        alpha = int(230 * min(1.0, (1 - phase) * 2.2) * min(1.0, phase * 5.0))
        if alpha <= 0:
            continue
        fx = base_x + math.sin(phase * 5.2 + i * 1.7 + cat.seed) * 13 * s + (10 + 11 * i) * s * phase
        fy = base_y - 8 * s - phase * 53 * s - i * 4
        size = (12 + 11 * phase + i * 1.4) * s
        f = QFontFactory.zzz(size)
        p.setFont(f)
        p.setPen(_pen(INK, 2.8 * s, alpha))
        p.drawText(QPointF(fx, fy), "z")
    p.restore()


class QFontFactory:
    @staticmethod
    def zzz(size: float):
        from PySide6.QtGui import QFont
        f = QFont("Segoe UI")
        f.setPixelSize(max(8, int(size)))
        f.setWeight(QFont.Weight.Black)
        f.setItalic(True)
        return f


# ---------------------------------------------------------------------------
# Маленькие иконки-портреты для панели и трея
# ---------------------------------------------------------------------------

def paint_cat_head_icon(p: QPainter, rect: QRectF, style: CatStyle, *, happy: bool = True) -> None:
    """Портрет малыша для иконки приложения и логотипа панели."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    size = min(rect.width(), rect.height())
    p.translate(rect.center().x(), rect.center().y() + size * 0.085)
    p.scale(size / 112.0, size / 112.0)
    draw_head(
        p, style, cx=0.0, cy=0.0, t=0.42, seed=1.35, tilt=0.0,
        eyes="happy" if happy else "open", mouth="closed",
        ear_l=-12.0, ear_r=12.0, ear_len=56.0, ear_sway=0.0, blush_boost=0.9,
    )
    p.restore()
