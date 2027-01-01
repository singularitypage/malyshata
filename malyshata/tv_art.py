"""ТВ-лежанка: пустой значок и сценки «котик смотрит телевизор» из утверждённого листа."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap

from . import graphics
from .cat_style import STYLES, style_for_key
from .config import asset_path

# Холст сценки и пустого значка (совпадает с tools/build_kitten_sprites.py).
# Якорь — середина нижнего края: tv.x/tv.y — точка пола под лежанкой, как у bed_art.
TV_W = 176
TV_H = 160
TV_ANCHOR_X = 88
TV_ANCHOR_Y = 150
# Спокойный медленный цикл: открытые глаза -> прищурился -> зажмурился -> прищурился ->
# открытые -> взгляд на телевизор. Кадры 4 (искры) и 5 («?») в цикл не входят: они слишком резкие.
TV_LOOP_FRAMES = (1, 2, 3, 2, 1, 6)
TV_FRAME_SECONDS = 0.85
# HD-кадры сделаны в 4 раза крупнее игровых; на масштабированном экране
# они уменьшаются до физических пикселей устройства.
HD_SCALE = 4
_CACHE_LIMIT = 64

_CACHE: dict[tuple[str, str], QPixmap] = {}
_DISPLAY_SCALE = 1.0


def clear_cache() -> None:
    """Сбросить кэш QPixmap (нужно тестам и после пересборки ассетов)."""
    _CACHE.clear()


def set_pixel_filter(enabled: bool) -> None:
    """Пиксельный фильтр для сценок и пустой ТВ-кровати; кэш пересобирается."""
    graphics.set_pixel_filter(enabled)
    clear_cache()


def set_display_scale(scale: float) -> None:
    """Масштаб экрана: при значении больше 100% сценки читаются из HD-набора."""
    global _DISPLAY_SCALE
    scale = max(1.0, float(scale or 1.0))
    if abs(scale - _DISPLAY_SCALE) < 1e-4:
        return
    _DISPLAY_SCALE = scale
    clear_cache()


def display_scale() -> float:
    return _DISPLAY_SCALE


def cache_keys() -> list[tuple[str, str]]:
    return list(_CACHE)


def tv_frame_name(watcher, tv, t: float) -> str:
    """Кадр сценки для этого котика: tv_1..tv_6 по медленному фазовому циклу от t+seed."""
    seed = float(getattr(watcher, 'seed', 0.0) or 0.0)
    offset = float(getattr(tv, 'id', 0) or 0) * 0.37
    total = len(TV_LOOP_FRAMES) * TV_FRAME_SECONDS
    phase = (float(t) + seed + offset) % total
    idx = min(len(TV_LOOP_FRAMES) - 1, int(phase / TV_FRAME_SECONDS))
    return f'tv_{TV_LOOP_FRAMES[idx]}'


def _style_key(watcher) -> str:
    key = getattr(getattr(watcher, 'style', None), 'key', None)
    if not key:
        return STYLES[0].key
    return style_for_key(key).key


def _scale_hd(pm: QPixmap) -> QPixmap:
    """Уменьшить HD-кадр (4×) под физические пиксели экрана и задать DPR."""
    logical_w = pm.width() / HD_SCALE
    logical_h = pm.height() / HD_SCALE
    target_w = max(1, int(round(logical_w * _DISPLAY_SCALE)))
    target_h = max(1, int(round(logical_h * _DISPLAY_SCALE)))
    if (target_w, target_h) != (pm.width(), pm.height()):
        pm = pm.scaled(target_w, target_h, Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    if logical_w > 0:
        pm.setDevicePixelRatio(target_w / logical_w)
    return pm


def _pixmap(style_key: str, frame: str, *, blanket: bool = False) -> QPixmap:
    # Ключи без пледика остаются прежними: их проверяют тесты и кэш оверлея.
    covered = bool(blanket and style_key)
    key = (style_key, 'blanket/' + frame if covered else frame)
    pm = _CACHE.get(key)
    if pm is None:
        use_hd = _DISPLAY_SCALE > 1.0 and not graphics.pixel_filter_enabled()
        if style_key:
            base_root = asset_path('kittens_blanket' if covered else 'kittens_remaster')
            hd_root = asset_path('kittens_blanket_hd' if covered else 'kittens_hd')
            path = (hd_root if use_hd else base_root) / style_key / f'{frame}.png'
            if use_hd and not path.is_file():
                use_hd = False
                path = base_root / style_key / f'{frame}.png'
        else:
            path = asset_path('tv_bed_icon_hd.png' if use_hd else 'tv_bed_icon_remaster.png')
            if use_hd and not path.is_file():
                use_hd = False
                path = asset_path('tv_bed_icon_remaster.png')
        pm = QPixmap(str(path))
        if pm.isNull():
            raise FileNotFoundError(f'Нет спрайта {path}')
        if use_hd:
            pm = _scale_hd(pm)
        elif graphics.pixel_filter_enabled():
            pm = graphics.pixelate_pixmap(pm)
        _CACHE[key] = pm
        while len(_CACHE) > _CACHE_LIMIT:
            _CACHE.pop(next(iter(_CACHE)))
    return pm


def paint_tv_bed(p: QPainter, tv, watcher, t: float) -> None:
    """Нарисовать ТВ-лежанку: без зрителя — пустой значок, со зрителем — сценку его окраса.

    Сценка уже содержит котика, кровать, телевизор и звёздочки; отдельного котика модуль не рисует.
    tv.x/tv.y — точка пола по центру нижнего края; QPixmap берутся из кэша, без чтения с диска.
    """
    if watcher is None:
        pm = _pixmap('', 'tv_bed_icon')
    else:
        key = _style_key(watcher)
        pm = _pixmap(key, tv_frame_name(watcher, tv, t),
                     blanket=getattr(watcher, 'blanket', False))
    x = int(round(float(tv.x))) - TV_ANCHOR_X
    y = int(round(float(tv.y))) - TV_ANCHOR_Y
    p.save()
    try:
        p.drawPixmap(x, y, pm)
    finally:
        p.restore()


__all__ = ['paint_tv_bed', 'tv_frame_name', 'clear_cache', 'set_pixel_filter', 'set_display_scale',
           'display_scale', 'cache_keys', 'TV_W', 'TV_H',
           'TV_ANCHOR_X', 'TV_ANCHOR_Y', 'TV_LOOP_FRAMES', 'TV_FRAME_SECONDS', 'HD_SCALE']
