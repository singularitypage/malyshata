"""Настоящие пиксельные спрайты белых пухлых малышат."""
from __future__ import annotations

import math
from collections import OrderedDict
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from .cat_art import paint_cat
from .cat_style import STYLES, CatStyle

# --- финальная низкая сетка пиксель-арта ------------------------------------
ART_W = 104
ART_H = 104
ART_ORIGIN_X = 56
ART_ORIGIN_Y = 92
ART_SCALE = 0.52
STRETCH_X = 1.06          # чуть толще и мягче, как на референсе
SCREEN_SCALE = 2          # каждый пиксель спрайта — 2×2 экранных пикселя
SPRITE_W = ART_W * SCREEN_SCALE
SPRITE_H = ART_H * SCREEN_SCALE
PIVOT_X = ART_ORIGIN_X * SCREEN_SCALE
PIVOT_Y = ART_ORIGIN_Y * SCREEN_SCALE

# Пять цветов + тёмный контур. Никаких градиентов и полутонов.
INK = QColor('#6f4628')
WHITE = QColor('#fffef8')
SHADE = QColor('#eadfd3')
PINK = QColor('#ffd3e4')
BLUSH = QColor('#ffb6d0')
DEEP = QColor('#e9a0bb')
_PALETTE = (WHITE, SHADE, PINK, BLUSH, DEEP)
_PAL_BYTES = [(c.red(), c.green(), c.blue()) for c in _PALETTE]
_PAL_OUT = [bytes((c.red(), c.green(), c.blue())) for c in _PALETTE]
_INK_RGB = (INK.red(), INK.green(), INK.blue())

PIXEL_STYLE = STYLES[0]


def style_palette(style: CatStyle) -> list[tuple[int, int, int]]:
    """Своя маленькая палитра для окраса: основа, тень, узор, ушки, глаза."""
    out: list[tuple[int, int, int]] = []
    for raw in (style.base, style.shade, style.patch, style.pattern_color, style.pattern_color2,
                style.ear_inner, style.accent, style.eye, style.white):
        c = QColor(raw)
        rgb = (c.red(), c.green(), c.blue())
        if rgb not in out:
            out.append(rgb)
    if _INK_RGB not in out:
        out.append(_INK_RGB)
    return out


def _nearest_color(r: int, g: int, b: int, palette: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    best = palette[-1]
    bd = 10 ** 9
    for pr, pg, pb in palette:
        d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if d < bd:
            bd = d
            best = (pr, pg, pb)
    return best


def _quantize(small: QImage, palette: list[tuple[int, int, int]]) -> QImage:
    """Превращает уменьшенный кадр в пиксель-арт в палитре окраса этого котика."""
    img = small.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    src = img.constBits().tobytes()
    out = bytearray(w * h * 4)
    cache: dict[int, tuple[int, int, int]] = {}
    for i in range(0, w * h * 4, 4):
        a = src[i + 3]
        if a < 96:
            continue
        key = (src[i] << 16) | (src[i + 1] << 8) | src[i + 2]
        rgb = cache.get(key)
        if rgb is None:
            rgb = _nearest_color(src[i], src[i + 1], src[i + 2], palette)
            cache[key] = rgb
        out[i] = rgb[0]; out[i + 1] = rgb[1]; out[i + 2] = rgb[2]; out[i + 3] = 255
    return QImage(bytes(out), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


class PixelCatArt:
    """Кадры всех состояний. Спрайт печётся один раз и затем только блитится."""

    def __init__(self, max_entries: int = 420):
        self._cache: OrderedDict[tuple, QPixmap] = OrderedDict()
        self.max_entries = max_entries
        self.hits = 0
        self.misses = 0

    # ---------------------------------------------------------------- выбор кадра
    def _frame(self, cat, t: float):
        mode = getattr(cat, 'mode', 'sit')
        tau = math.tau

        if mode == 'sit' and (t < getattr(cat, 'pet_until', -1.0) or
                              t < getattr(cat, 'sparkle_until', -1.0) or
                              t < getattr(cat, 'groom_until', -1.0)):
            pet = t < getattr(cat, 'pet_until', -1.0)
            sparkle = t < getattr(cat, 'sparkle_until', -1.0)
            groom = t < getattr(cat, 'groom_until', -1.0)
            q = int(t * 12.0)
            key = ('sit_special', q, pet, sparkle, groom)
            return key, {'mode': 'sit', 't': q / 12.0, 'phase': 0.0,
                         'pet': pet, 'sparkle': sparkle, 'groom': groom}

        if mode == 'sit':
            idx = int(t * 8.0) % 32
            return ('sit', idx), {'mode': 'sit', 't': idx / 8.0, 'phase': 0.0}

        if mode == 'belly':
            if t < getattr(cat, 'pet_until', -1.0):
                q = int(t * 12.0)
                return ('belly_rub', q), {'mode': 'belly', 't': q / 12.0, 'phase': 0.0, 'pet': True}
            idx = int(t * 8.0) % 32
            return ('belly', idx), {'mode': 'belly', 't': idx / 8.0, 'phase': 0.0}

        if mode == 'curious':
            idx = int(t * 8.0) % 32
            return ('curious', idx), {'mode': 'curious', 't': idx / 8.0, 'phase': 0.0}

        if mode == 'sleep':
            idx = int(t * 4.0) % 12
            return ('sleep', idx), {'mode': 'sleep', 't': idx / 4.0, 'phase': 0.0}

        if mode in ('walk', 'to_food', 'to_water', 'pull_card'):
            u = (getattr(cat, 'phase', 0.0) % tau) / tau
            idx = int(u * 8.0 + 0.5) % 8
            art_mode = 'pull_card' if mode == 'pull_card' else 'walk'
            return (art_mode, idx), {'mode': art_mode, 'phase': idx * tau / 8.0,
                                       't': 0.22 + idx * 0.105}

        if mode in ('flee', 'chase_cursor', 'chase_toy', 'fetch_card'):
            u = (getattr(cat, 'phase', 0.0) % tau) / tau
            idx = int(u * 8.0 + 0.5) % 8
            return ('fast', idx), {'mode': 'chase_cursor', 'phase': idx * tau / 8.0,
                                    't': 0.31 + idx * 0.43}

        if mode in ('eat', 'drink'):
            idx = int(t * 8.0) % 8
            return (mode, idx), {'mode': mode, 'phase': idx * tau / 8.0,
                                  't': 0.14 + idx * 0.077}

        if mode == 'joy':
            idx = int(t * 12.0) % 8
            return ('joy', idx), {'mode': 'joy', 'phase': idx * tau / 8.0, 't': 0.22 + idx * 0.09}

        if mode == 'sniff_icon':
            idx = int(t * 8.0) % 8
            return ('sniff_icon', idx), {'mode': 'sniff_icon', 'phase': 0.0, 't': idx / 8.0}

        if mode == 'drag_icon':
            u = (getattr(cat, 'phase', 0.0) % tau) / tau
            idx = int(u * 8.0 + 0.5) % 8
            return ('drag_icon', idx), {'mode': 'drag_icon', 'phase': idx * tau / 8.0,
                                         't': 0.22 + idx * 0.10}

        if mode == 'wake':
            return ('wake',), {'mode': 'wake', 'phase': 0.0, 't': 0.41}

        # редкий запасной случай: квантуем текущее время
        q = int(t * 12.0)
        return ('raw', mode, q), {'mode': mode, 'phase': getattr(cat, 'phase', 0.0),
                                   't': q / 12.0}

    # ---------------------------------------------------------------- печём спрайт
    def _build(self, spec: dict) -> QPixmap:
        small = QImage(ART_W, ART_H, QImage.Format.Format_ARGB32_Premultiplied)
        small.fill(Qt.GlobalColor.transparent)
        pp = QPainter(small)
        pp.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pp.setRenderHint(QPainter.RenderHint.TextAntialiasing, False)
        pp.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        pp.translate(ART_ORIGIN_X, ART_ORIGIN_Y)
        pp.scale(ART_SCALE * STRETCH_X, ART_SCALE)
        style = spec.get('style', PIXEL_STYLE)
        proxy = SimpleNamespace(
            style=style, seed=1.37, x=0.0, y=0.0, scale=1.0, facing=1,
            mode=spec['mode'], phase=spec.get('phase', 0.0), hop_offset=0.0,
            state_t=0.2, state_dur=0.34,
            pet_until=999.0 if spec.get('pet') else -1.0,
            sparkle_until=999.0 if spec.get('sparkle') else -1.0,
            groom_until=999.0 if spec.get('groom') else -1.0,
            sleep_on_icon=False,
        )
        paint_cat(pp, proxy, spec['t'], draw_shadow=False)
        pp.end()
        q = _quantize(small, style_palette(style))
        big = q.scaled(SPRITE_W, SPRITE_H, Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.FastTransformation)
        pm = QPixmap.fromImage(big)
        pm.setDevicePixelRatio(1.0)
        return pm

    def sprite(self, cat, t: float) -> QPixmap:
        style = getattr(cat, 'style', PIXEL_STYLE)
        key, spec = self._frame(cat, t)
        key = (style.key, key)
        pm = self._cache.get(key)
        if pm is None:
            self.misses += 1
            spec = dict(spec)
            spec['style'] = style
            pm = self._build(spec)
            self._cache[key] = pm
            if len(self._cache) > self.max_entries:
                self._cache.popitem(last=False)
        else:
            self.hits += 1
            self._cache.move_to_end(key)
        return pm

    # ---------------------------------------------------------------- рисуем котика
    def draw(self, p: QPainter, cat, t: float) -> None:
        paint_pixel_shadow(p, cat)
        pm = self.sprite(cat, t)
        cx = int(round(cat.x))
        top = int(round(cat.y + getattr(cat, 'hop_offset', 0.0))) - PIVOT_Y
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if getattr(cat, 'facing', 1) < 0:
            p.translate(cx, 0)
            p.scale(-1.0, 1.0)
            p.drawPixmap(-PIVOT_X, top, pm)
        else:
            p.drawPixmap(cx - PIVOT_X, top, pm)
        p.restore()


_ART = PixelCatArt()


def draw_pixel_cat(p: QPainter, cat, t: float) -> None:
    _ART.draw(p, cat, t)


def pixel_cat_pixmap(cat, t: float) -> QPixmap:
    return _ART.sprite(cat, t)


def paint_pixel_shadow(p: QPainter, cat) -> None:
    """Ступенчатая пиксельная тень — без сглаживания."""
    cx = int(round(cat.x))
    cy = int(round(cat.y + 3))
    lift = max(0.0, -float(getattr(cat, 'hop_offset', 0.0)))
    if getattr(cat, 'mode', '') == 'sleep':
        rows = ((-6, 26, 20), (-4, 38, 28), (-2, 46, 38), (0, 46, 46), (2, 36, 35), (4, 24, 22))
    else:
        rows = ((-6, 20, 20), (-4, 30, 30), (-2, 36, 40), (0, 36, 52), (2, 28, 36), (4, 18, 22))
    shrink = max(0.35, 1.0 - lift / 60.0)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for dy, half_w, alpha in rows:
        w = max(4, int(half_w * shrink))
        p.setBrush(QColor(62, 43, 32, alpha))
        p.drawRect(cx - w, cy + dy, w * 2, 2)
    p.restore()


# 5×5 пиксельные буквы Z для сна
_Z_GLYPH = ((1, 1, 1, 1, 1), (0, 0, 0, 1, 0), (0, 0, 1, 0, 0), (0, 1, 0, 0, 0), (1, 1, 1, 1, 1))


def paint_pixel_zzz(p: QPainter, cat, t: float) -> None:
    if getattr(cat, 'mode', '') != 'sleep':
        return
    seed = float(getattr(cat, 'seed', 0.0))
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(3):
        ph = (t * 0.50 + i / 3.0 + seed * 0.07) % 1.0
        alpha = int(228 * min(1.0, (1.0 - ph) * 2.2) * min(1.0, ph * 5.0))
        if alpha <= 0:
            continue
        block = 2 if i == 0 else (3 if i == 1 else 2)
        fx = cat.x + 30.0 + math.sin(ph * 5.2 + i * 1.7 + seed) * 8.0 + (10.0 + 10.0 * i) * ph
        fy = cat.y - 64.0 - ph * 44.0 - i * 3.0
        col = QColor(INK.red(), INK.green(), INK.blue(), alpha)
        p.setBrush(col)
        gx = int(round(fx / 2.0)) * 2
        gy = int(round(fy / 2.0)) * 2
        for ry, row in enumerate(_Z_GLYPH):
            for rx, on in enumerate(row):
                if on:
                    p.drawRect(gx + rx * block, gy + ry * block, block, block)
    p.restore()


def paint_pixel_heart(p: QPainter, cx: float, cy: float, size: float = 8.0, color: QColor | str = '#ff9fbb') -> None:
    """Маленькое пиксельное сердечко для иконки."""
    pat = ((0, 1, 1, 0, 1, 1, 0), (1, 1, 1, 1, 1, 1, 1), (1, 1, 1, 1, 1, 1, 1),
           (0, 1, 1, 1, 1, 1, 0), (0, 0, 1, 1, 1, 0, 0), (0, 0, 0, 1, 0, 0, 0))
    u = max(1.0, float(size) / 7.0)
    p.save(); p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(color))
    x0 = cx - 3.5 * u; y0 = cy - 3.0 * u
    for ry, row in enumerate(pat):
        for rx, on in enumerate(row):
            if on:
                p.drawRect(int(round(x0 + rx * u)), int(round(y0 + ry * u)), int(round(u)), int(round(u)))
    p.restore()
