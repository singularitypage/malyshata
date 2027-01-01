from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPointF

from malyshata.world import CARD_H, CARD_IDLE_RETURN_SECONDS, CARD_W, ROMANTIC_QUOTES, World


ICONS = [(240, 300), (360, 300), (480, 300), (600, 300), (240, 420), (360, 420)]


def make_world(**kw):
    data = dict(width=1600, height=900, icon_anchors=ICONS, cat_count=3, rng_seed=112,
                cursor_chase=False, auto_cards=False)
    data.update(kw)
    return World(**data)


def run(w: World, seconds: float, cursor=None):
    cur = cursor or QPointF(800, 450)
    for _ in range(int(round(seconds * 60))):
        w.update(1 / 60, cur)


def wait_for_initial_sleeper(w: World, timeout: float = 14.0):
    """Дождаться, пока первый котик придёт с края и уляжется на значке."""
    cat = w.cats[0]
    for _ in range(int(timeout * 60)):
        w.update(1 / 60, QPointF(800, 450))
        if cat.mode == 'sleep':
            return cat
    raise AssertionError('первый котик не успел прийти с края и уснуть')


def test_required_quote_and_quote_pool():
    for quote in (
        'Ты самое лучшее, что я когда-либо в этой жизни встречал',
        'Я помню, чего ты больше всего хотела',
        'На тебе любая одежда выглядит прекрасно',
        'Твой взгляд завораживает',
        'Нарисованная, но настоящая',
        'моя любимая дружная семья',
        'Это ты, когда ты устала :3',
        'Приятные флешбеки учебы',
        'Это ты, когда видишь вкусняшки :3',
        'Маленький малышонок :3',
    ):
        assert quote in ROMANTIC_QUOTES, quote
    assert len(ROMANTIC_QUOTES) > 6
    assert len(set(ROMANTIC_QUOTES)) == len(ROMANTIC_QUOTES)


def test_initial_cat_sleeps_on_floor_not_desktop_icon():
    w = make_world()
    assert len(w.cats) == 3
    assert all(c.x < 0 or c.x > w.W for c in w.cats), 'при запуске все приходят из-за края'
    assert all(c.mode == 'walk' and c.entering for c in w.cats)
    c = wait_for_initial_sleeper(w)
    assert c.mode == 'sleep' and c.sleep_on_icon is False
    assert c.sleep_bed_id is None
    assert all(not (abs(c.x - x) < 2 and abs(c.y - y) < 2) for x, y in w.icon_anchors), \
        'на значках котики больше не спят'
    assert {x.mode for x in w.cats[1:]} <= {'sit', 'walk'}


def test_added_cats_enter_from_offscreen_edges():
    w = make_world(cat_count=1)
    w.set_cat_count(3)
    added = w.cats[1:]
    assert len(added) == 2
    for cat in added:
        assert cat.mode == 'walk' and cat.entering
        assert cat.x < 0 or cat.x > w.W
        assert w.margin_x < cat.target_x < w.W - w.margin_x
    # За полсекунды они успевают сделать несколько шагов, но ещё идут с края.
    run(w, 0.5)
    assert all(cat.mode == 'walk' and cat.entering for cat in added)


def test_poke_wakes_sleeper_and_runs_away():
    w = make_world()
    c = wait_for_initial_sleeper(w)
    start = (c.x, c.y)
    result = w.poke_cat(c, QPointF(c.x + 20, c.y - 10))
    assert result == 'woke'
    assert c.mode == 'wake'
    run(w, 0.45)
    assert c.mode == 'flee'
    run(w, 1.6)
    assert c.mode in ('sit', 'walk')
    assert math.hypot(c.x - start[0], c.y - start[1]) > 100


def test_petting_awake_cat_gives_hearts_not_flee():
    w = make_world()
    c = w.cats[1]
    c.mode = 'sit'; c.next_think = 999.0
    assert w.poke_cat(c, QPointF(c.x, c.y - 30)) == 'petted'
    assert c.mode == 'sit'
    assert c.pet_until > w.t
    assert any(p.kind == 'heart' for p in w.particles)


def test_food_bowl_attracts_and_feeds_cats():
    w = make_world()
    bowl = w.place_bowl('food', 800, 640)
    assert bowl.kind == 'food' and bowl.amount == 1.0
    assert sum(1 for c in w.cats if c.mode == 'to_food') >= 1
    run(w, 12.0)
    assert bowl.amount < 0.8
    assert len(w.bowls) == 1
    before = bowl.amount
    w.refill_bowl(bowl)
    assert bowl.amount > before
    assert bowl.amount <= 1.0


def test_water_bowl_works_and_more_than_three_old_bowls_removed():
    w = make_world()
    for i in range(4):
        w.place_bowl('water', 500 + i * 100, 620)
    assert len([b for b in w.bowls if b.kind == 'water']) <= 3
    b = w.bowls[-1]
    run(w, 10.0)
    assert b.amount < 1.0 or b not in w.bowls
    assert all(0 <= c.x <= w.W and 0 <= c.y <= w.H for c in w.cats)


def test_fishing_makes_cats_chase_toy_and_turns_off():
    w = make_world(fishing_spares_sleeping=False)
    cursor = QPointF(900, 380)
    w.update(1 / 60, cursor)
    w.set_fishing(True)
    assert w.fishing
    assert all(c.mode == 'chase_toy' for c in w.cats)
    for i in range(180):
        a = i / 10.0
        w.update(1 / 60, QPointF(900 + 160 * math.cos(a), 400 + 110 * math.sin(a)))
    assert all(c.mode == 'chase_toy' for c in w.cats)
    assert w.fish_catches >= 1
    w.set_fishing(False)
    assert not w.fishing
    assert all(c.mode != 'chase_toy' for c in w.cats)


def test_rod_spares_sleeping_cats_by_default_and_they_join_after_waking():
    w = make_world(icon_curiosity=0)
    sleeper = wait_for_initial_sleeper(w)
    assert w.fishing_spares_sleeping is True
    assert sleeper.mode == 'sleep' and sleeper.sleep_on_icon is False
    w.set_fishing(True)
    assert sleeper.mode == 'sleep', 'удочка не должна будить соню'
    # Когда соня проснётся сама, она присоединится к рыбалке.
    sleeper.sleep_until = w.t + 0.05
    for _ in range(60 * 12):
        w.update(1 / 60, QPointF(800, 450))
        if sleeper.mode == 'chase_toy':
            break
    assert sleeper.mode == 'chase_toy'


def test_rod_wakes_sleeping_cats_when_option_is_disabled():
    w = make_world(fishing_spares_sleeping=False)
    sleeper = wait_for_initial_sleeper(w)
    assert sleeper.mode == 'sleep'
    w.set_fishing(True)
    assert sleeper.mode == 'chase_toy', 'с выключенной опцией удочка будит сонь'


def test_call_cats_gathers_to_cursor_without_crashing():
    w = make_world()
    w.update(1 / 60, QPointF(800, 450))
    n = w.call_cats()
    assert n == 3
    assert all(c.mode == 'chase_cursor' and c.chase_kind == 'call' for c in w.cats)
    run(w, 4.5, QPointF(800, 450))
    assert any(c.mode == 'sit' for c in w.cats)


def test_romantic_card_lifecycle_and_cross_close():
    w = make_world()
    assert w.request_card(manual=True) is True
    assert w.card is not None and w.card.phase == 'fetch'
    run(w, 25.0)
    assert w.card is not None and w.card.phase == 'settled'
    assert w.card.quote_idx == 0
    r = w.card.rect()
    assert 0 <= r.left() and r.right() <= w.W and 0 <= r.top() and r.bottom() <= w.H
    # повторный ручной запрос меняет надпись, не создавая вторую открытку
    old_quote = w.card.quote_idx
    assert w.request_card(manual=True) is False
    assert w.card.quote_idx != old_quote
    assert w.close_card() is True
    run(w, 0.5)
    assert w.card is None


def test_auto_card_turns_on_at_scheduled_time():
    w = make_world(auto_cards=True)
    w.next_card_at = w.t + 0.05
    run(w, 0.3)
    assert w.card is not None


def test_idle_card_is_carried_away_and_cat_returns_home():
    w = make_world(cat_count=1)
    for name in ('next_card_at', 'next_curiosity_at', 'next_icon_drag_at', 'next_praise_at',
                 'next_meow_at', 'next_bed_request_at', 'next_care_request_at', 'next_play_at'):
        if hasattr(w, name):
            setattr(w, name, 1e12)
    assert w.request_card(manual=True) is True
    for _ in range(60 * 30):
        w.update(1 / 60, QPointF(800, 450))
        if w.card is not None and w.card.phase == 'settled':
            break
    card = w.card
    assert card is not None and card.phase == 'settled'
    carrier = next(c for c in w.cats if c.id == card.carrier_id)
    home = (carrier.x, carrier.y)
    seen = []
    w.sound_hook = seen.append
    # Клик по открытке продлевает её пребывание на столе.
    w.touch_card()
    assert card.last_touch_t == w.t
    # А без клика срабатывает таймер: котик мяукает и уносит фото.
    card.last_touch_t = w.t - CARD_IDLE_RETURN_SECONDS - 0.1
    run(w, 0.1)
    assert w.card is card and card.phase == 'returning'
    assert carrier.mode == 'pull_card'
    assert 'meow' in seen
    for _ in range(60 * 25):
        w.update(1 / 60, QPointF(800, 450))
        if w.card is None:
            break
    assert w.card is None
    assert carrier.mode == 'walk' and carrier.entering, 'котик возвращается из-за края'
    for _ in range(60 * 25):
        w.update(1 / 60, QPointF(800, 450))
        if (carrier.mode == 'sit' and abs(carrier.x - home[0]) < 4
                and abs(carrier.y - home[1]) < 4):
            break
    assert carrier.mode == 'sit'
    assert abs(carrier.x - home[0]) < 4 and abs(carrier.y - home[1]) < 4


def test_natural_sleep_timeout_wakes_cat_without_error():
    w = make_world()
    c = wait_for_initial_sleeper(w)
    assert c.mode == 'sleep'
    c.sleep_until = w.t + 0.15
    run(w, 1.2)
    assert c.mode != 'sleep'
    assert c.sleep_on_icon is False


def test_cat_count_can_change_from_one_to_seven():
    w = make_world(cat_count=1)
    w.set_cat_count(7)
    assert len(w.cats) == 7 and len({c.style.key for c in w.cats}) == 7
    w.set_cat_count(2)
    assert len(w.cats) == 2


def test_busya_is_the_first_cat_and_others_keep_their_order():
    from malyshata.cat_style import STYLES, style_for_slot
    w = make_world(cat_count=7)
    assert w.cats[0].style.key == 'busya' and w.cats[0].style.name == 'Буся'
    assert [c.style.key for c in w.cats] == ['busya', 'tofu', 'miya', 'luna', 'persik', 'vanil', 'chernika']
    assert [style_for_slot(i).key for i in range(len(STYLES))] == [c.style.key for c in w.cats]
    # и одинокой первой кошечкой тоже становится Буся
    assert make_world(cat_count=1).cats[0].style.key == 'busya'


def test_tofu_is_now_barsik_but_style_key_is_stable():
    from malyshata.cat_style import STYLES, style_for_key
    assert style_for_key('tofu').name == 'Барсик'
    assert [s.name for s in STYLES] == ['Буся', 'Барсик', 'Муся', 'Мурка', 'Рыжик', 'Пушок', 'Черныш']


def test_company_allows_ten_distinct_named_cats():
    from malyshata.cat_style import ALL_STYLES, MAX_CATS, STYLES, style_for_slot
    assert MAX_CATS == 10 and len(STYLES) == 7 and len(ALL_STYLES) == 10
    w = make_world(cat_count=10)
    assert len(w.cats) == 10
    assert len({c.style.name for c in w.cats}) == 10
    assert [c.style.name for c in w.cats] == ['Буся', 'Барсик', 'Муся', 'Мурка', 'Рыжик', 'Пушок', 'Черныш',
                                              'Снежок', 'Мурзик', 'Васька']
    # Новые имена носят уже нарисованные окрасы — новых спрайтов не нужно.
    assert style_for_slot(7).key == style_for_slot(2).key
    assert style_for_slot(8).key == style_for_slot(3).key
    assert style_for_slot(9).key == style_for_slot(4).key


def test_bowl_can_be_found_by_hit_test_and_long_run_is_stable():
    w = make_world(cat_count=3)
    b = w.place_bowl('food', 640, 620)
    assert w.bowl_at(QPointF(b.x, b.y - 18)) is b
    for i in range(60 * 70):
        cx = 800 + 260 * math.sin(i / 70.0)
        cy = 450 + 150 * math.cos(i / 53.0)
        w.update(1 / 60, QPointF(cx, cy))
    assert all(0 <= c.x <= w.W and 0 <= c.y <= w.H for c in w.cats)
    assert all(0 <= p.x <= w.W + 80 for p in w.particles)
