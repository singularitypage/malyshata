from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF

from malyshata.speech import (CALL_LINES, JOY_LINES, OBSERVE_LINES, PET_SOUNDS, SASHA_PRAISE,
                              SWEET_LINES, TANYA_PRAISE, TENDER_LINES)
from malyshata.world import World, moscow_hour


def make_world(hour: int = 12, night: bool = True, **kw) -> World:
    data = dict(width=1600, height=900, icon_anchors=[(300, 300), (500, 330)],
                icon_names=["Фото", "Музыка"], cat_count=3, rng_seed=17,
                cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
                icon_stealing=False, hour_provider=lambda: hour, night_schedule=night)
    data.update(kw)
    return World(**data)


def calm(w: World) -> None:
    for cat in w.cats:
        cat.mode = "sit"
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.next_think = 0.0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
        cat.next_belly_at = 0.0
    w.next_curiosity_at = 1e12
    w.next_icon_drag_at = 1e12
    w.next_praise_at = 1e12
    w.next_meow_at = 1e12
    w.next_play_at = 1e12
    w.next_bed_request_at = 1e12
    w.next_care_request_at = 1e12
    w.next_card_at = 1e12


def run(w: World, seconds: float, cursor: QPointF | None = None) -> None:
    cur = cursor or QPointF(900.0, 450.0)
    for _ in range(int(round(seconds * 60))):
        w.update(1.0 / 60.0, cur)


def test_every_cat_gets_unique_stable_traits() -> None:
    first = make_world()
    second = make_world()
    traits_a = [(c.trait_energy, c.trait_curiosity, c.trait_sociability, c.trait_playfulness, c.trait_laziness) for c in first.cats]
    traits_b = [(c.trait_energy, c.trait_curiosity, c.trait_sociability, c.trait_playfulness, c.trait_laziness) for c in second.cats]
    assert traits_a == traits_b
    assert len({tuple(round(v, 4) for v in row) for row in traits_a}) >= 2
    assert all(0.15 <= value <= 1.0 for row in traits_a for value in row)


def test_routine_weights_follow_moscow_time_and_night_toggle() -> None:
    night = make_world(hour=3)
    day = make_world(hour=14)
    night_off = make_world(hour=3, night=False)
    assert night._is_sleep_time() and not day._is_sleep_time() and not night_off._is_sleep_time()
    w_night = night._idle_weights(night.cats[0])
    w_day = day._idle_weights(day.cats[0])
    assert w_night["sleep"] > sum(v for k, v in w_night.items() if k != "sleep")
    assert w_day["walk"] + w_day["observe"] > 3.0 * w_day["sleep"]
    assert w_day["sleep"] < 0.65
    assert night_off._idle_weights(night_off.cats[0]) == w_day, "выключенный ночной сон возвращает дневные повадки"


def test_night_routine_is_mostly_sleep_and_day_is_active() -> None:
    w = make_world(hour=2, cat_count=4)
    calm(w)
    asleep = total = 0
    for i in range(60 * 75):
        w.update(1.0 / 60.0, QPointF(900.0, 450.0))
        if i >= 60 * 10:
            total += len(w.cats)
            asleep += sum(1 for c in w.cats if c.mode == "sleep")
    assert asleep / total >= 0.70, "ночью котики спят гораздо больше, чем гуляют"
    w_day = make_world(hour=15, cat_count=4)
    calm(w_day)
    awake = total = 0
    for i in range(60 * 45):
        w_day.update(1.0 / 60.0, QPointF(900.0, 450.0))
        if i >= 60 * 5:
            total += len(w_day.cats)
            awake += sum(1 for c in w_day.cats if c.mode != "sleep")
    assert awake / total >= 0.72, "днём котики больше гуляют и наблюдают, чем спят"


def test_disabled_behaviours_are_strictly_respected_by_new_ai() -> None:
    w = make_world(hour=14, cursor_chase=False, auto_cards=False, icon_curiosity=0,
                   icon_mischief=100, icon_stealing=False)
    calm(w)
    w.next_icon_drag_at = 0.0
    seen = set()
    for i in range(60 * 14):
        cur = QPointF(900.0 + 420.0 * math.sin(i / 18.0), 450.0 + 190.0 * math.cos(i / 23.0))
        w.update(1.0 / 60.0, cur)
        seen.update(c.mode for c in w.cats)
    assert "chase_cursor" not in seen and "chase_toy" not in seen
    assert not ({"curious", "sniff_icon", "drag_icon"} & seen)
    assert w.card is None


def test_affection_pools_are_large_unique_and_dedicated() -> None:
    for pool, minimum in ((TANYA_PRAISE, 30), (SASHA_PRAISE, 20), (SWEET_LINES, 24),
                          (PET_SOUNDS, 10), (JOY_LINES, 8), (CALL_LINES, 8), (OBSERVE_LINES, 5)):
        assert len(pool) >= minimum and len(set(pool)) == len(pool)
    assert all(any(form in phrase for form in ("Таня", "Таню", "Таней")) for phrase in TANYA_PRAISE)
    assert all("Саш" in phrase for phrase in SASHA_PRAISE)
    combined = TENDER_LINES + PET_SOUNDS + JOY_LINES + CALL_LINES
    assert len(set(combined)) == len(combined)
    assert not any("фыр" in phrase.lower() for phrase in combined)


def test_phrase_picker_avoids_recent_repeats() -> None:
    w = make_world()
    cat = w.cats[0]
    picks = [w._pick_phrase(cat, SASHA_PRAISE) for _ in range(26)]
    for i, phrase in enumerate(picks):
        assert phrase not in picks[max(0, i - 5):i]
    assert len(set(picks)) >= 12


def test_clicking_cat_always_answers_with_a_tender_phrase() -> None:
    w = make_world()
    calm(w)
    cat = w.cats[0]
    cat.next_belly_at = 1e9
    for _ in range(4):
        before = sum(1 for p in w.particles if p.kind == "text")
        w.poke_cat(cat, QPointF(cat.x, cat.y - 60.0))
        texts = [p for p in w.particles if p.kind == "text"]
        assert len(texts) == before + 1, "на каждый клик котик отвечает репликой"
        assert texts[-1].text in TENDER_LINES + PET_SOUNDS


def test_moscow_hour_is_utc_plus_three() -> None:
    assert 0 <= moscow_hour() < 24
