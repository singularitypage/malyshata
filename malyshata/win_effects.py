"""Нативные эффекты Windows: размытие фона окна (acrylic) с безопасным откатом."""
from __future__ import annotations

import ctypes
import sys

_WCA_ACCENT_POLICY = 19
_ACCENT_DISABLED = 0
_ACCENT_ENABLE_BLURBEHIND = 3
_ACCENT_ENABLE_ACRYLICBLURBEHIND = 4


class _AccentPolicy(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint32), ("AnimationId", ctypes.c_int)]


class _WindowCompositionAttribData(ctypes.Structure):
    _fields_ = [("Attrib", ctypes.c_int), ("pvData", ctypes.c_void_p),
                ("cbData", ctypes.c_size_t)]


def _gradient_color(tint: tuple[int, int, int, int]) -> int:
    r, g, b, a = (max(0, min(255, int(v))) for v in tint)
    return (a << 24) | (b << 16) | (g << 8) | r


def apply_acrylic(hwnd, tint: tuple[int, int, int, int] = (250, 242, 247, 140)) -> bool:
    """Включить размытие фона окна по HWND. На старых Windows — обычный blur.

    Возвращает True, если Windows приняла эффект; при любой ошибке просто False,
    и окно остаётся полупрозрачным без размытия.
    """
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        setter = getattr(ctypes.windll.user32, "SetWindowCompositionAttribute", None)
        if setter is None:
            return False
        setter.argtypes = [ctypes.c_void_p, ctypes.POINTER(_WindowCompositionAttribData)]
        setter.restype = ctypes.c_bool
        for state in (_ACCENT_ENABLE_ACRYLICBLURBEHIND, _ACCENT_ENABLE_BLURBEHIND):
            accent = _AccentPolicy(state, 2, _gradient_color(tint), 0)
            data = _WindowCompositionAttribData(
                _WCA_ACCENT_POLICY, ctypes.cast(ctypes.byref(accent), ctypes.c_void_p),
                ctypes.sizeof(accent))
            if setter(ctypes.c_void_p(int(hwnd)), ctypes.byref(data)):
                return True
    except Exception:
        pass
    return False


def disable_acrylic(hwnd) -> bool:
    """Выключить акрил/размытие окна (для классической темы)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        setter = getattr(ctypes.windll.user32, "SetWindowCompositionAttribute", None)
        if setter is None:
            return False
        setter.argtypes = [ctypes.c_void_p, ctypes.POINTER(_WindowCompositionAttribData)]
        setter.restype = ctypes.c_bool
        accent = _AccentPolicy(_ACCENT_DISABLED, 0, 0, 0)
        data = _WindowCompositionAttribData(
            _WCA_ACCENT_POLICY, ctypes.cast(ctypes.byref(accent), ctypes.c_void_p),
            ctypes.sizeof(accent))
        return bool(setter(ctypes.c_void_p(int(hwnd)), ctypes.byref(data)))
    except Exception:
        return False


__all__ = ["apply_acrylic", "disable_acrylic"]
