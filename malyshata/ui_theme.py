"""Темы оформления Малышат: классика 1.16 и экспериментальное стекло."""
from __future__ import annotations

DEFAULT_UI_THEME = "experimental"
UI_THEMES = ("experimental", "classic")
THEME_BUTTON_LABELS = {"experimental": "Эксперимент", "classic": "Классика 1.16"}


def normalize_ui_theme(value: object) -> str:
    return "classic" if str(value) == "classic" else DEFAULT_UI_THEME


__all__ = ["DEFAULT_UI_THEME", "UI_THEMES", "THEME_BUTTON_LABELS", "normalize_ui_theme"]
