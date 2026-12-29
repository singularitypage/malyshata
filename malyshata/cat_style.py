from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CatStyle:
    """Один из семи малышат: у каждого свой окрас, узор и характер."""
    key: str
    name: str
    base: str = '#fffef9'
    shade: str = '#ede1d5'
    patch: str = '#fffef9'
    ear_base: str = '#fffef9'
    ear_inner: str = '#ffd1e3'
    eye: str = '#6b4329'
    accent: str = '#ffa0b9'
    accessory: str = 'heart'
    mark: str = 'none'
    white: str = '#fffefa'
    pattern: str = 'none'
    pattern_color: str = '#ecc9ae'
    pattern_color2: str = '#fff1dc'


# Порядок компании: сначала белоснежный Буся, сразу за ним — кремовый Барсик
# (внутренний ключ tofu остаётся прежним), затем все остальные малыши.
# Внутри STYLES это же порядок появления новых котиков — отдельной перестановки нет.
STYLES: tuple[CatStyle, ...] = (
    CatStyle(
        key='busya', name='Буся',
        base='#fff4e8', shade='#ead5c4', patch='#fff4e8', ear_base='#fff4e8', ear_inner='#ffc7d1',
        eye='#6b4329', accent='#ff9db7', accessory='heart',
        pattern='none', pattern_color='#857a74', pattern_color2='#4a403c',
    ),
    CatStyle(
        key='tofu', name='Барсик',
        base='#fff4e3', shade='#e7d1ba', patch='#a87452', ear_base='#d9b08b', ear_inner='#ffc8d8',
        eye='#563622', accent='#ffcd76', accessory='bell',
        pattern='patches', pattern_color='#d2a07a', pattern_color2='#9e765b',
    ),
    CatStyle(
        key='miya', name='Муся',
        base='#fff4e6', shade='#ead3bf', patch='#ffd0bd', ear_base='#fff4e6', ear_inner='#ffc6d5',
        eye='#6b4329', accent='#ff8fa9', accessory='heart',
        pattern='spots', pattern_color='#efb398', pattern_color2='#ffe3cf',
    ),
    CatStyle(
        key='luna', name='Мурка',
        base='#e5e0fb', shade='#c4bce6', patch='#fff2c7', ear_base='#e5e0fb', ear_inner='#f7c4dc',
        eye='#463c6f', accent='#ffe08a', accessory='moon',
        pattern='moons', pattern_color='#fff0b4', pattern_color2='#b4a8de',
    ),
    CatStyle(
        key='persik', name='Рыжик',
        base='#ffd5aa', shade='#efb37e', patch='#fff0d8', ear_base='#ffd5aa', ear_inner='#ffc0c9',
        eye='#6a3d27', accent='#ff9967', accessory='star',
        pattern='tabby', pattern_color='#d48755', pattern_color2='#8d5a3b',
    ),
    CatStyle(
        key='vanil', name='Пушок',
        base='#fff3d8', shade='#ead2ae', patch='#c29f7c', ear_base='#fff3d8', ear_inner='#ffcbd7',
        eye='#68452f', accent='#ea9ecd', accessory='flower',
        pattern='calico', pattern_color='#f0ab73', pattern_color2='#9b8db8',
    ),
    CatStyle(
        key='chernika', name='Черныш',
        base='#625c86', shade='#474166', patch='#fff4e5', ear_base='#625c86', ear_inner='#e898bd',
        eye='#ffcf63', accent='#b3a1ff', accessory='star',
        pattern='tuxedo', pattern_color='#fff3e0', pattern_color2='#d1c7ff',
    ),
)

# 8–10-й котики получают новые популярные имена, но носят уже нарисованные
# окрасы: новых спрайтов не требуется, а компания остаётся разнообразной.
EXTRA_STYLES: tuple[CatStyle, ...] = (
    replace(STYLES[2], name='Снежок'),
    replace(STYLES[3], name='Мурзик'),
    replace(STYLES[4], name='Васька'),
)
ALL_STYLES: tuple[CatStyle, ...] = STYLES + EXTRA_STYLES
MAX_CATS = len(ALL_STYLES)  # обычный лимит ползунка — 10
STYLE_BY_KEY = {s.key: s for s in STYLES}


def style_for_slot(slot: int) -> CatStyle:
    """Слот появления: Буся, Барсик, Муся, Мурка, Рыжик, Пушок, Черныш, Снежок, Мурзик, Васька."""
    return ALL_STYLES[slot % len(ALL_STYLES)]


def style_for_key(key: str) -> CatStyle:
    return STYLE_BY_KEY.get(key, STYLES[0])
