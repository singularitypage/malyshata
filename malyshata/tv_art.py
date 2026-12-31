"""ТВ-лежанка: пустой значок и сценки «котик смотрит телевизор» из утверждённого листа."""
from __future__ import annotations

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

_CACHE: dict[tuple[str, str], QPixmap] = {}
_REMASTER_ENABLED = False


def clear_cache() -> None:
    """Сбросить кэш QPixmap (нужно тестам и после пересборки ассетов)."""
    _CACHE.clear()


def set_pixel_filter(enabled: bool) -> None:
    """Пиксельный фильтр для сценок и пустой ТВ-кровати; кэш пересобирается."""
    graphics.set_pixel_filter(enabled)
    clear_cache()


def set_remaster_enabled(enabled: bool) -> None:
    """Переключить сценки и пустую ТВ-кровать на ремастер; кэш пересобирается."""
    global _REMASTER_ENABLED
    enabled = bool(enabled)
    if _REMASTER_ENABLED == enabled:
        return
    _REMASTER_ENABLED = enabled
    clear_cache()


def remaster_enabled() -> bool:
    return _REMASTER_ENABLED


def cache_keys() -> list[tuple[str, str]]:
    return list(_CACHE)


def tv_frame_name(watcher, tv, t: float) -> str:
    """Кадр сценки для этого котика: tv_1..tv_6 по медленному фазовому циклу от t+seed."""
    seed = float(getattr(watcher, "seed", 0.0) or 0.0)
    offset = float(getattr(tv, "id", 0) or 0) * 0.37
    total = len(TV_LOOP_FRAMES) * TV_FRAME_SECONDS
    phase = (float(t) + seed + offset) % total
    idx = min(len(TV_LOOP_FRAMES) - 1, int(phase / TV_FRAME_SECONDS))
    return f"tv_{TV_LOOP_FRAMES[idx]}"


def _style_key(watcher) -> str:
    key = getattr(getattr(watcher, "style", None), "key", None)
    if not key:
        return STYLES[0].key
    return style_for_key(key).key


def _pixmap(style_key: str, frame: str) -> QPixmap:
    key = (style_key, frame)
    pm = _CACHE.get(key)
    if pm is None:
        if style_key:
            root = asset_path('kittens_remaster') if _REMASTER_ENABLED else asset_path('kittens')
            path = root / style_key / f"{frame}.png"
        else:
            path = asset_path('tv_bed_icon_remaster.png') if _REMASTER_ENABLED else asset_path('tv_bed_icon.png')
        pm = QPixmap(str(path))
        if pm.isNull():
            raise FileNotFoundError(f"Нет спрайта {path}")
        if graphics.pixel_filter_enabled():
            pm = graphics.pixelate_pixmap(pm)
        _CACHE[key] = pm
    return pm


def paint_tv_bed(p: QPainter, tv, watcher, t: float) -> None:
    """Нарисовать ТВ-лежанку: без зрителя — пустой значок, со зрителем — сценку его окраса.

    Сценка уже содержит котика, кровать, телевизор и звёздочки; отдельного котика модуль не рисует.
    tv.x/tv.y — точка пола по центру нижнего края; QPixmap берутся из кэша, без чтения с диска.
    """
    if watcher is None:
        pm = _pixmap("", "tv_bed_icon")
    else:
        key = _style_key(watcher)
        pm = _pixmap(key, tv_frame_name(watcher, tv, t))
    x = int(round(float(tv.x))) - TV_ANCHOR_X
    y = int(round(float(tv.y))) - TV_ANCHOR_Y
    p.save()
    try:
        p.drawPixmap(x, y, pm)
    finally:
        p.restore()


__all__ = ["paint_tv_bed", "tv_frame_name", "clear_cache", "set_pixel_filter", "set_remaster_enabled",
           "remaster_enabled", "cache_keys", "TV_W", "TV_H",
           "TV_ANCHOR_X", "TV_ANCHOR_Y", "TV_LOOP_FRAMES", "TV_FRAME_SECONDS"]
