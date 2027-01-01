from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QPointF, QTime

from malyshata import config
from malyshata.settings_dialog import SettingsDialog
from malyshata.speech import FEED_REQUEST_LINES, WATER_REQUEST_LINES
from malyshata.world import World, moscow_minutes


def make_world(*, minute: int = 12 * 60, sleep_start: int = 60, sleep_end: int = 540,
               night: bool = True, cat_count: int = 2, rng_seed: int = 17, **kwargs) -> World:
    data = dict(
        width=1600, height=900, icon_anchors=[(300, 300), (500, 330)],
        icon_names=['Фото', 'Музыка'], cat_count=cat_count, rng_seed=rng_seed,
        cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
        icon_stealing=False, clock_provider=lambda: minute, night_schedule=night,
        sleep_start=sleep_start, sleep_end=sleep_end,
    )
    data.update(kwargs)
    return World(**data)


def calm(w: World, *, think: float = 999.0) -> None:
    for cat in w.cats:
        if cat.entering or not (w.margin_x <= cat.x <= w.W - w.margin_x):
            cat.x, cat.y = cat.target_x, cat.target_y
        cat.entering = False
        cat.mode = 'sit'
        cat.next_think = think
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.sleep_bed_id = None
        cat.tv_bed_id = None
        cat.care_request = ''
        cat.care_request_until = 0.0
        cat.pet_until = -1.0
        cat.groom_until = -1.0
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
    for name in ('next_card_at', 'next_curiosity_at', 'next_icon_drag_at', 'next_praise_at',
                 'next_meow_at', 'next_bed_request_at', 'next_care_request_at', 'next_play_at'):
        setattr(w, name, 1e12)
    w._bowl_reminders = []


def run(w: World, seconds: float, cursor: QPointF | None = None) -> None:
    cur = cursor or QPointF(800.0, 450.0)
    for _ in range(int(round(seconds * 60))):
        w.update(1.0 / 60.0, cur)


def wait_for(predicate, w: World, seconds: float = 20.0) -> bool:
    for _ in range(int(seconds * 60)):
        if predicate():
            return True
        w.update(1.0 / 60.0, QPointF(800.0, 450.0))
    return bool(predicate())


# ---------------------------------------------------------------- расписание сна

def test_sleep_window_uses_configured_times_and_supports_overnight():
    assert make_world(minute=60)._is_sleep_time()
    assert make_world(minute=539)._is_sleep_time()
    assert not make_world(minute=540)._is_sleep_time()
    assert not make_world(minute=14 * 60)._is_sleep_time()
    night = make_world(minute=23 * 60 + 30, sleep_start=23 * 60, sleep_end=7 * 60)
    assert night._is_sleep_time()
    assert make_world(minute=6 * 60 + 59, sleep_start=23 * 60, sleep_end=7 * 60)._is_sleep_time()
    assert not make_world(minute=7 * 60, sleep_start=23 * 60, sleep_end=7 * 60)._is_sleep_time()
    assert not make_world(minute=120, night=False)._is_sleep_time()
    assert not make_world(minute=120, sleep_start=600, sleep_end=600)._is_sleep_time()


def test_clock_provider_minutes_override_hour_provider():
    w = World(width=1600, height=900, cat_count=1, icon_anchors=(), rng_seed=1,
              hour_provider=lambda: 12, clock_provider=lambda: 90,
              sleep_start=60, sleep_end=120)
    assert w._current_minute() == 90 and w._is_sleep_time()
    old = World(width=1600, height=900, cat_count=1, icon_anchors=(), rng_seed=1,
                hour_provider=lambda: 2)
    assert old._current_minute() == 120 and old._is_sleep_time()
    assert 0 <= moscow_minutes() < 1440


def test_apply_sleep_schedule_changes_window_without_restart():
    w = make_world(minute=120)
    assert w._is_sleep_time()
    assert w._sleep_seconds_left() == pytest.approx((540 - 120) * 60)
    w.apply_sleep_schedule(True, 3 * 60, 8 * 60)
    assert not w._is_sleep_time()
    w.apply_sleep_schedule(True, 0, 5 * 60)
    assert w._is_sleep_time()
    w.apply_sleep_schedule(False, 0, 5 * 60)
    assert not w._is_sleep_time()


def test_apply_sleep_schedule_wakes_sleepers_only_when_window_changes():
    w = make_world(minute=120, cat_count=1)
    cat = w.cats[0]
    calm(w)
    w._enter_sleep(cat)
    assert cat.mode == 'sleep'
    # Сохранение настроек с тем же расписанием не будит соню.
    w.apply_sleep_schedule(True, 60, 540)
    assert cat.mode == 'sleep'
    # Окно сдвинули на дневное — котик мягко просыпается.
    w.apply_sleep_schedule(True, 3 * 60, 8 * 60)
    assert cat.mode != 'sleep'


def test_night_sleep_is_long_and_day_naps_are_short():
    w = make_world(minute=120, cat_count=1)
    cat = w.cats[0]
    calm(w)
    w._enter_sleep(cat)
    night = cat.sleep_until - w.t
    assert night >= 180.0, 'ночью котики спят долго, а не просыпаются постоянно'
    assert night <= w._sleep_seconds_left() + 30.0
    w2 = make_world(minute=14 * 60, cat_count=1)
    c2 = w2.cats[0]
    calm(w2)
    w2._enter_sleep(c2)
    day = c2.sleep_until - w2.t
    assert 20.0 <= day <= 60.0
    assert night > day * 2


def test_cats_sleep_more_than_walk_during_sleep_schedule():
    w = make_world(minute=2 * 60, cat_count=4)
    calm(w, think=0.0)
    asleep = walking = total = 0
    for i in range(60 * 120):
        w.update(1.0 / 60.0, QPointF(800.0, 450.0))
        if i >= 60 * 20:
            total += len(w.cats)
            asleep += sum(1 for c in w.cats if c.mode == 'sleep')
            walking += sum(1 for c in w.cats if c.mode == 'walk')
    assert asleep / total >= 0.7
    assert asleep > walking * 2


# ---------------------------------------------------------------- сон рядом и лежанки

def test_cuddle_chance_depends_on_character():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    cat.trait_sociability = 0.1
    cat.trait_laziness = 0.1
    shy = w._cuddle_chance(cat)
    cat.trait_sociability = 0.9
    cat.trait_laziness = 0.9
    warm = w._cuddle_chance(cat)
    assert 0.0 < shy < warm < 1.0
    assert warm - shy > 0.3


def test_cuddle_spot_lies_next_to_sleeper_or_bed():
    w = make_world(minute=2 * 60, cat_count=1)
    sleeper = w.cats[0]
    calm(w)
    sleeper.mode = 'sleep'
    sleeper.sleep_until = w.t + 9999.0
    sleeper.x, sleeper.y = 800.0, 600.0
    occupied = [(800.0, 600.0)]
    for _ in range(20):
        spot = w._cuddle_spot([sleeper], occupied, None)
        assert spot is not None
        assert abs(spot[0] - sleeper.x) <= 95.0
        assert 55.0 <= abs(spot[0] - sleeper.x) <= 95.0
        assert abs(spot[1] - sleeper.y) <= 26.0
    # На лежанке котик тоже находит тёплый бок — уже на полу рядом с ковриком.
    bed = w.place_bed(sleeper.x, sleeper.y)
    sleeper.mode = 'sleep'
    sleeper.sleep_bed_id = bed.id
    for _ in range(20):
        spot = w._cuddle_spot([sleeper], occupied, None)
        assert spot is not None
        assert ((spot[0] - bed.x) ** 2 + (spot[1] - bed.y) ** 2) ** 0.5 >= 96.0
        assert ((spot[0] - sleeper.x) ** 2 + (spot[1] - sleeper.y) ** 2) ** 0.5 <= 165.0


def test_cats_randomly_cuddle_and_sometimes_stay_alone():
    def near_count(sociability: float) -> tuple[int, int]:
        w = make_world(minute=2 * 60, cat_count=2, rng_seed=5)
        calm(w)
        sleeper, cat = w.cats
        sleeper.mode = 'sleep'
        sleeper.sleep_until = w.t + 9999.0
        sleeper.x, sleeper.y = 800.0, 600.0
        cat.mode = 'sit'
        cat.trait_sociability = sociability
        cat.trait_laziness = 0.5
        spots = [w._pick_sleep_spot(cat) for _ in range(120)]
        assert all(s is not None and s[2] is False and s[3] is None for s in spots)
        near = sum(1 for s in spots
                   if ((s[0] - sleeper.x) ** 2 + (s[1] - sleeper.y) ** 2) ** 0.5 < 95.0)
        return near, len(spots) - near

    warm_near, warm_far = near_count(0.95)
    shy_near, shy_far = near_count(0.1)
    assert warm_near > 10 and warm_far > 5, 'иногда греется рядом, иногда ложится отдельно'
    assert shy_near > 0 and shy_far > 10
    assert warm_near > shy_near + 10, 'общительные и ленивые котики греются чаще'


def test_free_bed_beats_floor_but_foreign_bed_is_not_taken():
    w = make_world(cat_count=2)
    calm(w)
    c0, c1 = w.cats
    own = w.place_bed(500.0, 500.0, owner_id=c0.id)
    # Чужая лежанка не предлагается другому котику.
    assert all((s is not None and s[3] is None)
               for s in (w._pick_sleep_spot(c1) for _ in range(25)))
    shared = w.place_bed(1000.0, 600.0)
    assert all((s is not None and s[3] == shared.id)
               for s in (w._pick_sleep_spot(c1) for _ in range(25)))
    # Когда лежанка занята, котик ложится на пол или греется рядом.
    c0.mode = 'sleep'
    c0.x, c0.y = shared.x, shared.y
    c0.sleep_bed_id = shared.id
    choices = [w._pick_sleep_spot(c1) for _ in range(25)]
    assert choices and all(s is not None and s[3] is None for s in choices)
    assert own in w.beds and shared in w.beds


# ---------------------------------------------------------------- сон в ТВ-кровати

def test_tv_bed_locks_cat_in_sleep_until_schedule_end():
    clock = [2 * 60]
    w = make_world(cat_count=1, wallet=500, clock_provider=lambda: clock[0])
    cat = w.cats[0]
    calm(w)
    bed = w.place_tv_bed(800.0, 500.0, watcher_id=cat.id)
    assert bed is not None and cat.tv_bed_id == bed.id
    assert wait_for(lambda: cat.mode == 'sleep' and cat.tv_bed_id == bed.id, w)
    run(w, 180.0)
    assert cat.mode == 'sleep' and cat.tv_bed_id == bed.id
    # Удочка, зов, клик и миска не поднимают соню раньше времени.
    w.set_fishing(True)
    w.call_cats()
    assert w.poke_cat(cat) == 'petted'
    run(w, 2.0)
    assert cat.mode == 'sleep' and cat.tv_bed_id == bed.id
    w.set_fishing(False)
    w.place_bowl('food', 900.0, 600.0)
    run(w, 1.0)
    assert cat.mode == 'sleep' and cat.tv_bed_id == bed.id
    w.next_care_request_at = 0.0
    w._care_request_tick()
    assert not cat.care_request
    # Открытка и «Отпустить» не поднимают соню из ТВ-кровати.
    assert w.request_card(manual=True) is False
    assert w.release_cats() == 0
    assert cat.mode == 'sleep' and cat.tv_bed_id == bed.id
    # Наступает заданное время — котик встаёт, кровать свободна.
    clock[0] = 9 * 60
    run(w, 0.2)
    assert cat.mode != 'sleep' and cat.tv_bed_id is None and bed.watcher_id is None


def test_tv_bed_does_not_assign_viewer_at_night_and_watcher_lies_down_at_bedtime():
    clock = [2 * 60]
    w = make_world(cat_count=2, wallet=500, clock_provider=lambda: clock[0])
    calm(w)
    bed = w.place_tv_bed(800.0, 500.0)
    assert bed is not None and bed.watcher_id is None
    run(w, 20.0)
    assert bed.watcher_id is None, 'по расписанию сна телевизор не смотрят'
    clock[0] = 14 * 60
    assert wait_for(lambda: bed.watcher_id is not None, w, 12.0)
    watcher = w._cat_by_id(bed.watcher_id)
    assert watcher is not None and wait_for(lambda: watcher.mode == 'watch_tv', w, 12.0)
    clock[0] = 2 * 60
    run(w, 0.2)
    assert watcher.mode == 'sleep' and watcher.tv_bed_id == bed.id
    clock[0] = 9 * 60
    run(w, 0.2)
    assert watcher.mode != 'sleep'


def test_changing_schedule_extends_or_releases_tv_sleeper():
    clock = [2 * 60]
    w = make_world(cat_count=1, wallet=500, clock_provider=lambda: clock[0])
    cat = w.cats[0]
    calm(w)
    bed = w.place_tv_bed(800.0, 500.0, watcher_id=cat.id)
    assert wait_for(lambda: cat.mode == 'sleep' and cat.tv_bed_id == bed.id, w)
    w.apply_sleep_schedule(True, 60, 180)
    assert cat.mode == 'sleep' and cat.tv_bed_id == bed.id
    assert cat.sleep_until == pytest.approx(w.t + 60 * 60, abs=1.0)
    w.apply_sleep_schedule(True, 3 * 60, 8 * 60)
    assert cat.mode != 'sleep' and cat.tv_bed_id is None


def test_tv_bed_drag_carries_sleeping_cat_and_removal_wakes_it():
    clock = [2 * 60]
    w = make_world(cat_count=1, wallet=500, clock_provider=lambda: clock[0])
    cat = w.cats[0]
    calm(w)
    bed = w.place_tv_bed(800.0, 500.0, watcher_id=cat.id)
    assert wait_for(lambda: cat.mode == 'sleep' and cat.tv_bed_id == bed.id, w)
    assert w.begin_tv_bed_drag(bed, QPointF(bed.x + 30.0, bed.y - 60.0))
    w.cursor = QPointF(bed.x + 160.0, bed.y + 50.0)
    w.update(1.0 / 60.0, w.cursor)
    assert cat.mode == 'sleep'
    assert cat.x == pytest.approx(bed.x) and cat.y == pytest.approx(bed.y)
    w.end_tv_bed_drag()
    assert cat.mode == 'sleep'
    wallet_before = w.wallet
    refund = w.remove_tv_bed(bed)
    assert refund == 150
    assert cat.mode != 'sleep' and cat.tv_bed_id is None
    assert w.wallet == wallet_before + 150


# ---------------------------------------------------------------- просьбы покормить

def test_care_request_waits_for_bowl_and_then_goes_to_eat():
    w = make_world(cat_count=2, minute=14 * 60)
    calm(w)
    cat = w.cats[0]
    assert w._start_care_request(cat, 'food') is True
    assert cat.care_request == 'food' and cat.care_request_until > w.t
    assert cat.mode == 'sit'
    assert 'поставь миску' in w.toast_text
    assert any(p.kind == 'text' and p.text in FEED_REQUEST_LINES for p in w.particles)
    # Таня ставит миску — просьба исполняется, даже если другие котики ближе.
    bowl = w.place_bowl('food', 900.0, 500.0)
    assert cat.mode in ('to_food', 'eat') and cat.bowl_id == bowl.id
    assert cat.care_request == ''


def test_care_request_uses_only_matching_bowl():
    w = make_world(cat_count=2, minute=14 * 60)
    cat = w.cats[0]
    bowl = w.place_bowl('water', 800.0, 500.0)
    calm(w)
    assert w._start_care_request(cat, 'food') is True
    assert cat.mode == 'sit' and cat.care_request == 'food'
    cat.care_request = ''
    cat.care_request_until = 0.0
    assert w._start_care_request(cat, 'water') is True
    assert cat.mode in ('to_water', 'drink') and cat.bowl_id == bowl.id
    assert cat.care_request == ''


def test_care_request_expires_and_only_sitting_cats_ask():
    w = make_world(cat_count=2, minute=14 * 60)
    calm(w)
    cat = w.cats[0]
    assert w._start_care_request(cat, 'water')
    cat.care_request_until = w.t - 0.1
    w._care_request_tick()
    assert cat.care_request == ''
    w.cats[0].mode = 'walk'
    w.cats[0].pending = 'sleep'
    w.cats[1].mode = 'sit'
    w.next_care_request_at = 0.0
    w._care_request_tick()
    assert not w.cats[0].care_request
    assert w.cats[1].care_request in ('food', 'water')
    assert sum(bool(c.care_request) for c in w.cats) == 1


def test_care_request_phrases_address_tanya():
    for pool in (FEED_REQUEST_LINES, WATER_REQUEST_LINES):
        assert len(pool) >= 8
        assert len(set(pool)) == len(pool)
        assert all('Таня' in line for line in pool)


# ---------------------------------------------------------------- настройки расписания

def test_sleep_schedule_settings_defaults_validation_and_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert (s['sleep_start'], s['sleep_end']) == (60, 540)
    s['sleep_start'] = 1500
    s['sleep_end'] = -30
    config.save_settings(s)
    saved = config.load_settings()
    assert (saved['sleep_start'], saved['sleep_end']) == (60, 1410)
    bad = tmp_path / 'bad'
    bad.mkdir()
    (bad / 'settings.json').write_text(
        json.dumps({'sleep_start': 'вечер', 'sleep_end': None}), encoding='utf-8')
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(bad))
    fallback = config.load_settings()
    assert (fallback['sleep_start'], fallback['sleep_end']) == (60, 540)


def test_settings_dialog_edits_sleep_schedule(qt_app):
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False,
                          'sleep_start': 135, 'sleep_end': 390}, ['Буся'])
    assert dlg.sleep_start_edit.time() == QTime(2, 15)
    assert dlg.sleep_end_edit.time() == QTime(6, 30)
    assert dlg.sleep_start_edit.displayFormat() == 'HH:mm'
    vals = dlg.result_values()
    assert (vals['sleep_start'], vals['sleep_end']) == (135, 390)
    dlg.sleep_start_edit.setTime(QTime(23, 30))
    dlg.sleep_end_edit.setTime(QTime(8, 0))
    vals = dlg.result_values()
    assert (vals['sleep_start'], vals['sleep_end']) == (1410, 480)
    dlg.chk_night.setChecked(False)
    assert not dlg.sleep_start_edit.isEnabled() and not dlg.sleep_end_edit.isEnabled()
    dlg.chk_night.setChecked(True)
    assert dlg.sleep_start_edit.isEnabled() and dlg.sleep_end_edit.isEnabled()
    dlg.close()
    dlg2 = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    assert dlg2.sleep_start_edit.time() == QTime(1, 0)
    assert dlg2.sleep_end_edit.time() == QTime(9, 0)
    dlg2.close()
