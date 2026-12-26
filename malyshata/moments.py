"""Шесть личных фото-моментов для романтических открыток."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import asset_path


@dataclass(frozen=True)
class Moment:
    slug: str
    photo: str
    caption: str

    @property
    def photo_path(self) -> Path:
        return asset_path(f'moments/{self.photo}')


MOMENTS: tuple[Moment, ...] = (
    Moment('romantic', 'moment_01.jpg', 'Ты самое лучшее, что я когда-либо в этой жизни встречал'),
    Moment('memory', 'moment_02.jpg', 'Я помню, чего ты больше всего хотела'),
    Moment('outfit', 'moment_03.jpg', 'На тебе любая одежда выглядит прекрасно'),
    Moment('look', 'moment_04.jpg', 'Твой взгляд завораживает'),
    Moment('drawn', 'moment_05.jpg', 'Нарисованная, но настоящая'),
    Moment('family', 'moment_06.jpg', 'моя любимая дружная семья'),
)

ROMANTIC_QUOTES: tuple[str, ...] = tuple(m.caption for m in MOMENTS)

__all__ = ['Moment', 'MOMENTS', 'ROMANTIC_QUOTES']
