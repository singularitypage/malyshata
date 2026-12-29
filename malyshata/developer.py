"""Коды разработчика и связанные с ними константы."""
from __future__ import annotations

DEV_COIN_CODE = "2281337"
DEV_CATS_CODE = "27032000"
DEV_TRACK_CODE = "19072020"
DEV_COIN_AMOUNT = 99_999
DEV_CATS_PER_PRESS = 10
# Технический предел, чтобы случайно не залить рабочий стол миллионом котиков.
DEV_CATS_HARD_LIMIT = 1000
DEV_CODES = (DEV_COIN_CODE, DEV_CATS_CODE, DEV_TRACK_CODE)


def normalize_code(value: object) -> str:
    return str(value or "").strip()


__all__ = [
    "DEV_COIN_CODE", "DEV_CATS_CODE", "DEV_TRACK_CODE",
    "DEV_COIN_AMOUNT", "DEV_CATS_PER_PRESS", "DEV_CATS_HARD_LIMIT", "DEV_CODES",
    "normalize_code",
]
