from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CatStyle:
    """Белый пухлый зайкотик с розовыми ушками — строго по референсу."""
    key: str
    name: str
    base: str = "#fffef9"
    shade: str = "#ede1d5"
    patch: str = "#fffef9"
    ear_base: str = "#fffef9"
    ear_inner: str = "#ffd1e3"
    eye: str = "#6b4329"
    accent: str = "#ffa0b9"
    accessory: str = "heart"
    mark: str = "none"
    white: str = "#fffefa"


# Характер отличают имя и поведение; внешность у всех строго как на экскизе.
STYLES: tuple[CatStyle, ...] = (
    CatStyle(key="miya", name="Мия"),
    CatStyle(key="luna", name="Луна"),
    CatStyle(key="tofu", name="Тофу"),
    CatStyle(key="persik", name="Персик"),
    CatStyle(key="chernika", name="Черничка"),
    CatStyle(key="vanil", name="Ваниль"),
)

STYLE_BY_KEY = {s.key: s for s in STYLES}


def style_for_slot(slot: int) -> CatStyle:
    order = (0, 1, 2, 3, 5, 4)
    return STYLES[order[slot % len(order)]]


def style_for_key(key: str) -> CatStyle:
    return STYLE_BY_KEY.get(key, STYLES[0])
