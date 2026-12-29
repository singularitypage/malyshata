"""Настройки графики: пиксельный фильтр спрайтов и лёгкие оптимизации."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap

# Размер «ретро-пикселя»: блок 2 px вместо прежних 4 — ретро-сетка остаётся,
# но котики выглядят заметно мягче и детали мордочки не рассыпаются.
PIXEL_BLOCK = 2
_FILTER = False


def set_pixel_filter(enabled: bool) -> None:
    global _FILTER
    _FILTER = bool(enabled)


def pixel_filter_enabled() -> bool:
    return _FILTER


def pixelate_pixmap(pm: QPixmap, block: int = PIXEL_BLOCK) -> QPixmap:
    """Пикселизирует готовый QPixmap: уменьшение с усреднением и растяжение без сглаживания."""
    if pm.isNull() or block <= 1:
        return pm
    w, h = pm.width(), pm.height()
    small_w, small_h = max(1, w // block), max(1, h // block)
    small = pm.scaled(small_w, small_h, Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.SmoothTransformation)
    return small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation)


__all__ = ["PIXEL_BLOCK", "set_pixel_filter", "pixel_filter_enabled", "pixelate_pixmap"]
