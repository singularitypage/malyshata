"""Одиннадцать личных фото-моментов и романтичные подписи к ним."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import asset_path


@dataclass(frozen=True)
class Moment:
    slug: str
    photo: str
    captions: tuple[str, ...]

    @property
    def caption(self) -> str:
        """Первая (основная) подпись — для совместимости со старым кодом."""
        return self.captions[0]

    @property
    def photo_path(self) -> Path:
        return asset_path(f'moments/{self.photo}')


MOMENTS: tuple[Moment, ...] = (
    Moment('romantic', 'moment_01.jpg', (
        'Ты самое лучшее, что я когда-либо в этой жизни встречал',
        'С тобой даже тишина звучит как любимая песня',
        'Ты — мой самый тёплый плейлист на всю жизнь',
    )),
    Moment('memory', 'moment_02.jpg', (
        'Я помню, чего ты больше всего хотела',
        'Под одним пледом теплее, чем где угодно',
        'Моё любимое место — рядом с тобой',
    )),
    Moment('outfit', 'moment_03.jpg', (
        'На тебе любая одежда выглядит прекрасно',
        'Ты красива в любой момент, даже без повода',
        'Твоя улыбка украшает всё лучше любого наряда',
    )),
    Moment('look', 'moment_04.jpg', (
        'Твой взгляд завораживает',
        'В твоих глазах я каждый раз влюбляюсь заново',
        'Мне нравится, как ты смотришь на мир',
    )),
    Moment('drawn', 'moment_05.jpg', (
        'Нарисованная, но настоящая',
        'Даже карандаш не смог передать всей твоей красоты',
        'Ты — моё вдохновение в каждой линии',
    )),
    Moment('family', 'moment_06.jpg', (
        'моя любимая дружная семья',
        'Самые родные лица — моё самое большое счастье',
        'Наше тепло я сохраняю в каждом воспоминании',
    )),
    Moment('tired', 'moment_07.jpg', (
        'Это ты, когда ты устала :3',
        'Даже уставшая, ты самая милая на свете :3',
    )),
    Moment('picnic', 'moment_08.jpg', (
        'Самые тёплые воспоминания — с самыми родными',
        'Такие вечера остаются в сердце навсегда',
    )),
    Moment('school', 'moment_09.jpg', (
        'Приятные флешбеки учебы',
        'Спасибо этим годам за самых близких людей',
    )),
    Moment('treats', 'moment_10.jpg', (
        'Это ты, когда видишь вкусняшки :3',
        'Никто не устоит перед вкусняшкой, даже малышата :3',
    )),
    Moment('baby', 'moment_11.jpg', (
        'Маленький малышонок :3',
        'Самый любимый малышонок на свете :3',
    )),
)

# Плоский пул цитат: открытка выбирает индекс цитаты, а фото берётся из её момента.
ROMANTIC_QUOTES: tuple[str, ...] = tuple(q for moment in MOMENTS for q in moment.captions)
# Для каждого индекса цитаты — индекс её фото в MOMENTS (и в photo_covers приложения).
QUOTE_MOMENT_INDEX: tuple[int, ...] = tuple(i for i, moment in enumerate(MOMENTS) for _ in moment.captions)


def moment_index_for_quote(index: int) -> int:
    """Индекс фото для цитаты quote_idx (с запасом на любые старые открытки)."""
    return QUOTE_MOMENT_INDEX[int(index) % len(QUOTE_MOMENT_INDEX)]


def moment_for_quote(index: int) -> Moment:
    return MOMENTS[moment_index_for_quote(index)]


__all__ = ['Moment', 'MOMENTS', 'ROMANTIC_QUOTES', 'QUOTE_MOMENT_INDEX',
           'moment_index_for_quote', 'moment_for_quote']
