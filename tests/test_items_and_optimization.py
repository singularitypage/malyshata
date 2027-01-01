from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, QSize, Qt
from PySide6.QtTest import QTest

from malyshata import graphics
from malyshata.cat_style import STYLES
from malyshata.overlay import Overlay
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import TV_BED_COST, World

ROOT = Path(__file__).resolve().parents[1]


def calm(w: World) -> None:
    for cat in w.cats:
        cat.mode = 'sit'
        cat.next_think = 999.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.sleep_bed_id = None
        cat.pet_until = -1.0
        cat.groom_until = -1.0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
        cat.bowl_id = None
        cat.tv_bed_id = None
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
    data = dict(width=1600, height=900, icon_anchors=[], cat_count=1, rng_seed=112,
                cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
                icon_stealing=False, wallet=0)
    data.update(kw)
    w = World(**data)
    calm(w)
    return w


def make_overlay(w: World) -> Overlay:
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    return ov


def test_bed_can_be_dragged_and_a_sleeping_cat_travels_with_it():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    bed = w.place_bed(700.0, 500.0)
    cat.x, cat.y = bed.x, bed.y
    cat.mode = 'sleep'
    cat.sleep_bed_id = bed.id
    cat.sleep_until = w.t + 999.0
    assert w.begin_bed_drag(bed, QPointF(700.0, 470.0)) is True
    assert w.held_bed() is bed
    w.update(1 / 60, QPointF(900.0, 520.0))
    assert bed.x == pytest.approx(900.0, abs=2.0)
    assert bed.y == pytest.approx(550.0, abs=2.0)
    assert cat.x == pytest.approx(bed.x, abs=2.0)
    assert cat.y == pytest.approx(bed.y, abs=2.0)
    w.update(1 / 60, QPointF(980.0, 520.0))
    w.end_bed_drag()
    assert w.hold_bed_id is None
    assert bed.x == pytest.approx(980.0, abs=2.0)
    assert cat.x == pytest.approx(bed.x, abs=2.0)
    assert cat.mode == 'sleep'


def test_overlay_drags_a_bed_with_mouse():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    cat.x, cat.y = 200.0, 750.0
    bed = w.place_bed(700.0, 500.0)
    ov = make_overlay(w)
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 470))
    assert ov._press_candidate is not None and ov._press_candidate['kind'] == 'bed'
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'bed' and w.hold_bed_id == bed.id
    w.update(1 / 60, QPointF(900.0, 520.0))
    assert bed.x == pytest.approx(900.0, abs=2.0)
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(950, 520))
    assert ov._drag_kind is None and w.hold_bed_id is None
    assert bed.x == pytest.approx(950.0, abs=2.0)
    assert ov._press_candidate is None


def test_overlay_grabs_and_removes_bed_under_sleeping_cat_by_lower_edge():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    bed = w.place_bed(700.0, 500.0)
    cat.x, cat.y = bed.x, bed.y
    cat.mode = 'sleep'
    cat.sleep_bed_id = bed.id
    cat.sleep_until = w.t + 999.0
    ov = make_overlay(w)
    # Нижняя часть коврика (центр лежанки) — это лежанка, а не котик.
    QTest.mousePress(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 470))
    assert ov._press_candidate is not None and ov._press_candidate['kind'] == 'bed'
    ov._press_candidate['at'] -= 1.0
    ov._maybe_begin_drag()
    assert ov._drag_kind == 'bed' and w.hold_bed_id == bed.id
    QTest.mouseRelease(ov, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 470))
    assert bed.x == pytest.approx(700.0, abs=1.0)
    # ПКМ по тому же месту убирает лежанку и будит соню, не отправляя его гулять.
    QTest.mouseClick(ov, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 470))
    assert bed not in w.beds
    assert cat.mode == 'sit' and cat in w.cats and cat.sleep_bed_id is None


def test_dragging_a_cat_onto_a_bed_puts_it_to_sleep_there():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    bed = w.place_bed(800.0, 500.0)
    assert w.begin_cat_drag(cat, QPointF(400.0, 400.0))
    feet = w._drag_feet_dy() * cat.scale
    w.cursor = QPointF(bed.x, bed.y - feet)
    w.end_cat_drag()
    assert cat.mode == 'landing' and cat.drop_bed_id == bed.id
    for _ in range(60 * 12):
        w.update(1 / 60, w.cursor)
        if cat.mode == 'sleep' and cat.sleep_bed_id == bed.id:
            break
    assert cat.mode == 'sleep' and cat.sleep_bed_id == bed.id
    assert bed.owner_id == cat.id


def test_dragging_a_cat_onto_a_tv_bed_makes_it_the_watcher():
    w = make_world(cat_count=1, wallet=500)
    cat = w.cats[0]
    tv = w.place_tv_bed(800.0, 500.0)
    assert tv is not None
    calm(w)
    tv.watcher_id = None
    cat.x, cat.y = 400.0, 600.0
    assert w.begin_cat_drag(cat, QPointF(400.0, 400.0))
    feet = w._drag_feet_dy() * cat.scale
    w.cursor = QPointF(tv.x, tv.y - feet)
    w.end_cat_drag()
    assert cat.mode == 'landing' and cat.drop_tv_id == tv.id
    for _ in range(60 * 12):
        w.update(1 / 60, w.cursor)
        if cat.mode == 'watch_tv':
            break
    assert cat.mode == 'watch_tv' and cat.tv_bed_id == tv.id
    assert tv.watcher_id == cat.id


def test_icon_drag_callback_reports_start_and_end_for_smooth_snap_toggle():
    w = make_world(cat_count=1, icon_anchors=[(700.0, 300.0)], icon_names=['Фото'])
    cat = w.cats[0]
    cat.x, cat.y = 400.0, 500.0
    cat.facing = 1
    cat.curious_icon = 0
    states = []
    w.on_icon_drag_state = states.append
    w.icon_mischief = 0
    w.next_icon_drag_at = 1e12
    w._begin_icon_drag(cat)
    assert cat.mode == 'drag_icon' and cat.carrying_icon == 0
    w.update(1 / 60, w.cursor)
    assert states == [True], 'на время переноса привязка к сетке снимается'
    for _ in range(60 * 14):
        w.update(1 / 60, w.cursor)
        if cat.mode != 'drag_icon':
            break
    assert states == [True, False], 'после переноса привязка к сетке возвращается'


def test_bridge_toggles_desktop_snap_once_per_drag(monkeypatch):
    from malyshata import icon_bridge
    calls = []
    monkeypatch.setattr(icon_bridge, 'set_desktop_icon_snap',
                        lambda enabled: calls.append(enabled) or True)
    bridge = object.__new__(icon_bridge.DesktopIconBridge)
    bridge._snap_restore_needed = False
    bridge._on_world_icon_drag_state(True)
    bridge._on_world_icon_drag_state(True)
    bridge._on_world_icon_drag_state(False)
    bridge._on_world_icon_drag_state(False)
    assert calls == [False, True]


def test_removing_a_bed_wakes_its_sleeping_cat():
    w = make_world(cat_count=1)
    cat = w.cats[0]
    bed = w.place_bed(700.0, 500.0)
    cat.x, cat.y = bed.x, bed.y
    cat.mode = 'sleep'
    cat.sleep_bed_id = bed.id
    cat.sleep_until = w.t + 999.0
    assert w.remove_bed(bed) is True
    assert bed not in w.beds
    assert cat.mode == 'sit' and cat.sleep_bed_id is None


def test_right_click_removes_placed_items_and_refunds_the_tv_bed():
    w = make_world(cat_count=1, wallet=500)
    ov = make_overlay(w)
    cat = w.cats[0]
    bowl = w.place_bowl('food', 700.0, 500.0)
    bed = w.place_bed(900.0, 500.0)
    tv = w.place_tv_bed(1200.0, 500.0)
    assert tv is not None and w.wallet == 500 - TV_BED_COST
    calm(w)
    cat.x, cat.y = 200.0, 750.0
    tv.watcher_id = None
    QTest.mouseClick(ov, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(700, 500 - 18))
    assert w.bowls == [], 'ПКМ по миске убирает её'
    QTest.mouseClick(ov, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(900, 500 - 30))
    assert w.beds == [], 'ПКМ по лежанке убирает её'
    QTest.mouseClick(ov, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(1200, 450))
    assert w.tv_beds == [], 'ПКМ по ТВ-кровати убирает её'
    assert w.wallet == 500, 'заплаченные за ТВ-кровать малышарики вернулись'


def test_clear_all_items_removes_everything_and_refunds_purchases():
    w = make_world(cat_count=2, wallet=500)
    for cat in w.cats:
        cat.x, cat.y = 200.0, 750.0
    assert w.place_tv_bed(700.0, 500.0) is not None
    assert w.place_tv_bed(1000.0, 500.0) is not None
    w.place_bowl('food', 1200.0, 500.0)
    w.place_bowl('water', 1300.0, 600.0)
    w.place_bed(600.0, 600.0)
    assert w.wallet == 500 - TV_BED_COST * 2
    removed, refund = w.remove_all_items()
    assert (removed, refund) == (5, TV_BED_COST * 2)
    assert not w.bowls and not w.beds and not w.tv_beds
    assert w.wallet == 500
    assert all(c.mode != 'watch_tv' and c.tv_bed_id is None for c in w.cats)
    assert w.remove_all_items() == (0, 0)
    assert w.hold_bed_id is None and w.hold_bowl_id is None and w.hold_tv_id is None


def test_tv_bed_removal_wakes_and_moves_the_watcher_safely():
    w = make_world(cat_count=1, wallet=500)
    cat = w.cats[0]
    cat.x, cat.y = 700.0, 500.0
    tv = w.place_tv_bed(700.0, 500.0, watcher_id=cat.id)
    assert tv is not None and tv.watcher_id == cat.id
    cat.mode = 'watch_tv'
    cat.tv_bed_id = tv.id
    refund = w.remove_tv_bed(tv)
    assert refund == TV_BED_COST
    assert w.wallet == 500 and not w.tv_beds
    assert cat.mode == 'sit' and cat.tv_bed_id is None
    assert 0 <= cat.x <= w.W and 0 <= cat.y <= w.H


def test_gallery_loads_photos_lazily_and_keeps_only_two_covers():
    from malyshata.app import LazyPhotoCovers
    from malyshata.moments import MOMENTS
    covers = LazyPhotoCovers(MOMENTS, max_cached=2)
    assert len(covers) == len(MOMENTS) == 11
    assert covers.loads == 0, 'на старте ни одно фото ещё не должно читаться'
    first = covers[0]
    assert covers.loads == 1 and first is not None and not first.isNull()
    assert (first.width(), first.height()) == (744, 700)
    covers[1]
    assert covers.loads == 2
    key = first.cacheKey()
    assert covers[0].cacheKey() == key, 'повторный показ берётся из кэша'
    assert covers.loads == 2
    for idx in range(2, 8):
        assert covers[idx] is not None
    assert covers.loads == 8
    assert len(covers._cache) <= 2, 'в памяти остаются только последние обложки'


def test_overlay_paints_a_card_from_the_lazy_gallery_on_demand(qt_app):
    from malyshata.app import LazyPhotoCovers
    from malyshata.moments import MOMENTS
    from malyshata.world import CARD_H, CARD_W, CardState
    w = make_world(cat_count=1)
    covers = LazyPhotoCovers(MOMENTS)
    w.card = CardState(phase='settled', x=590.0, y=170.0, w=CARD_W, h=CARD_H,
                       target_x=590.0, target_y=170.0, quote_idx=0, side=-1, carrier_id=-1)
    ov = Overlay(w, covers, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    assert covers.loads == 0
    assert not ov.grab().isNull()
    assert covers.loads == 1, 'фото читается в момент первой отрисовки открытки'


def test_card_cover_no_longer_uses_pillow():
    source = (ROOT / 'malyshata' / 'card_art.py').read_text(encoding='utf-8')
    assert 'from PIL' not in source and 'import PIL' not in source


def test_sprite_cache_is_bounded_and_evicts_the_oldest_frame(qt_app):
    from malyshata.pixel_art import PixelCatArt
    bank = PixelCatArt(max_entries=3)
    key = STYLES[0].key
    for frame in ('walk_1', 'walk_2', 'walk_3', 'walk_4'):
        assert not bank._pixmap(key, frame).isNull()
    assert len(bank._cache) == 3
    assert ('remaster', key, 'walk_1') not in bank._cache
    assert ('remaster', key, 'walk_4') in bank._cache
    assert PixelCatArt().max_entries <= 128


def test_retro_pixel_filter_is_softer_than_before():
    assert graphics.PIXEL_BLOCK == 2, 'блок 2 px вместо прежних 4 px'


def test_app_icon_cat_fills_most_of_the_icon():
    from PIL import Image
    icon = Image.open(ROOT / 'malyshata' / 'assets' / 'app_icon.png').convert('RGBA')
    assert icon.size == (512, 512)
    assert (ROOT / 'malyshata' / 'assets' / 'app_icon.ico').is_file()
    px = icon.load()
    xs = []
    ys = []
    for y in range(icon.height):
        for x in range(icon.width):
            r, g, b, a = px[x, y]
            if a > 200 and max(r, g, b) < 130:
                xs.append(x)
                ys.append(y)
    assert max(xs) - min(xs) + 1 >= 300, 'котик должен занимать большую часть иконки'
    assert max(ys) - min(ys) + 1 >= 380


def test_settings_clear_items_button_reports_count_and_refund():
    calls = []

    def clear(announce=True):
        calls.append(announce)
        return (3, 150)

    dlg = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'], items_callback=clear)
    dlg.btn_clear_items.click()
    assert calls == [False]
    text = dlg.items_status.text()
    assert '3' in text and '150' in text and 'вернулось' in text
    dlg.close()
    empty = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'],
                           items_callback=lambda announce=True: (0, 0))
    empty.btn_clear_items.click()
    assert 'нет предметов' in empty.items_status.text()
    empty.close()
