"""HD-модели и пледик: ассеты, загрузчик, мир, интерфейс."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPainter
from PySide6.QtWidgets import QApplication

from malyshata import tv_art
from malyshata.blanket_dialog import BlanketDialog
from malyshata.cat_style import STYLES, style_for_slot
from malyshata.config import asset_path
from malyshata.dock import DockWindow
from malyshata.overlay import Overlay
from malyshata.pixel_art import DRAG_H, DRAG_W, HD_SCALE, SPRITE_H, SPRITE_W, PixelCatArt
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import World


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
              icon_stealing=False, wallet=1000)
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
                 'next_meow_at', 'next_bed_request_at', 'next_care_request_at', 'next_play_at'):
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
def test_hd_and_game_assets_are_complete():
    manifest = json.loads((asset_path('kittens_remaster') / 'manifest.json').read_text(encoding='utf-8'))
    classic_manifest = json.loads((asset_path('kittens') / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['frames'] == classic_manifest['frames']
    assert manifest['canvas'] == classic_manifest['canvas']
    assert manifest['anchor'] == classic_manifest['anchor']
    frames = manifest['frames']
    for style in STYLES:
        for root_name in ('kittens_remaster', 'kittens_blanket', 'kittens_hd', 'kittens_blanket_hd'):
            root = asset_path(root_name) / style.key
            assert sorted(p.stem for p in root.glob('*.png')) == sorted(frames), (root_name, style.key)
        for name in ('sit_front', 'walk_side_4'):
            assert Image.open(asset_path('kittens_remaster') / style.key / f'{name}.png').size == (SPRITE_W, SPRITE_H)
            assert Image.open(asset_path('kittens_hd') / style.key / f'{name}.png').size == (SPRITE_W * HD_SCALE, SPRITE_H * HD_SCALE)
        for name in ('drag_1', 'drag_6'):
            assert Image.open(asset_path('kittens_remaster') / style.key / f'{name}.png').size == (DRAG_W, DRAG_H)
            assert Image.open(asset_path('kittens_hd') / style.key / f'{name}.png').size == (DRAG_W * HD_SCALE, DRAG_H * HD_SCALE)
        for name in ('tv_1', 'tv_6'):
            assert Image.open(asset_path('kittens_remaster') / style.key / f'{name}.png').size == (tv_art.TV_W, tv_art.TV_H)
            assert Image.open(asset_path('kittens_blanket_hd') / style.key / f'{name}.png').size == (tv_art.TV_W * HD_SCALE, tv_art.TV_H * HD_SCALE)
        for name in frames:
            bp = asset_path('kittens_blanket') / style.key / f'{name}.png'
            rp = asset_path('kittens_remaster') / style.key / f'{name}.png'
            with Image.open(bp) as b, Image.open(rp) as r:
                assert b.size == r.size and b.mode == 'RGBA', bp
                assert b.tobytes() != r.tobytes(), bp
    icon = Image.open(asset_path('tv_bed_icon_remaster.png')).convert('RGBA')
    assert icon.size == (tv_art.TV_W, tv_art.TV_H)
    hd_icon = Image.open(asset_path('tv_bed_icon_hd.png')).convert('RGBA')
    assert hd_icon.size == (tv_art.TV_W * HD_SCALE, tv_art.TV_H * HD_SCALE)
    assert (Image.open(asset_path('kittens') / 'busya' / 'sit_front.png').convert('RGBA').tobytes()
            != Image.open(asset_path('kittens_remaster') / 'busya' / 'sit_front.png').convert('RGBA').tobytes())


def test_loader_shows_new_art_uses_blanket_everywhere_and_switches_to_hd(qt_app):
    bank = PixelCatArt()
    assert not hasattr(bank, 'set_remaster_enabled'), 'экспериментальный переключатель убран'
    bank.set_display_scale(1.0)
    cat = proxy('walk', blanket=False)
    plain = bank.sprite(cat, 0.4).toImage()
    assert (plain.width(), plain.height()) == (SPRITE_W, SPRITE_H)
    frame = bank.frame_name(cat, 0.4)
    assert bank.variant_for(cat, frame) == 'remaster'
    cat.blanket = True
    for mode in ('walk', 'sit', 'curious', 'belly', 'eat', 'drink', 'sleep', 'joy', 'landing',
                 'dragging', 'pull_card', 'chase_toy'):
        cat.mode = mode
        for stage in (('crouch', 'jump', 'land') if mode == 'chase_toy' else ('',)):
            cat.toy_stage = stage
            frame = bank.frame_name(cat, 0.4)
            assert bank.variant_for(cat, frame) == 'blanket', (mode, stage)
            cat.blanket = False
            no_blanket = bank.sprite(cat, 0.4).toImage()
            cat.blanket = True
            assert bank.frame_name(cat, 0.4) == frame
            assert image_bytes(bank.sprite(cat, 0.4).toImage()) != image_bytes(no_blanket), (mode, stage)
    cat.drag_phase = 1.3
    cat.mode = 'dragging'
    rendered = {}
    for on in (True, False):
        cat.blanket = on
        cat.drag_anchor_x = 200
        cat.drag_anchor_y = 95
        img = QImage(400, 310, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        bank.draw(p, cat, 0.4)
        p.end()
        rendered[on] = image_bytes(img)
    assert rendered[True] != rendered[False]
    # На HiDPI читается HD-кадр 4×: физический размер вдвое больше, DPR = 2,
    # а логический холст остаётся тем же, поэтому якоря и клики не меняются.
    bank.set_display_scale(2.0)
    try:
        for variant in ('remaster', 'blanket'):
            pm = bank._pixmap(STYLES[0].key, 'sit_front', variant)
            assert pm.devicePixelRatio() == 2.0
            assert (pm.width(), pm.height()) == (SPRITE_W * 2, SPRITE_H * 2)
            assert pm.width() / pm.devicePixelRatio() == SPRITE_W
            assert pm.height() / pm.devicePixelRatio() == SPRITE_H
    finally:
        bank.set_display_scale(1.0)
    assert (bank.sprite(proxy('sit'), 0.4).width(), bank.sprite(proxy('sit'), 0.4).height()) == (SPRITE_W, SPRITE_H)


def test_hd_cache_stays_bounded(qt_app):
    bank = PixelCatArt(max_entries=128)
    assert bank._cache_limit() == 128
    bank.set_display_scale(2.0)
    assert bank._cache_limit() == 32
    for i in range(40):
        bank._pixmap(STYLES[0].key, f'walk_{i % 4 + 1}')
        assert len(bank._cache) <= 32
    bank.set_display_scale(1.0)


def test_tv_art_uses_new_art_blanket_and_hd(qt_app):
    tv_art.clear_cache()
    tv_art.set_display_scale(1.0)
    tv = SimpleNamespace(x=200.0, y=220.0, id=1)
    watch = proxy('sleep', seed=1.37)

    def render(watcher):
        img = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        tv_art.paint_tv_bed(p, tv, watcher, 0.0)
        p.end()
        return img

    normal = render(watch)
    watch.blanket = True
    covered = render(watch)
    assert image_bytes(covered) != image_bytes(normal)
    assert any(key[1].startswith('blanket/') for key in tv_art.cache_keys())
    watch.blanket = False
    assert image_bytes(render(watch)) == image_bytes(normal)
    tv_art.set_display_scale(2.0)
    try:
        scene = tv_art._pixmap(STYLES[0].key, 'tv_1', blanket=True)
        assert scene.devicePixelRatio() == 2.0
        assert (scene.width(), scene.height()) == (tv_art.TV_W * 2, tv_art.TV_H * 2)
        icon = tv_art._pixmap('', 'tv_bed_icon')
        assert icon.devicePixelRatio() == 2.0
        assert (icon.width(), icon.height()) == (tv_art.TV_W * 2, tv_art.TV_H * 2)
    finally:
        tv_art.set_display_scale(1.0)
        tv_art.clear_cache()


# ------------------------------------------------------------------ мир
def test_blanket_does_not_change_action_or_its_progress():
    w = calm_world()
    cat = w.cats[0]
    for mode in ('dragging','landing','sit','walk','to_food','eat','drink','belly','sleep',
                 'watch_tv','chase_toy','pull_card','drag_icon','return_icon','leave'):
        cat.mode = mode
        cat.state_t = 0.251
        cat.pending = 'sleep'
        cat.sleep_until = 7.3
        cat.toy_stage = 'jump'
        cat.hop_offset = -31.0
        cat.tv_bed_id = 17
        before = (cat.mode, cat.state_t, cat.pending, cat.sleep_until, cat.toy_stage,
                  cat.hop_offset, cat.tv_bed_id, cat.x, cat.y)
        for expected in ('applied', 'removed'):
            assert w.toggle_blanket(cat) == expected
            assert cat.blanket == (expected == 'applied')
            assert before == (cat.mode, cat.state_t, cat.pending, cat.sleep_until, cat.toy_stage,
                              cat.hop_offset, cat.tv_bed_id, cat.x, cat.y)


def test_blanket_cat_can_fall_asleep_and_play():
    w = calm_world()
    cat = w.cats[0]
    assert w.toggle_blanket(cat) == 'applied'
    w._start_going_to_sleep(cat)
    assert cat.pending == 'sleep'
    cat.x, cat.y = cat.target_x, cat.target_y
    w._update_walk(cat, 1 / 60)
    assert cat.mode == 'sleep'
    w.update(1 / 60, QPointF(800, 450))
    assert cat.blanket and cat.mode == 'sleep'
    w._enter_sit(cat)
    assert cat.blanket and cat.mode == 'sit'
    w.set_fishing(True)
    assert cat.mode == 'chase_toy' and cat.blanket


def test_blanket_can_eat_pull_card_and_watch_tv():
    for activity in ('food', 'tv', 'card'):
        w = calm_world()
        cat = w.cats[0]
        w.wallet = 500
        assert w.toggle_blanket(cat) == 'applied'
        if activity == 'food':
            w.place_bowl('food', cat.x, cat.y)
            assert cat.mode == 'to_food' and cat.bowl_id is not None
        elif activity == 'card':
            assert w.request_card(manual=True) and cat.mode == 'fetch_card'
        else:
            bed = w.place_tv_bed(cat.x, cat.y, watcher_id=cat.id)
            assert bed.watcher_id == cat.id and cat.mode in ('to_tv', 'watch_tv')
        assert cat.blanket


def test_clear_blankets_also_removes_from_away_cats():
    w = calm_world(2)
    first, second = w.cats
    assert w.toggle_blanket(first) == 'applied'
    assert w.toggle_blanket(second) == 'applied'
    w.cats.remove(first)
    first.mode = 'away'
    w.away_cats.append(first)
    assert w.toggle_blanket(first) == 'busy'
    assert w.clear_blankets() == 2
    assert not first.blanket and not second.blanket


def test_blanket_costs_five_coins_and_removing_is_free():
    w = calm_world()
    cat = w.cats[0]
    w.wallet = 5
    assert w.toggle_blanket(cat) == 'applied'
    assert cat.blanket and w.wallet == 0
    assert w.toggle_blanket(cat) == 'removed'
    assert not cat.blanket and w.wallet == 0, 'снять пледик можно бесплатно'
    assert w.toggle_blanket(cat) == 'poor'
    assert not cat.blanket and w.wallet == 0
    w.wallet = 4
    assert w.toggle_blanket(cat) == 'poor'
    assert not cat.blanket


def test_blanket_dialog_toggles_specific_cat_and_clears_all(qt_app):
    w = calm_world(3)
    start_wallet = w.wallet
    dlg = BlanketDialog(w)
    dlg.show()
    qt_app.processEvents()
    assert len(dlg._buttons) == 3
    first, second = w.cats[0], w.cats[1]
    first_button = dlg._buttons[first.id]
    assert first_button.text() == 'Накинуть пледик'
    first_button.click()
    assert first.blanket and not second.blanket
    assert w.wallet == start_wallet - 5, 'накинуть пледик — 5 малышариков'
    assert first_button.text() == 'Снять пледик'
    assert dlg.status.text() == 'Укутано: 1 из 3'
    assert dlg.btn_clear.isEnabled()
    dlg._buttons[second.id].click()
    assert second.blanket
    assert w.wallet == start_wallet - 10
    assert dlg.status.text() == 'Укутано: 2 из 3'
    dlg.btn_clear.click()
    assert not first.blanket and not second.blanket
    assert dlg.status.text() == 'Укутано: 0 из 3'
    assert not dlg.btn_clear.isEnabled()
    dlg.close()


# ------------------------------------------------------------------ интерфейс
def test_settings_have_no_experimental_toggle(qt_app):
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    assert not hasattr(dlg, 'chk_experimental')
    values = dlg.result_values()
    assert 'experimental_models' not in values
    assert 'pixel_filter' in values and 'power_saving' in values
    dlg.close()


def test_dock_has_a_full_size_draggable_blanket_button(qt_app):
    d = DockWindow()
    d.show()
    qt_app.processEvents()
    button = d.buttons['blanket']
    assert not button.compact and button.draggable
    assert button.label == 'Пледик' and button.icon_name == 'blanket'
    assert 'пледик' in button.toolTip().lower() and '5' in button.toolTip()
    assert button.geometry().x() == d.buttons['tv'].geometry().x() + 65
    assert button.geometry().right() < d.buttons['release'].geometry().left()
    assert d.buttons['return'].geometry().right() < d.buttons['gift'].geometry().left()
    assert d.buttons['gift'].geometry().right() < d.buttons['music'].geometry().left()
    assert all(b.x() + b.width() <= d.width() - 18 for b in d.buttons.values() if b.compact)
    assert button.isVisible()
    assert not hasattr(d, 'set_blanket_available'), 'кнопка пледика больше не прячется'
    d.close()


def test_blanket_dock_action_starts_manual_mouse_placement():
    from malyshata.app import MalyshataApp

    started = []
    toasts = []

    class FakeOverlay:
        placement = None

        def start_placement(self, kind):
            started.append(kind)

    fake = SimpleNamespace(
        overlay=FakeOverlay(), _cats_visible=True, _sync_tray=lambda: None,
        world=SimpleNamespace(show_toast=lambda text, seconds=3.0: toasts.append(text)))
    MalyshataApp._on_dock_action(fake, 'blanket')
    assert started == ['blanket'], 'кнопка включает ручное накидывание мышкой'
    assert toasts and '5' in toasts[-1] and 'пледик' in toasts[-1].lower()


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
    assert cat.blanket and cat.mode == 'sit' and ov.placement is None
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


def test_all_blanket_files_load_in_qt_and_match_their_anchors(qt_app):
    bank = PixelCatArt()
    bank.set_display_scale(1.0)
    tv_art.set_display_scale(1.0)
    tv_art.clear_cache()
    manifest = json.loads((asset_path('kittens') / 'manifest.json').read_text(encoding='utf-8'))
    for style in STYLES:
        for name in manifest['frames']:
            large = name.startswith('drag_')
            tv = name.startswith('tv_')
            expected = manifest['drag_canvas' if large else 'tv_canvas' if tv else 'canvas']
            pix = bank._pixmap(style.key, name, 'blanket')
            assert [pix.width(), pix.height()] == expected and pix.hasAlphaChannel()
            if tv:
                assert tv_art._pixmap(style.key, name, blanket=True).toImage() == pix.toImage()


def test_toy_jump_phases_and_return_to_rest_keep_blanket():
    w = calm_world()
    cat = w.cats[0]
    assert w.toggle_blanket(cat) == 'applied'
    w.set_fishing(True)
    bank = PixelCatArt()
    cat.toy_stage = 'crouch'
    cat.toy_stage_start = w.t
    for dt, expected in ((.05, 'crouch'), (.11, 'jump'), (.15, 'jump'), (.16, 'land')):
        w.t += dt
        w._update_chase_toy(cat, dt)
        frame = bank.frame_name(cat, w.t)
        assert frame == expected and bank.variant_for(cat, frame) == 'blanket'
        if dt == .15:
            assert abs(cat.hop_offset + 44.) < .001
    w.set_fishing(False)
    w._enter_sit(cat)
    assert cat.blanket and cat.mode == 'sit'
