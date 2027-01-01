from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect, QSize

from malyshata.dock import DockWindow
from malyshata.overlay import Overlay
from malyshata.world import World


def calm(w: World) -> None:
    for cat in w.cats:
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


def make_world(cat_count: int = 2) -> World:
    w = World(width=1600, height=900, icon_anchors=[], cat_count=cat_count, rng_seed=12,
              cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
              icon_stealing=False)
    calm(w)
    return w


def test_sitting_cats_are_not_pushed_apart():
    w = make_world(2)
    a, b = w.cats
    a.x, b.x = 500.0, 520.0
    a.y = b.y = 500.0
    w.update(1 / 60, QPointF(800.0, 450.0))
    assert a.x == pytest.approx(500.0) and b.x == pytest.approx(520.0)
    assert a.y == pytest.approx(500.0) and b.y == pytest.approx(500.0)


def test_sleeping_cat_does_not_push_or_block_a_neighbour():
    w = make_world(2)
    sleeper, neighbour = w.cats
    sleeper.x, sleeper.y = 500.0, 500.0
    sleeper.mode = 'sleep'
    sleeper.sleep_until = w.t + 100.0
    neighbour.x, neighbour.y = 510.0, 500.0
    w.update(1 / 60, QPointF(800.0, 450.0))
    assert sleeper.x == pytest.approx(500.0, abs=0.01)
    assert sleeper.y == pytest.approx(500.0, abs=0.01)
    assert neighbour.x == pytest.approx(510.0, abs=0.01)
    assert sleeper.mode == 'sleep'


def test_walking_cats_pass_through_each_other():
    w = make_world(2)
    a, b = w.cats
    a.mode = b.mode = 'walk'
    a.x, b.x = 600.0, 640.0
    a.y = b.y = 500.0
    a.target_x, b.target_x = 900.0, 300.0
    a.target_y = b.target_y = 500.0
    a.walk_speed = b.walk_speed = 70.0
    a.next_think = b.next_think = 999.0
    for _ in range(60):
        w.update(1 / 60, QPointF(800.0, 450.0))
    assert a.x > b.x, 'котики свободно проходят друг сквозь друга'


def test_dock_has_a_clear_items_button_on_the_main_bar():
    d = DockWindow()
    assert 'clear_items' in d.buttons
    button = d.buttons['clear_items']
    assert button.compact and button.icon_name == 'clear'
    events = []
    d.action.connect(events.append)
    d._on_button('clear_items')
    assert events == ['clear_items']
    assert all(b.x() + b.width() <= d.width() - 18 for b in d.buttons.values() if b.compact), 'все кнопки помещаются в панель'
    d.close()


def test_dock_has_a_return_button_for_runaway_cats():
    d = DockWindow()
    assert 'return' in d.buttons
    button = d.buttons['return']
    assert button.label == 'Вернуть'
    assert 'убежав' in button.toolTip()
    assert button.geometry().right() < d.buttons['gift'].geometry().left(), 'кнопка не наезжает на подарок'
    assert d.buttons['release'].toolTip().endswith('кнопка «Вернуть»')
    d.close()


def test_windows_effects_fall_back_safely_without_a_window():
    from malyshata import win_effects
    assert win_effects.apply_acrylic(0) is False
    assert win_effects.disable_acrylic(0) is False


def test_empty_bed_blocks_click_through_and_can_be_grabbed():
    w = make_world(1)
    cat = w.cats[0]
    cat.x, cat.y = 300.0, 700.0
    bed = w.place_bed(900.0, 500.0)
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    ov._pointer = QPointF(bed.x, bed.y - 30.0)
    ov._update_hover(ov._pointer)
    assert ov._hover_bed_id == bed.id
    assert ov._should_pass_through() is False, 'клик по лежанке не должен уходить на рабочий стол'


def test_smart_dirty_region_skips_an_untouched_cat():
    w = make_world(2)
    moving, resting = w.cats
    moving.x, moving.y = 400.0, 500.0
    resting.x, resting.y = 1200.0, 500.0
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    ov._dirty_region()
    moving.x += 30.0
    region = ov._dirty_region()
    assert region.intersects(QRect(int(moving.x - 125), int(moving.y - 195), 250, 240))
    assert not region.intersects(QRect(int(resting.x - 125), int(resting.y - 195), 250, 240)), \
        'неподвижный котик не попадает в перерисовку'


def test_smart_dirty_region_is_empty_when_nothing_changed():
    w = make_world(1)
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    first = ov._dirty_region()
    assert not first.isEmpty(), 'на первом кадре рисуем всё'
    assert ov._dirty_region().isEmpty(), 'если ничего не изменилось — перерисовывать нечего'
    w.cats[0].x += 30.0
    moved = ov._dirty_region()
    assert not moved.isEmpty(), 'сдвиг котика возвращает его прямоугольник в перерисовку'
