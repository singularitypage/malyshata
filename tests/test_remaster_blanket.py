"""Ремастер-модели и экспериментальный пледик: ассеты, загрузчик, мир, интерфейс."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPainter
from PySide6.QtWidgets import QApplication

from malyshata import tv_art
from malyshata.cat_style import STYLES, style_for_slot
from malyshata.config import asset_path
from malyshata.dock import DockWindow
from malyshata.overlay import Overlay
from malyshata.pixel_art import DRAG_H, DRAG_W, SPRITE_H, SPRITE_W, PixelCatArt
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import World

WALK_DIRS = ('front', 'front_side', 'side', 'back')
BLANKET_FRAMES = ([f'walk_{d}_{i}' for d in WALK_DIRS for i in range(1, 5)]
                  + [f'walk_{i}' for i in range(1, 5)])


def proxy(mode='walk', **kw):
    data = dict(style=style_for_slot(0), seed=1.37, x=800.0, y=500.0, scale=1.0, facing=1,
                mode=mode, phase=0.0, hop_offset=0.0, state_t=0.0, state_dur=1.0,
                pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False,
                blink_until=-1.0, next_blink_at=99.0, look_front_until=-1.0, toy_stage='',
                walk_dir='side', drag_anchor_x=0.0, drag_anchor_y=0.0, drag_angle=0.0,
                drag_phase=0.0, blanket=False)
    data.update(kw)
    return SimpleNamespace(**data)


def calm_world(cat_count: int = 1) -> World:
    w = World(width=1600, height=900, icon_anchors=[], cat_count=cat_count, rng_seed=12,
              cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
              icon_stealing=False)
    for cat in w.cats:
        cat.mode = 'sit'
        cat.next_think = 999.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.pet_until = -1.0
        cat.groom_until = -1.0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
    for name in ('next_card_at', 'next_curiosity_at', 'next_icon_drag_at', 'next_praise_at',
                 'next_meow_at', 'next_bed_request_at', 'next_play_at'):
        setattr(w, name, 1e12)
    w._bowl_reminders = []
    return w


def image_bytes(img: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buffer, 'PNG')
    buffer.close()
    return bytes(data)


# ------------------------------------------------------------------ ассеты
def test_remaster_and_blanket_assets_are_complete():
    remaster = asset_path('kittens_remaster')
    classic = asset_path('kittens')
    blanket = asset_path('kittens_blanket')
    remaster_manifest = json.loads((remaster / 'manifest.json').read_text(encoding='utf-8'))
    classic_manifest = json.loads((classic / 'manifest.json').read_text(encoding='utf-8'))
    assert remaster_manifest['frames'] == classic_manifest['frames']
    assert remaster_manifest['canvas'] == classic_manifest['canvas']
    assert remaster_manifest['anchor'] == classic_manifest['anchor']
    for style in STYLES:
        for name in remaster_manifest['frames']:
            assert (remaster / style.key / f'{name}.png').is_file(), (style.key, name)
        for name in ('sit_front', 'walk_side_4'):
            assert Image.open(remaster / style.key / f'{name}.png').size == (SPRITE_W, SPRITE_H)
        for name in ('drag_1', 'drag_6'):
            assert Image.open(remaster / style.key / f'{name}.png').size == (DRAG_W, DRAG_H)
        for name in ('tv_1', 'tv_6'):
            assert Image.open(remaster / style.key / f'{name}.png').size == (tv_art.TV_W, tv_art.TV_H)
        blanket_names = sorted(p.stem for p in (blanket / style.key).glob('*.png'))
        assert blanket_names == sorted(BLANKET_FRAMES), style.key
        for name in ('walk_1', 'walk_front_side_3'):
            im = Image.open(blanket / style.key / f'{name}.png').convert('RGBA')
            assert im.size == (SPRITE_W, SPRITE_H)
            assert im.getchannel('A').getbbox() is not None
    icon = Image.open(asset_path('tv_bed_icon_remaster.png')).convert('RGBA')
    assert icon.size == (tv_art.TV_W, tv_art.TV_H)
    # Ремастер действительно отличается от классики, а пледик — от обычной ходьбы.
    assert (Image.open(classic / 'busya' / 'sit_front.png').convert('RGBA').tobytes()
            != Image.open(remaster / 'busya' / 'sit_front.png').convert('RGBA').tobytes())
    assert (Image.open(remaster / 'busya' / 'walk_side_1.png').convert('RGBA').tobytes()
            != Image.open(blanket / 'busya' / 'walk_side_1.png').convert('RGBA').tobytes())


def test_remaster_loader_switches_art_and_uses_blanket_frames_for_walking(qt_app):
    bank = PixelCatArt()
    cat = proxy('walk', blanket=False)
    classic = bank.sprite(cat, 0.4).toImage()
    bank.set_remaster_enabled(True)
    try:
        remaster = bank.sprite(cat, 0.4).toImage()
        assert image_bytes(remaster) != image_bytes(classic)
        frame = bank.frame_name(cat, 0.4)
        assert bank.variant_for(cat, frame) == 'remaster'
        cat.blanket = True
        frame = bank.frame_name(cat, 0.4)
        assert frame.startswith('walk_')
        assert bank.variant_for(cat, frame) == 'blanket'
        blanket = bank.sprite(cat, 0.4).toImage()
        assert image_bytes(blanket) != image_bytes(remaster)
        # Для сидения пледик-кадров нет: рисуем обычный ремастер.
        cat.mode = 'sit'
        assert bank.variant_for(cat, bank.frame_name(cat, 0.4)) == 'remaster'
    finally:
        bank.set_remaster_enabled(False)
    cat.mode = 'walk'
    cat.blanket = False
    assert image_bytes(bank.sprite(cat, 0.4).toImage()) == image_bytes(classic)


def test_tv_art_uses_remaster_frames_and_icon(qt_app):
    tv = SimpleNamespace(x=200.0, y=220.0, id=1)
    watch = proxy('sleep', seed=1.37)

    def render(watcher):
        img = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        tv_art.paint_tv_bed(p, tv, watcher, 0.0)
        p.end()
        return img

    tv_art.set_remaster_enabled(False)
    tv_art.clear_cache()
    classic_empty = render(None)
    classic_scene = render(watch)
    tv_art.set_remaster_enabled(True)
    try:
        remaster_empty = render(None)
        remaster_scene = render(watch)
        assert image_bytes(remaster_empty) != image_bytes(classic_empty)
        assert image_bytes(remaster_scene) != image_bytes(classic_scene)
    finally:
        tv_art.set_remaster_enabled(False)
        tv_art.clear_cache()


# ------------------------------------------------------------------ мир
def test_blanket_cat_walks_and_does_not_go_to_sleep():
    w = calm_world(1)
    cat = w.cats[0]
    assert w.toggle_blanket(cat) == 'applied'
    assert cat.blanket and cat.mode == 'walk'
    cat.pending = 'sleep'
    w._start_going_to_sleep(cat)
    assert cat.mode == 'walk' and cat.pending == '' and cat.blanket
    w.update(1 / 60, QPointF(800.0, 450.0))
    assert cat.mode == 'walk'
    # Даже после достижения цели котик в пледике выбирает новый маршрут.
    cat.x, cat.y = cat.target_x, cat.target_y
    for _ in range(240):
        w.update(1 / 60, QPointF(800.0, 450.0))
    assert cat.blanket and cat.mode == 'walk'
    assert w.toggle_blanket(cat) == 'removed'
    assert not cat.blanket


def test_blanket_cat_is_not_distracted_by_food_card_tv_or_fishing():
    w = calm_world(1)
    cat = w.cats[0]
    assert w.toggle_blanket(cat) == 'applied'
    w.place_bowl('food', 900.0, 500.0)
    assert cat.bowl_id is None and cat.mode == 'walk'
    assert w.request_card(manual=True) is False
    w.wallet = 500
    bed = w.place_tv_bed(cat.x, cat.y, watcher_id=cat.id)
    assert bed is not None and bed.watcher_id is None and cat.mode == 'walk'
    w.set_fishing(True)
    assert cat.mode == 'walk'
    w.set_fishing(False)
    w.update(1 / 60, QPointF(800.0, 450.0))
    assert cat.mode == 'walk'


def test_blanket_rejects_busy_modes_and_clears_when_experimental_disabled():
    w = calm_world(1)
    cat = w.cats[0]
    for mode in ('dragging', 'leave', 'fetch_card', 'pull_card', 'drag_icon', 'return_icon'):
        cat.mode = mode
        assert w.toggle_blanket(cat) == 'busy', mode
        assert cat.blanket is False
    cat.mode = 'sleep'
    assert w.toggle_blanket(cat) == 'applied'
    assert cat.mode == 'walk' and cat.blanket
    w.set_experimental_models(False)
    assert cat.blanket is False and w.experimental_models is False
    assert w.toggle_blanket(cat) == 'disabled'
    w.set_experimental_models(True)
    assert w.toggle_blanket(cat) == 'applied'
    # clear_blankets снимает пледик и с ушедшего гулять котика.
    w2 = calm_world(2)
    first, second = w2.cats
    assert w2.toggle_blanket(first) == 'applied'
    assert w2.toggle_blanket(second) == 'applied'
    w2.cats.remove(first)
    first.mode = 'away'
    w2.away_cats.append(first)
    assert w2.clear_blankets() == 2
    assert not first.blanket and not second.blanket


# ------------------------------------------------------------------ интерфейс
def test_settings_have_a_separate_experimental_toggle(qt_app):
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    assert hasattr(dlg, 'chk_experimental')
    assert dlg.chk_experimental.isChecked() is True
    assert dlg.result_values()['experimental_models'] is True
    dlg.chk_experimental.setChecked(False)
    assert dlg.result_values()['experimental_models'] is False
    dlg.close()
    dlg2 = SettingsDialog({'cat_count': 3, 'autostart': False, 'experimental_models': False}, ['Буся'])
    assert dlg2.chk_experimental.isChecked() is False
    dlg2.close()


def test_dock_has_a_compact_draggable_blanket_button(qt_app):
    d = DockWindow()
    d.show()
    qt_app.processEvents()
    button = d.buttons['blanket']
    assert button.compact and button.draggable
    assert 'пледик' in button.toolTip().lower()
    assert all(b.x() + b.width() <= d.width() - 18 for b in d.buttons.values() if b.compact)
    assert 'blanket' in d.buttons and d.buttons['quit'].geometry().x() > button.geometry().x()
    assert button.isVisible()
    d.set_blanket_available(False)
    assert not button.isVisible()
    d.set_blanket_available(True)
    assert button.isVisible()
    d.close()


def test_blanket_button_emits_drag_signals_but_not_click(qt_app):
    d = DockWindow()
    d.show()
    qt_app.processEvents()
    events = []
    d.drag_started.connect(lambda key: events.append(('start', key)))
    d.drag_finished.connect(lambda key, pos: events.append(('finish', key)))
    d.action.connect(lambda key: events.append(('click', key)))
    button = d.buttons['blanket']
    center = button.rect().center()

    def push(kind, local, button_state, buttons_state):
        global_pos = QPointF(button.mapToGlobal(local))
        event = QMouseEvent(kind, QPointF(local), global_pos, button_state, buttons_state,
                            Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(button, event)

    push(QEvent.Type.MouseButtonPress, center, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    for step in range(1, 5):
        push(QEvent.Type.MouseMove, center + QPoint(step * 9, -step * 4),
             Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    push(QEvent.Type.MouseButtonRelease, center + QPoint(40, -20),
         Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    assert events[0] == ('start', 'blanket')
    assert events[-1] == ('finish', 'blanket')
    assert all(kind != 'click' for kind, *_ in events)
    d.close()


def test_overlay_blanket_placement_toggle_drop_and_ghost(qt_app):
    w = calm_world(1)
    cat = w.cats[0]
    cat.x, cat.y = 800.0, 500.0
    ov = Overlay(w, None, QPoint(0, 0), QSize(int(w.W), int(w.H)))
    ov.resize(int(w.W), int(w.H))
    pos = QPointF(cat.x, cat.y - 60.0)
    ov.start_placement('blanket')
    assert ov.placement == 'blanket'
    assert 'пледик' in ov._placement_hint_text().lower()
    press = QMouseEvent(QEvent.Type.MouseButtonPress, pos, pos, Qt.MouseButton.LeftButton,
                        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    ov.mousePressEvent(press)
    assert cat.blanket and cat.mode == 'walk' and ov.placement is None
    # Бросок с панели: тот же переключатель, но без режима расстановки.
    assert ov.drop_blanket(pos) is True
    assert not cat.blanket
    assert ov.drop_blanket(pos) is True
    assert cat.blanket
    ov.set_blanket_drag(True)
    assert ov._blanket_drag and not ov._should_pass_through()
    ov._reset_dirty_tracking()
    ov._pointer = QPointF(700.0, 400.0)
    assert not ov._dirty_region().isEmpty()
    ov.set_blanket_drag(False)
    img = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    ov._paint_blanket_ghost(p, QPointF(200.0, 150.0))
    p.end()
    assert any(image_bytes(img))
    w.set_experimental_models(False)
    ov.start_placement('blanket')
    assert ov.placement is None
