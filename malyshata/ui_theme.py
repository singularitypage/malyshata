"""Оформление Малышат: оставлена только тёплая классика 1.16."""
from __future__ import annotations

# Выбор темы отключён по просьбе: и панель, и настройки, и история обновлений
# всегда используют классический светлый стиль 1.16. Старые настройки с
# ui_theme="experimental" автоматически приводятся к классике.
DEFAULT_UI_THEME = "classic"
UI_THEMES = ("classic",)
THEME_BUTTON_LABELS = {"classic": "Классика 1.16"}


def normalize_ui_theme(value: object) -> str:
    return "classic"


__all__ = ["DEFAULT_UI_THEME", "UI_THEMES", "THEME_BUTTON_LABELS", "normalize_ui_theme"]
