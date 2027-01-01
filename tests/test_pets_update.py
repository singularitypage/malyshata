from __future__ import annotations

import json
import math

import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtTest import QTest

from malyshata import config
from malyshata.bowl_art import bowl_plus_center
from malyshata.dock import DockWindow
from malyshata.overlay import Overlay
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import REFILL_COSTS, TV_BED_COST, CardState, World

ICONS = [(240, 300), (360, 300), (480, 300), (600, 300), (240, 420), (360, 420)]


def calm(w: World) -> None:
    """Выключить случайные таймеры, чтобы проверять конкретную механику."""
    for cat in w.cats:
        # Новые котики входят с края; для старых сценариев ставим их сразу на место.
        if cat.entering or not (w.margin_x <= cat.x <= w.W - w.margin_x):
            cat.x = cat.target_x
            cat.y = cat.target_y
        cat.entering = False
        cat.mode = 'sit'
        cat.next_think = 999.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.pet_until = -1.0
        cat.groom_until = -1.0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
    w.next_card_at = 1e12
    w.next_curiosity_at = 1e12
    w.next_icon_drag_at = 1e12
    w.next_praise_at = 1e12
    w.next_meow_at = 1e12
    w.next_bed_request_at = 1e12
    w.next_care_request_at = 1e12
    w.next_play_at = 1e12
    w._bowl_reminders = []


def make_world(**kw) -> World:
    data = dict(width=1600, height=900, icon_anchors=ICONS, cat_count=3, rng_seed=112,
                cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
                icon_stealing=False, wallet=0)
    data.update(kw)
    w = World(**data)
    calm(w)
    return w


def run(w: World, seconds: float, cursor: QPointF | None = None) -> None:
    cur = cursor or QPointF(800.0, 450.0)
    for _ in range(int(round(seconds * 60))):
        w.update(1.0 / 60.0, cur)


def make_overlay(w: World) -> Overlay:
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    return ov


# ------------------------------------------------------------------ перетаскивание котиков

def test_drag_spring_reacts_to_cursor_direction_speed_and_damps():
    w = make_world()
    cat = w.cats[0]
    cur = QPointF(500.0, 300.0)
    assert w.begin_cat_drag(cat, cur) is True
    assert cat.mode == 'dragging' and w.dragged_cat_id == cat.id
    # Ведём мышь вправо: голова едет за курсором, тело отклоняется влево.
    for _ in range(30):
        cur = QPointF(cur.x() + 22.0, cur.y())
        w.update(1.0 / 60.0, cur)
    assert cat.drag_anchor_x == pytest.approx(cur.x())
    assert cat.drag_anchor_y == pytest.approx(cur.y())
    assert cat.drag_angle < -0.10, 'курсор вправо — тело влево'
    assert max(abs(a) for a in [cat.drag_angle]) < 0.5
    # Резкая остановка: маятник перелетает ноль и постепенно затухает.
    held = QPointF(cur)
    angles = []
    for _ in range(200):
        w.update(1.0 / 60.0, held)
        angles.append(cat.drag_angle)
    assert max(angles) > 0.02, 'после остановки должно быть инерционное раскачивание'
    assert abs(angles[-1]) < 0.06, 'колебания должны затухнуть'
    assert max(abs(a) for a in angles) < 0.5, 'наклон не должен обрезать спрайт'
    # Отпускание: мягкая посадка и возврат к обычной жизни.
    assert w.end_cat_drag(cat) is cat
    assert cat.mode == 'landing' and w.dragged_cat_id is None
    run(w, 0.4, held)
    assert cat.mode == 'sit'
    assert w.margin_x <= cat.x <= w.W - w.margin_x
    assert w.min_y <= cat.y <= w.max_y


def test_hanging_cat_gets_gentle_idle_sway_and_crossfade_phase():
    w = make_world()
    cat = w.cats[0]
    cur = QPointF(450.0, 320.0)
    w.begin_cat_drag(cat, cur)
    phases = []
    for _ in range(120):
        w.update(1.0 / 60.0, cur)
        phases.append(cat.drag_phase)
    assert any(abs(a) > 0.004 for a in [cat.drag_angle])
    assert phases[-1] != phases[0], 'даже в покое кадры плавно меняются'
    assert all(0.0 <= p < 6.0 for p in phases)
    # Фаза не обязана быть целой: рендер кроссфейдит соседние кадры.
    assert any(abs(p - round(p)) > 1e-4 for p in phases)


def test_dragging_has_priority_over_fishing_calls_and_toys():
    w = make_world(cat_count=2)
    cat = w.cats[0]
    cur = QPointF(600.0, 300.0)
    w.begin_cat_drag(cat, cur)
    w.set_fishing(True)
    w._start_chase_cursor(cat, 'call', 5.0, (0.0, 0.0))
    w._start_chase_toy(cat)
    run(w, 0.5, cur)
    assert cat.mode == 'dragging' and w.dragged_cat_id == cat.id
    w.set_fishing(False)
    w.end_cat_drag(cat)
    run(w, 0.4, cur)
    assert cat.mode == 'sit'


def test_dragging_the_card_carrier_cancels_the_card_without_breaking_drag():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    cat.mode = 'fetch_card'
    w.card = CardState(phase='fetch', x=100, y=100, w=420, h=552, target_x=100, target_y=100,
                       quote_idx=0, side=-1, carrier_id=cat.id)
    assert w.begin_cat_drag(cat, QPointF(500.0, 300.0))
    assert w.card is None
    assert cat.mode == 'dragging'


def test_overlay_quick_click_still_pets_but_body_bowl_click_never_refills():
    w = make_world(cat_count=2, wallet=100)
    ov = make_overlay(w)
    cat = w.cats[0]
    before = cat.last_pet
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(cat.x)), int(round(cat.y - 70))))
    assert cat.last_pet > before and cat.mode == 'sit'
    bowl = w.place_bowl('food', 800.0, 500.0)
    calm(w)
    bowl.amount = 0.4
    amount = bowl.amount
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(bowl.x), int(bowl.y - 18)))
    assert w.wallet == 100, 'клик по телу миски не должен списывать деньги'
    assert bowl.amount == pytest.approx(amount), 'клик по телу миски не должен её наполнять'
    assert ov._press_candidate is None and w.hold_bowl_id is None


def test_overlay_hold_grabs_cat_and_release_lands_at_release_point():
    w = make_world(cat_count=2)
    ov = make_overlay(w)
    cat = w.cats[0]
    start = QPoint(int(round(cat.x)), int(round(cat.y - 70)))
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    assert ov._press_candidate is not None and ov._drag_kind is None
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'cat' and ov._drag_id == cat.id and cat.mode == 'dragging'
    release = QPoint(700, 400)
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, release)
    assert ov._drag_kind is None and w.dragged_cat_id is None
    assert cat.mode == 'landing'
    assert cat.x == pytest.approx(700.0, abs=1.0)
    run(w, 0.4)
    assert cat.mode == 'sit'


def test_overlay_plus_refills_but_holding_the_bowl_moves_it_without_charging():
    w = make_world(cat_count=2, wallet=30)
    ov = make_overlay(w)
    bowl = w.place_bowl('food', 800.0, 500.0)
    calm(w)
    bowl.amount = 0.3
    pc = bowl_plus_center(bowl)
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(pc[0])), int(round(pc[1]))))
    assert w.wallet == 30 - REFILL_COSTS['food']
    assert bowl.amount > 0.8
    wallet_before = w.wallet
    amount_before = bowl.amount
    body = QPoint(int(round(bowl.x)), int(round(bowl.y - 18)))
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, body)
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'bowl' and w.hold_bowl_id == bowl.id
    assert not w.try_refill_bowl(bowl) and w.wallet == wallet_before
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 450))
    assert w.hold_bowl_id is None and ov._drag_kind is None
    assert w.wallet == wallet_before
    assert bowl.amount == pytest.approx(amount_before)
    assert bowl.x == pytest.approx(700.0, abs=3.0)
    assert bowl.y == pytest.approx(468.0, abs=3.0), 'миска сохраняет точку захвата под курсором'


def test_dock_always_uses_classic_theme():
    d = DockWindow()
    assert d._theme == 'classic' and d.mask().isEmpty()
    assert not d.grab().isNull()
    for stored in ('classic', 'experimental', 'что угодно'):
        d.set_theme(stored)
        assert d._theme == 'classic', 'тема всегда классическая, выбор отключён'
        assert all(b.theme == 'classic' for b in d.buttons.values())
        assert not d.grab().isNull()
    d.close()


def test_dock_labels_are_fitted_into_their_frames():
    from PySide6.QtGui import QFont, QFontMetricsF
    from malyshata.dock import _fit_label_font
    d = DockWindow()
    for button in d.buttons.values():
        if button.compact:
            continue
        f = _fit_label_font(button.label_size, QFont.Weight.DemiBold, button.label, button.width() - 5.0, 9)
        assert QFontMetricsF(f).horizontalAdvance(button.label) <= button.width() - 4.5, button.label
    d.close()


def test_power_saving_caps_overlay_at_30_fps():
    w = make_world(cat_count=1)
    ov = make_overlay(w)
    ov.placement = 'food'  # активный режим: без экономии здесь было бы 15 мс
    w.power_saving = True
    ov._applied_interval = 0
    ov._set_adaptive_interval()
    assert ov._timer.interval() >= 33


def test_clicking_the_photo_gives_a_big_heart_shower():
    from malyshata.card_art import card_contains
    w = make_world(cat_count=2)
    for cat in w.cats:
        cat.mode = 'sit'; cat.next_think = 999.0; cat.sleep_on_icon = False
    assert w.request_card(manual=True)
    for _ in range(60 * 35):
        run(w, 1 / 60)
        if w.card is not None and w.card.phase == 'settled':
            break
    assert w.card is not None and w.card.phase == 'settled'
    ov = make_overlay(w)
    center = QPointF(w.card.x + w.card.w / 2.0, w.card.y + w.card.h / 2.0)
    assert card_contains(w.card, center)
    before = sum(1 for p in w.particles if p.kind == 'heart')
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(center.x())), int(round(center.y()))))
    after = sum(1 for p in w.particles if p.kind == 'heart')
    assert after - before >= 9, 'по клику на фото — целое облачко сердечек'


def test_belly_dirty_region_includes_wide_ears_beyond_old_bounds():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    cat.mode = 'belly'; cat.x = w.W / 2.0; cat.y = w.H / 2.0; cat.hop_offset = 0.0; cat.state_t = 0.7
    ov = make_overlay(w)
    region = ov._dirty_region()
    # При старом прямоугольнике ±124 правые ушки лежачего котика (до +152 px) обрезались.
    assert region.contains(QRectF(cat.x + 120.0, cat.y - 110.0, 36.0, 125.0).toAlignedRect())


def test_belly_and_sleep_cats_are_kept_inside_screen_edges():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    cat.mode = 'sit'; cat.facing = 1; cat.x = w.W - w.margin_x; cat.y = w.H / 2.0; cat.next_think = 999.0
    w._enter_belly(cat)
    assert cat.x + 155.0 <= w.W + 1.0, 'лежачий котик не должен упираться ушками в край экрана'
    # Развернулся влево — широкие ушки теперь слева; у левого края их тоже нельзя резать.
    cat.mode = 'sit'; cat.facing = -1; cat.x = w.margin_x; cat.y = w.H / 2.0; cat.next_think = 999.0
    w._enter_belly(cat)
    assert cat.x - 155.0 >= -1.0, 'лежачий котик, развёрнутый влево, не режется левым краем'
    cat.x = w.margin_x
    run(w, 0.1)
    assert cat.mode == 'belly' and cat.x - 155.0 >= -1.0, 'и при каждом кадре ушки остаются в кадре'
    cat.mode = 'sleep'; cat.x = w.W - w.margin_x; cat.y = w.H / 2.0; cat.sleep_until = w.t + 10.0
    run(w, 0.1)
    assert cat.x + 76.0 <= w.W + 1.0, 'сонный котик тоже остаётся целиком в кадре'


def test_overlay_click_on_stolen_icon_asks_cat_to_return_it():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    w.icon_names[0] = 'Фото'
    initial = list(w.icon_anchors)
    w.icon_anchors[0] = (initial[0][0] + 140.0, initial[0][1])
    cat.mode = 'sit'
    cat.stolen_icon = 0
    ov = make_overlay(w)
    ix, iy = w.icon_anchors[0]
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(ix)), int(round(iy))))
    assert cat.mode == 'walk' and cat.pending == 'return_icon'
    assert cat.returning_icon == 0 and cat.carrying_icon is None


def test_overlay_right_click_sends_only_the_clicked_cat_away():
    w = make_world(cat_count=2)
    ov = make_overlay(w)
    first, second = w.cats
    QTest.mouseClick(ov, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(first.x)), int(round(first.y - 70))))
    assert first.mode == 'leave'
    assert second.mode == 'sit'


def test_overlay_tv_placement_spends_150_and_spawns_bed():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    ov = make_overlay(w)
    chosen = w.cats[1]
    point = QPoint(int(round(chosen.x)), int(round(chosen.y - 70)))
    ov.start_placement('tv')
    assert ov.placement == 'tv'
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert ov.placement is None
    assert w.wallet == 0 and len(w.tv_beds) == 1
    assert w.tv_beds[0].watcher_id == chosen.id


def test_tv_placement_dirty_region_covers_clamped_hint_and_ghost():
    w = make_world(cat_count=1, wallet=TV_BED_COST * 2)
    ov = make_overlay(w)
    ov._pointer = QPointF(w.W - 40.0, 300.0)
    ov.start_placement('tv')
    hint = ov._placement_hint_rect()
    # У правого края плашка прижата далеко влево от курсора — старый dirty-регион
    # вокруг курсора её не покрывал, и подсказки оставались шлейфом на экране.
    assert hint.left() < ov._pointer.x() - 200.0
    region = ov._dirty_region()
    assert region.contains(hint.toAlignedRect())
    ghost = QRectF(ov._pointer.x() - 120.0, ov._pointer.y() - 175.0, 240.0, 210.0)
    assert region.contains(ghost.toAlignedRect())


def test_tv_placement_ends_after_click_even_with_wallet_above_price():
    w = make_world(cat_count=2, wallet=TV_BED_COST + 6)
    ov = make_overlay(w)
    chosen = w.cats[1]
    ov.start_placement('tv')
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(chosen.x)), int(round(chosen.y - 70))))
    assert ov.placement is None
    assert w.wallet == 6 and len(w.tv_beds) == 1 and w.tv_beds[0].watcher_id == chosen.id




# ------------------------------------------------------------------ миски, цены и валюта

@pytest.mark.parametrize('kind,cost', sorted(REFILL_COSTS.items()))
def test_each_bowl_kind_costs_its_price(kind: str, cost: int):
    w = make_world(wallet=cost)
    bowl = w.place_bowl(kind, 800.0, 500.0)
    calm(w)
    bowl.amount = 0.2
    seen = []
    w.wallet_callback = seen.append
    assert w.try_refill_bowl(bowl) is True
    assert w.wallet == 0 and bowl.amount > 0.7
    assert seen == [0]


def test_refill_refuses_when_poor_or_full_and_never_goes_negative():
    w = make_world(wallet=REFILL_COSTS['food'] - 1)
    bowl = w.place_bowl('food', 800.0, 500.0)
    calm(w)
    bowl.amount = 0.25
    assert w.try_refill_bowl(bowl) is False
    assert w.wallet == 9 and bowl.amount == pytest.approx(0.25)
    w.wallet = 50
    bowl.amount = 1.0
    before = w.wallet
    assert w.try_refill_bowl(bowl) is False
    assert w.wallet == before
    assert w.wallet >= 0


def test_bowl_drag_cancels_feeding_and_does_not_add_food():
    w = make_world(cat_count=2, wallet=100)
    bowl = w.place_bowl('water', 800.0, 500.0)
    feeder = next(c for c in w.cats if c.bowl_id == bowl.id)
    assert feeder.mode in ('to_water', 'drink')
    amount = bowl.amount
    assert w.begin_bowl_drag(bowl, QPointF(800.0, 480.0)) is True
    assert w.hold_bowl_id == bowl.id
    assert feeder.bowl_id is None and feeder.mode not in ('to_water', 'drink')
    run(w, 1.0, QPointF(900.0, 450.0))
    assert bowl.amount == pytest.approx(amount), 'пока миску держат, её никто не ест'
    assert bowl.x == pytest.approx(900.0, abs=1.0)
    assert bowl.y == pytest.approx(470.0, abs=1.0)
    # Даже опустевшая миска не исчезает в руке.
    bowl.amount = 0.0
    run(w, 4.0, QPointF(900.0, 450.0))
    assert bowl in w.bowls
    assert w.try_refill_bowl(bowl) is False and w.wallet == 100
    dropped = w.end_bowl_drag()
    assert dropped is bowl and w.hold_bowl_id is None
    assert bowl.amount == pytest.approx(0.0)


def test_fishing_pays_one_coin_per_cat_each_second_and_stops_when_rod_is_put_away():
    w = make_world(cat_count=2)
    assert w.fishing_income_per_second() == 0
    w.set_fishing(True)
    assert w.fishing_income_per_second() == 2
    w._update_wallet_income(1.0)
    assert w.wallet == 2
    w._update_wallet_income(0.25)
    assert w.wallet == 2, 'половина монетки ещё копится'
    w._update_wallet_income(0.25)
    assert w.wallet == 3
    w.set_fishing(False)
    assert w.fishing_income_per_second() == 0
    w._update_wallet_income(2.0)
    assert w.wallet == 3
    # Ушедшие гулять котики остаются в компании и продолжают приносить доход.
    w2 = make_world(cat_count=3)
    w2.set_fishing(True)
    assert w2.fishing_income_per_second() == 3
    away = w2.cats.pop()
    w2.away_cats.append(away)
    assert w2.fishing_income_per_second() == 3
    before = w2.wallet
    run(w2, 5.0)
    assert 13 <= w2.wallet - before <= 16


def test_wallet_is_a_validated_persisted_setting(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert s['wallet'] == 0
    s['wallet'] = 42
    config.save_settings(s)
    assert config.load_settings()['wallet'] == 42
    config.save_settings({'wallet': -5})
    assert config.load_settings()['wallet'] == 0
    config.save_settings({'wallet': 'котик'})
    assert config.load_settings()['wallet'] == 0


# ------------------------------------------------------------------ ТВ-кровать

def test_tv_bed_costs_150_and_a_cat_comes_to_watch():
    w = make_world(cat_count=2, wallet=TV_BED_COST - 1)
    assert w.place_tv_bed(800.0, 500.0) is None
    assert w.wallet == TV_BED_COST - 1 and not w.tv_beds
    w.wallet = TV_BED_COST + 30
    bed = w.place_tv_bed(800.0, 500.0)
    assert bed is not None
    assert w.wallet == 30 and w.tv_beds == [bed]
    assert bed.watcher_id is not None
    watcher = w._cat_by_id(bed.watcher_id)
    assert watcher is not None and watcher.mode == 'to_tv' and watcher.tv_bed_id == bed.id
    run(w, 12.0)
    assert watcher.mode == 'watch_tv'
    assert watcher.x == pytest.approx(bed.x) and watcher.y == pytest.approx(bed.y)
    # Просмотр заканчивается — котик освобождает кровать, а затем на неё придёт другой.
    watcher.state_dur = 0.2
    run(w, 1.0)
    assert watcher.mode == 'sit' and bed.watcher_id is None and watcher.tv_bed_id is None
    bed.next_at = 0.0
    run(w, 0.2)
    assert bed.watcher_id is not None and bed.watcher_id != watcher.id


def test_dragging_a_tv_watcher_gets_the_cat_out_of_bed_and_frees_the_tv():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    bed = w.place_tv_bed(800.0, 500.0)
    watcher = w._cat_by_id(bed.watcher_id)
    run(w, 12.0)
    assert watcher is not None and watcher.mode == 'watch_tv'
    assert w.begin_cat_drag(watcher, QPointF(600.0, 300.0))
    assert watcher.mode == 'dragging'
    assert bed.watcher_id is None and watcher.tv_bed_id is None
    w.end_cat_drag(watcher)
    run(w, 0.5)
    assert watcher.mode == 'sit'


# ------------------------------------------------------------------ прогулки за экран

def test_release_one_then_all_then_recall_with_call():
    w = make_world(cat_count=3)
    target = w.cats[1]
    assert w.release_cats(target.id) == 1
    assert target.mode == 'leave'
    run(w, 12.0)
    assert w.total_cat_count() == 3 and len(w.cats) == 2 and w.away_cats == [target]
    assert w.release_cats() == 2
    run(w, 12.0)
    assert not w.cats and len(w.away_cats) == 3
    # Пустой экран не должен ронять открытку и «Позвать».
    assert w.request_card(manual=True) is False
    assert w.call_cats() == 3
    assert len(w.cats) == 3 and not w.away_cats
    assert all(c.mode == 'chase_cursor' for c in w.cats)


def test_call_cats_stops_a_cat_that_is_still_leaving():
    w = make_world(cat_count=2)
    leaver = w.cats[0]
    assert w.release_cats(leaver.id) == 1
    assert leaver.mode == 'leave'
    assert w.call_cats() == 2
    assert leaver.mode == 'chase_cursor', '«Позвать» должна отменять незавершённый уход'


def test_invite_back_returns_only_away_and_leaving_cats():
    w = make_world(cat_count=3)
    away = w.cats[0]
    assert w.release_cats(away.id) == 1
    run(w, 12.0)
    assert w.away_cats == [away]
    leaver, stayer = w.cats[0], w.cats[1]
    stayer.mode = 'sit'
    stayer.next_think = 999.0
    stayer.sleep_until = 0.0
    stayer.sleep_on_icon = False
    stayer.sleep_key = None
    assert w.release_cats(leaver.id) == 1
    assert leaver.mode == 'leave'
    assert w.invite_back_cats() == 2
    assert not w.away_cats
    assert away in w.cats and leaver in w.cats
    assert away.mode == 'chase_cursor' and leaver.mode == 'chase_cursor'
    assert stayer.mode == 'sit', '«Вернуть» не должна сзывать котиков, которые и так дома'
    assert w.invite_back_cats() == 0


def test_cat_count_includes_away_cats_and_removes_them_first():
    w = make_world(cat_count=3)
    w.release_cats(w.cats[0].id)
    run(w, 12.0)
    assert len(w.away_cats) == 1 and w.total_cat_count() == 3
    w.set_cat_count(2)
    assert w.total_cat_count() == 2
    assert len(w.cats) == 2 and not w.away_cats
    w.set_cat_count(4)
    assert w.total_cat_count() == 4 and len(w.cats) == 4
    assert len({c.style.key for c in w.cats}) == 4


# ------------------------------------------------------------------ панель и настройки

def test_dock_has_tv_release_buttons_wallet_and_explicit_close():
    d = DockWindow()
    assert {'tv', 'release', 'quit'}.issubset(d.buttons)
    assert d.buttons['treats'].geometry().x() == d.buttons['food'].geometry().x() + 65
    assert '150' in d.buttons['tv'].toolTip()
    assert 'Отпустить' in d.buttons['release'].toolTip()
    assert 'Закрыть' in d.buttons['quit'].toolTip()
    assert d.wallet == 0
    d.set_wallet(150)
    assert d.wallet == 150
    assert not d.grab().isNull()  # кошелёк и новая иконка ТВ рисуются без ошибок
    d.set_wallet(21)
    assert not d.grab().isNull()
    d.close()


def test_settings_explicitly_toggle_gallery_photo_bringing():
    settings = {'cat_count': 3, 'cursor_chase': True, 'auto_cards': True, 'autostart': False,
                'icon_curiosity': 55, 'icon_mischief': 4}
    dlg = SettingsDialog(settings, ['Муся', 'Мурка', 'Барсик'])
    assert 'фото из галереи' in dlg.chk_cards.text()
    assert dlg.chk_cards.isChecked() is True
    dlg.chk_cards.setChecked(False)
    assert dlg.result_values()['auto_cards'] is False
    dlg.close()


def test_new_hanging_sprites_exist_for_every_style_and_are_more_than_one_pose():
    from malyshata.cat_style import STYLES
    from malyshata.config import asset_path
    for style in STYLES:
        folder = asset_path('kittens') / style.key
        for i in range(1, 7):
            assert (folder / f'drag_{i}.png').is_file(), f'{style.key}: нет кадра подвешивания {i}'
        for direction in ('front', 'front_side', 'side', 'back'):
            for i in range(1, 5):
                assert (folder / f'walk_{direction}_{i}.png').is_file()



# ------------------------------------------------------------------ управление ТВ-кроватью

def _empty_tv_bed_for_drag(w):
    """ТВ-кровать без зрителя: спящие котики не претендуют на неё во время теста."""
    for cat in w.cats:
        cat.mode = 'sleep'
        cat.sleep_until = 0.0
        cat.bowl_id = None
    bed = w.place_tv_bed(800.0, 500.0)
    assert bed is not None and bed.watcher_id is None
    bed.next_at = 1e12
    return bed


def test_after_pulling_watcher_out_another_cat_takes_tv_bed():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    bed = w.place_tv_bed(800.0, 500.0)
    watcher = w._cat_by_id(bed.watcher_id)
    other = next(c for c in w.cats if c.id != watcher.id)
    other.x, other.y = 780.0, 500.0
    run(w, 12.0)
    assert watcher.mode == 'watch_tv'
    assert w.begin_cat_drag(watcher, QPointF(600.0, 300.0))
    assert bed.watcher_id is None and watcher.tv_bed_id is None
    w.end_cat_drag(watcher)
    run(w, 3.5, QPointF(600.0, 300.0))
    assert bed.watcher_id == other.id, 'после вытаскивания зрителя кровать принимает другого котика'
    assert other.mode in ('to_tv', 'watch_tv')
    assert watcher.tv_bed_id is None


def test_tv_placement_on_cat_places_bed_under_that_cat():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    ov = make_overlay(w)
    chosen = w.cats[1]
    point = QPoint(int(round(chosen.x)), int(round(chosen.y - 70)))
    ov.start_placement('tv')
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert ov.placement is None and len(w.tv_beds) == 1
    bed = w.tv_beds[0]
    # Кроватка теперь ставится только под выбранного котика, а не в точку клика.
    assert bed.x == pytest.approx(chosen.x, abs=1.0)
    assert bed.y == pytest.approx(chosen.y, abs=1.0)
    assert bed.watcher_id == chosen.id and chosen.tv_bed_id == bed.id
    assert chosen.mode in ('to_tv', 'watch_tv') and w.wallet == 0


def test_tv_placement_requires_a_cat_and_empty_click_does_not_charge():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    ov = make_overlay(w)
    chosen = w.cats[1]
    empty = QPoint(24, 24)
    assert w.cat_at(QPointF(empty)) is None
    ov.start_placement('tv')
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, empty)
    assert ov.placement == 'tv', 'без котика расстановка не завершается'
    assert not w.tv_beds and w.wallet == TV_BED_COST
    # После подсказки кликаем по котику — только теперь кроватка появляется.
    QTest.mouseClick(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(chosen.x)), int(round(chosen.y - 70))))
    assert ov.placement is None and len(w.tv_beds) == 1 and w.wallet == 0
    assert w.tv_beds[0].watcher_id == chosen.id



def test_tv_beds_place_at_exact_requested_position_without_auto_shift():
    w = make_world(cat_count=2, wallet=TV_BED_COST * 3)
    first = w.place_tv_bed(900.0, 480.0)
    second = w.place_tv_bed(900.0, 480.0)
    assert first is not None and second is not None
    assert (first.x, first.y) == (900.0, 480.0)
    assert (second.x, second.y) == (900.0, 480.0), 'новая кровать ставится точно в выбранное место'


def test_existing_empty_tv_bed_can_be_dragged_anywhere():
    w = make_world(cat_count=1, wallet=TV_BED_COST * 2)
    bed = _empty_tv_bed_for_drag(w)
    ov = make_overlay(w)
    press = QPoint(int(round(bed.x)), int(round(bed.y - 60.0)))
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, press)
    assert ov._press_candidate is not None and ov._press_candidate['kind'] == 'tvbed'
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'tvbed' and w.hold_tv_id == bed.id
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(500, 400))
    assert ov._drag_kind is None and w.hold_tv_id is None
    assert bed.x == pytest.approx(500.0, abs=3.0)
    assert bed.y == pytest.approx(460.0, abs=3.0), 'точка захвата остаётся под курсором'


def test_dragging_tv_bed_onto_cat_makes_that_cat_watcher():
    w = make_world(cat_count=2, wallet=TV_BED_COST * 2)
    bed = _empty_tv_bed_for_drag(w)
    chosen = w.cats[1]
    chosen.mode = 'sit'
    chosen.x, chosen.y = 450.0, 420.0
    chosen.next_think = 999.0
    ov = make_overlay(w)
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(bed.x)), int(round(bed.y - 60.0))))
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       QPoint(int(round(chosen.x)), int(round(chosen.y - 70.0))))
    assert bed.watcher_id == chosen.id and chosen.tv_bed_id == bed.id
    assert chosen.mode == 'to_tv'
    assert bed.x == pytest.approx(chosen.x) and bed.y == pytest.approx(chosen.y)


def test_occupied_tv_bed_is_grabbed_by_tv_and_keeps_watcher_when_moved():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    bed = w.place_tv_bed(800.0, 500.0)
    watcher = w._cat_by_id(bed.watcher_id)
    other = next(c for c in w.cats if c.id != watcher.id)
    other.x, other.y = 1250.0, 720.0
    run(w, 12.0)
    assert watcher.mode == 'watch_tv'
    handle_point = QPointF(bed.x + 50.0, bed.y - 50.0)
    assert w.tv_grip_at(handle_point) is bed, 'занятую кровать берут за телевизор'
    cat_point = QPointF(bed.x - 28.0, bed.y - 62.0)
    assert w.tv_grip_at(cat_point) is None
    assert w.cat_at(cat_point) is watcher, 'за котика в кровати по-прежнему можно схватиться'
    ov = make_overlay(w)
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(round(handle_point.x())), int(round(handle_point.y()))))
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'tvbed' and bed.watcher_id == watcher.id and watcher.mode == 'watch_tv'
    for _ in range(5):
        w.update(1.0 / 60.0, QPointF(700.0, 400.0))
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 400))
    assert bed.watcher_id == watcher.id and watcher.mode == 'watch_tv'
    assert bed.x == pytest.approx(650.0, abs=3.0) and bed.y == pytest.approx(450.0, abs=3.0)
    assert watcher.x == pytest.approx(bed.x) and watcher.y == pytest.approx(bed.y)


def test_dropping_occupied_tv_bed_on_another_cat_swaps_watchers():
    w = make_world(cat_count=2, wallet=TV_BED_COST)
    bed = w.place_tv_bed(800.0, 500.0)
    old = w._cat_by_id(bed.watcher_id)
    other = next(c for c in w.cats if c.id != old.id)
    run(w, 12.0)
    other.mode = 'sit'
    other.x, other.y = 430.0, 430.0
    other.next_think = 999.0
    assert w.begin_tv_bed_drag(bed, QPointF(bed.x + 50.0, bed.y - 50.0))
    w.cursor = QPointF(other.x, other.y - 70.0)
    w.end_tv_bed_drag()
    assert bed.watcher_id == other.id and other.mode == 'to_tv'
    assert old.tv_bed_id is None and old.mode == 'sit'
    assert bed.x == pytest.approx(other.x) and bed.y == pytest.approx(other.y)


def test_tv_hover_hint_is_inside_dirty_region_and_paints():
    w = make_world(cat_count=1, wallet=TV_BED_COST)
    bed = w.place_tv_bed(800.0, 500.0)
    run(w, 12.0)
    ov = make_overlay(w)
    ov._pointer = QPointF(bed.x + 42.0, bed.y - 52.0)
    ov._hover_tv_id = bed.id
    text = ov._tv_hint_text()
    assert 'телевизор' in text and 'переставить' in text
    rect = ov._tv_hint_rect()
    assert ov._dirty_region().contains(rect.toAlignedRect())
    assert not ov.grab().isNull()
