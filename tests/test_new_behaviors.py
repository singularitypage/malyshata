from __future__ import annotations

from types import SimpleNamespace

import pytest

from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter

from malyshata.cat_style import style_for_slot
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import World


ANCHORS = [(300, 300), (400, 370), (500, 440), (600, 510), (700, 300), (800, 370), (900, 440),
           (1000, 510), (1100, 300)]
NAMES = ['Фото', 'Музыка', 'Заметки', 'Котики', 'Документы', 'Рисунки', 'Видео', 'Игры', 'Архив']


def make_world(**kw):
    data = dict(width=1600, height=900, icon_anchors=ANCHORS, icon_names=NAMES, cat_count=3,
                rng_seed=17, cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0)
    data.update(kw)
    return World(**data)


def run(w, seconds, cursor=None):
    cur = cursor or QPointF(800, 450)
    for _ in range(int(round(seconds * 60))):
        w.update(1 / 60, cur)


def test_cats_curiously_look_at_desktop_icons():
    w = make_world(icon_curiosity=100, icon_mischief=0)
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0
    w.next_curiosity_at = 0.0
    cat = None
    for _ in range(900):
        run(w, 1 / 60)
        found = [c for c in w.cats if c.mode == 'curious']
        if found:
            cat = found[0]
            break
    assert cat is not None, 'котик должен подойти к значку и заинтересоваться'
    assert cat.curious_icon is not None
    ix, iy = w.icon_anchors[cat.curious_icon]
    assert cat.facing == (1 if ix >= cat.x else -1)
    assert abs(cat.y - min(w.max_y, iy + 96)) < 2.0
    # любопытство заканчивается, котик возвращается к обычной жизни
    run(w, 5.5)
    assert cat.mode != 'curious'


def test_very_rare_icon_drag_moves_icon_in_mouth_and_can_be_restored():
    w = make_world(icon_mischief=100, icon_curiosity=0)
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0
    initial = list(w.icon_anchors)
    events = []
    w.on_icon_moved = lambda i, x, y: events.append((i, x, y))
    w.next_icon_drag_at = 0.0
    seen = set()
    carried_idx = None
    for _ in range(1800):
        run(w, 1 / 60)
        seen.update(c.mode for c in w.cats)
        for c in w.cats:
            if c.carrying_icon is not None:
                carried_idx = c.carrying_icon
        if 'drag_icon' in seen and all(c.carrying_icon is None for c in w.cats):
            break
    assert 'sniff_icon' in seen and 'drag_icon' in seen
    assert carried_idx is not None
    assert events, 'перенос значка должен менять его координаты'
    assert w.icon_anchors[carried_idx] != initial[carried_idx]
    assert not any(c.carrying_icon is not None for c in w.cats)
    w.reset_icon_activity(initial)
    assert w.icon_anchors == initial
    assert all(c.curious_icon is None and c.carrying_icon is None for c in w.cats)


def test_icon_theft_uses_rope_and_click_on_cat_returns_it_home():
    w = make_world(icon_mischief=100, icon_curiosity=0)
    for c in w.cats:
        c.mode = 'sit'
        c.sleep_on_icon = False
        c.next_think = 999.0
    initial = list(w.icon_anchors)
    w.next_icon_drag_at = 0.0
    cat = None
    idx = None
    for _ in range(1800):
        run(w, 1 / 60)
        found = [c for c in w.cats if c.mode == 'drag_icon' and c.carrying_icon is not None]
        if found:
            cat = found[0]
            idx = cat.carrying_icon
            break
    assert cat is not None and idx is not None, 'котик должен начать тянуть ярлык'
    w.icon_mischief = 0
    w.next_icon_drag_at = 1e12
    from malyshata import pixel_art
    assert pixel_art.PixelCatArt().frame_name(cat, w.t).startswith('pull_'), 'тянет ярлык кадром верёвочки'
    moved_before = w.icon_anchors[idx]
    for _ in range(40):
        run(w, 1 / 60)
    assert w.icon_anchors[idx] != moved_before, 'ярлык едет вместе с котиком'
    assert w.icon_thief_at(QPointF(*w.icon_anchors[idx])) is cat
    # Короткий клик по котику-воришке — он бросает воровство и идёт возвращать ярлык.
    assert w.poke_cat(cat, QPointF(cat.x, cat.y - 60)) == 'icon_return'
    assert cat.mode == 'walk' and cat.pending == 'return_icon'
    for _ in range(60 * 25):
        run(w, 1 / 60)
        if cat.mode == 'sit' and cat.stolen_icon is None and cat.carrying_icon is None:
            break
    assert cat.mode == 'sit' and cat.stolen_icon is None and cat.carrying_icon is None
    assert w.icon_anchors[idx] == pytest.approx(initial[idx], abs=1.0), 'ярлык вернулся на родное место'


def test_icon_sliders_disable_task_and_configure_behaviour():
    w = make_world(icon_curiosity=0, icon_mischief=0)
    w.configure_icon_behavior(75, 0)
    assert w.icon_curiosity == 75 and w.icon_mischief == 0
    assert w.next_icon_drag_at > w.t + 1000
    w.configure_icon_behavior(0, 30)
    assert w.icon_mischief == 30 and w.next_icon_drag_at < w.t + 300


def test_catching_cursor_starts_joy_jumps_then_settles():
    w = make_world(cat_count=1)
    w.cats[0].mode = 'wake'; w.cats[0].state_t = 0; w.cats[0].state_dur = 99; w.cats[0].mode = 'sit'
    cat = w.cats[0]
    cat.mode = 'sit'; cat.x = 700.0; cat.y = 500.0; cat.next_think = 999.0
    w.cursor = QPointF(900, 450); w.prev_cursor = QPointF(900, 450)
    w._start_chase_cursor(cat, 'play', 5.0, (-62.0, 22.0))
    for _ in range(480):
        run(w, 1 / 60, QPointF(900, 450))
        if cat.mode == 'joy':
            break
    assert cat.mode == 'joy', 'догнав мышку, котик должен прыгать от радости'
    hops = []
    for _ in range(90):
        run(w, 1 / 60, QPointF(900, 450))
        hops.append(cat.hop_offset)
    assert min(hops) < -12.0, 'радость должна выглядеть как настоящие прыжки'
    assert max(hops) >= -0.1
    assert any(p.kind == 'heart' for p in w.particles)
    run(w, 4.0, QPointF(900, 450))
    assert cat.mode != 'joy'


def test_sprite_state_selection_uses_atlas_cycles_not_vector_eyes():
    from malyshata.pixel_art import PixelCatArt
    bank = PixelCatArt()
    cat = SimpleNamespace(style=style_for_slot(3), seed=1.3, x=0.0, y=0.0, scale=1.0, facing=1,
                          mode='chase_cursor', phase=0.4, hop_offset=0.0, state_t=0.2, state_dur=1.0,
                          pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False)
    for mode in ('chase_cursor', 'chase_toy', 'flee', 'fetch_card'):
        cat.mode = mode; assert bank.frame_name(cat, 0.3).startswith('walk_')
    cat.mode = 'joy'; assert bank.frame_name(cat, 0.3) == 'jump'
    cat.mode = 'sleep'; assert bank.frame_name(cat, 0.3).startswith('sleep')


def test_settings_graphics_options_roundtrip():
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False, 'pixel_filter': True,
                          'power_saving': True, 'night_schedule': False}, ['Буся'])
    assert dlg.chk_pixel.isChecked() and dlg.chk_power.isChecked()
    assert dlg.chk_night.isChecked() is False
    assert dlg.result_values()['night_schedule'] is False
    dlg.chk_night.setChecked(True)
    assert dlg.result_values()['night_schedule'] is True
    vals = dlg.result_values()
    assert vals['pixel_filter'] is True and vals['power_saving'] is True
    dlg.chk_pixel.setChecked(False)
    dlg.chk_power.setChecked(False)
    vals = dlg.result_values()
    assert vals['pixel_filter'] is False and vals['power_saving'] is False
    dlg.close()
    dlg2 = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    assert not dlg2.chk_pixel.isChecked() and not dlg2.chk_power.isChecked()
    assert dlg2.result_values()['pixel_filter'] is False
    assert dlg2.result_values()['power_saving'] is False
    assert dlg2.chk_night.isChecked() is True, 'ночной сон по расписанию включён по умолчанию'
    dlg2.close()


def test_settings_can_keep_rod_from_waking_sleepers():
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    assert dlg.chk_rod_sleep.isChecked() is True, 'по умолчанию удочка бережёт сон котиков'
    assert dlg.result_values()['fishing_spares_sleeping'] is True
    dlg.chk_rod_sleep.setChecked(False)
    assert dlg.result_values()['fishing_spares_sleeping'] is False
    dlg.close()
    dlg2 = SettingsDialog({'cat_count': 3, 'autostart': False, 'fishing_spares_sleeping': False}, ['Буся'])
    assert dlg2.chk_rod_sleep.isChecked() is False
    dlg2.close()


def test_settings_has_no_theme_choice_and_always_uses_classic():
    for stored in ('classic', 'experimental', 'что угодно', None):
        settings = {'cat_count': 3, 'autostart': False}
        if stored is not None:
            settings['ui_theme'] = stored
        dlg = SettingsDialog(settings, ['Буся'])
        assert not hasattr(dlg, 'theme_buttons'), 'выбора темы в настройках больше нет'
        assert dlg.result_values()['ui_theme'] == 'classic'
        assert dlg._theme == 'classic'
        dlg.close()


def test_settings_sliders_and_no_custom_photo_ui():
    settings = {'cat_count': 3, 'cursor_chase': True, 'auto_cards': True, 'autostart': False,
                'icon_curiosity': 55, 'icon_mischief': 4}
    dlg = SettingsDialog(settings, ['Муся', 'Мурка', 'Барсик'])
    assert not hasattr(dlg, 'photo_preview') and not hasattr(dlg, 'btn_choose')
    assert dlg.count_row.value() == 3 and dlg.count_row.slider.minimum() == 1
    assert dlg.count_row.slider.maximum() == 10, 'обычный лимит — десять котиков'
    assert dlg.curiosity_row.slider.value() == 55
    assert dlg.mischief_row.slider.value() == 4
    assert dlg.meow_volume_row.slider.value() == 100
    assert dlg.purr_volume_row.slider.value() == 100
    assert dlg.step_volume_row.slider.value() == 100
    assert dlg.music_volume_row.slider.value() == 100
    assert dlg.meow_volume_row.slider.maximum() == 200
    dlg.count_row.slider.setValue(5)
    dlg.curiosity_row.slider.setValue(80)
    dlg.mischief_row.slider.setValue(0)
    dlg.meow_volume_row.slider.setValue(180)
    dlg.purr_volume_row.slider.setValue(60)
    dlg.step_volume_row.slider.setValue(40)
    dlg.music_volume_row.slider.setValue(170)
    assert dlg.chk_sounds.isChecked() is True
    assert dlg.chk_music.isChecked() is False
    assert dlg.chk_steal.isChecked() is True
    dlg.chk_sounds.setChecked(False)
    dlg.chk_music.setChecked(True)
    dlg.chk_steal.setChecked(False)
    vals = dlg.result_values()
    assert vals['cat_count'] == 5 and vals['icon_curiosity'] == 80 and vals['icon_mischief'] == 0
    assert vals['sounds_on'] is False and vals['icon_stealing'] is False
    assert vals['music_on'] is True
    assert (vals['meow_volume'] == 180 and vals['purr_volume'] == 60
            and vals['step_volume'] == 40 and vals['music_volume'] == 170)
    assert 'photo_changed' not in vals
    dlg.close()


def test_settings_use_section_sidebar_and_roomy_scrollable_pages(qt_app):
    from PySide6.QtWidgets import QScrollArea

    dlg = SettingsDialog({'cat_count': 3, 'autostart': False}, ['Буся'])
    dlg.show()
    qt_app.processEvents()
    titles = []
    for index in range(dlg.stack.count()):
        dlg._show_page(index)
        qt_app.processEvents()
        assert dlg.stack.currentIndex() == index
        titles.append(dlg.page_title.text())
        scroll = dlg.stack.widget(index)
        assert isinstance(scroll, QScrollArea), 'каждый раздел прокручивается отдельно'
        content = scroll.widget()
        cards = [content.layout().itemAt(i).widget() for i in range(content.layout().count())]
        cards = [card for card in cards if card is not None]
        assert cards, 'в разделе есть карточки'
        for card in cards:
            assert card.width() <= scroll.viewport().width(), 'карточка не вылезает за край'
        for upper, lower in zip(cards, cards[1:]):
            assert upper.geometry().bottom() < lower.geometry().top(), 'карточки не наезжают друг на друга'
    assert titles == ['Котики', 'Звук', 'Графика', 'Значки', 'Ещё']
    assert dlg.nav_buttons[1].isChecked() is False
    dlg.nav_buttons[1].click()
    qt_app.processEvents()
    assert dlg.stack.currentIndex() == 1 and dlg.page_title.text() == 'Звук'
    assert dlg.nav_buttons[1].isChecked() and dlg.purr_volume_row.isVisible()
    dlg.close()


def test_not_every_cat_runs_to_bowl_immediately_but_some_come_later():
    w = make_world(cat_count=4, rng_seed=7)
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0
    bowl = w.place_bowl('food', 800, 600)
    immediate = [c for c in w.cats if c.mode == 'to_food' and c.bowl_id == bowl.id]
    assert len(immediate) == 1, 'сразу к миске должен броситься только один котик'
    assert w._bowl_reminders, 'кто-то из остальных должен заинтересоваться позже'
    assigned = {c.id for c in immediate}
    for _ in range(20 * 60):
        w.update(1 / 60, QPointF(800, 450))
        for c in w.cats:
            if c.bowl_id == bowl.id and c.mode in ('to_food', 'eat'):
                assigned.add(c.id)
    assert len(assigned) >= 2, 'позже к миске должен подойти другой котик'


def test_treats_bowl_is_placed_eaten_and_refilled():
    w = make_world(cat_count=3, rng_seed=5)
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0
    bowl = w.place_bowl('treats', 760, 610)
    assert bowl.kind == 'treat'
    assert any(c.mode == 'to_food' and c.bowl_id == bowl.id for c in w.cats), 'на вкусняшки должны среагировать'
    for _ in range(14 * 60):
        w.update(1 / 60, QPointF(800, 450))
    assert bowl.amount < 0.9
    before = bowl.amount
    w.refill_bowl(bowl)
    assert bowl.amount > before
    assert w.bowl_at(QPointF(bowl.x, bowl.y - 18)) is bowl


def test_tanya_praise_phrases_are_used_in_speech_bubbles():
    from malyshata.speech import TANYA_PRAISE, TENDER_LINES
    assert len(TANYA_PRAISE) >= 20 and len(set(TANYA_PRAISE)) == len(TANYA_PRAISE)
    assert all(any(form in phrase for form in ('Таня', 'Таню', 'Таней')) for phrase in TANYA_PRAISE)
    w = make_world(cat_count=2)
    w.next_praise_at = 0.0
    run(w, 0.5)
    texts = [p.text for p in w.particles if p.kind == 'text']
    assert any(text in TENDER_LINES for text in texts), texts
    # Фразы для Тани действительно звучат в облачке.
    cat = w.cats[0]
    w._say(cat, w._pick_phrase(cat, TANYA_PRAISE), 112.0, force=True)
    assert any(p.kind == 'text' and p.text in TANYA_PRAISE for p in w.particles)


def test_gift_text_is_warm_and_complete():
    from malyshata.gift_dialog import GIFT_TEXT, GIFT_TITLE
    assert GIFT_TITLE == 'Подарочек от Артура'
    for part in ('Дорогая Татьяна.', 'Хочу поздравить тебя от всей души', 'наступающим новым годом',
                 'я очень сильно тебя люблю и мне дико тебя не хватает',
                 'Я тебя очень-очень сильно люблю!'):
        assert part in GIFT_TEXT
    for gone in ('Сашк', 'Миш', 'маму', 'семь', 'вас', ' их '):
        assert gone not in GIFT_TEXT


def test_gift_subscription_key_restored_from_existing_admin_config():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel
    from malyshata.gift_dialog import (GIFT_CABINET_URL, GIFT_CLOSING, GIFT_PC_URL,
                                       GIFT_SITE_URL, GIFT_SUBSCRIPTION_URL, GIFT_TEXT, GiftDialog)
    assert 'Я тебя очень-очень сильно люблю!' in GIFT_TEXT
    assert GIFT_PC_URL.startswith('https://github.com/singularitypage/ArtishaConnect-Desktop/releases/download/')
    assert GIFT_PC_URL.endswith('ArtishaConnect-Setup-1.3.5-beta.exe')
    assert GIFT_SITE_URL == 'https://artishavpn.hopto.org/'
    assert GIFT_CABINET_URL.endswith('/cabinet')
    assert GIFT_SUBSCRIPTION_URL.startswith('https://artishavpn.hopto.org:1488/')
    assert len(GIFT_SUBSCRIPTION_URL.split('?', 1)[0].rsplit('/', 1)[-1]) == 36
    dlg = GiftDialog()
    texts = [w.text() for w in dlg.findChildren(QLabel)]
    links = [w for w in dlg.findChildren(QLabel) if GIFT_PC_URL in w.text()]
    assert links and 'Скачать Artisha Connect для ПК' in links[0].text()
    assert links[0].openExternalLinks()
    assert links[0].textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByMouse
    assert any(GIFT_CLOSING in t for t in texts)
    assert any(GIFT_SUBSCRIPTION_URL in t and 'Ключ подписки' in t for t in texts)
    all_text = chr(10).join(texts)
    assert 'Ключ Артура' in all_text
    assert 'tatyana.gift' not in all_text
    assert dlg.key_label.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse
    dlg.copy_key_button.click()
    assert QApplication.clipboard().text() == GIFT_SUBSCRIPTION_URL
    assert dlg.copy_key_button.text() == 'Скопировано ♥'
    dlg.close()


def test_dock_has_new_buttons_and_keeps_music_active_separately():
    from malyshata.dock import DockWindow
    dlg = DockWindow()
    assert {'treats', 'music', 'gift', 'quit', 'restore'}.issubset(dlg.buttons)
    assert dlg.buttons['treats'].geometry().x() == dlg.buttons['food'].geometry().x() + 65
    dlg.set_active_key('treats')
    dlg.set_music_active(True)
    assert dlg.buttons['treats'].active and dlg.buttons['music'].active
    dlg.set_active_key(None)
    assert dlg.buttons['music'].active, 'музыка не должна выключаться при смене инструмента'
    dlg.close()


def test_sound_events_fire_for_pet_wake_and_steps():
    w = make_world(cat_count=1, rng_seed=5)
    c = w.cats[0]
    seen = []
    w.sound_hook = seen.append
    c.mode = 'sleep'; c.sleep_until = 0
    w.poke_cat(c)
    assert 'meow' in seen
    c.mode = 'sit'; c.next_think = 999.0; c.hop_offset = 0.0
    seen.clear()
    w.poke_cat(c)
    assert 'purr' in seen
    seen.clear()
    c.mode = 'walk'; c.target_x = c.x + 240; c.target_y = c.y; c.state_t = 0; c.state_dur = 0
    c.walk_speed = 80.0; c.pending = ''; c.pet_until = -1.0; c.next_think = 999.0
    run(w, 2.0)
    assert seen.count('step') >= 1, seen


def test_sounds_assets_and_player_are_present_and_can_be_muted():
    from malyshata.config import asset_path
    from malyshata.sounds import CatSounds
    for name in ('purr.mp3', 'meow.mp3', 'step_grass.wav'):
        assert asset_path('sounds/' + name).is_file()
    sounds = CatSounds(asset_path('sounds'))
    sounds.set_enabled(False)
    assert sounds.play('purr') is False
    sounds.close()


def test_sound_volumes_are_separate_and_clamped():
    from malyshata.config import asset_path
    from malyshata.sounds import CatSounds
    sounds = CatSounds(asset_path('sounds'))
    try:
        assert sounds.volume('meow') == 100 and sounds.volume('purr') == 100 and sounds.volume('step') == 100
        assert sounds._effective_volume('meow') == pytest.approx(0.31)
        assert sounds._effective_volume('purr') == pytest.approx(0.38)
        assert sounds._effective_volume('step') == pytest.approx(0.5)
        sounds.set_volume('meow', 50)
        sounds.set_volume('purr', 200)
        sounds.set_volume('step', 200)
        assert sounds._effective_volume('meow') == pytest.approx(0.155)
        assert sounds._effective_volume('purr') == pytest.approx(0.76)
        assert sounds._effective_volume('step') == pytest.approx(1.0)
        if sounds._qt:
            assert sounds._qt_outputs['meow'].volume() == pytest.approx(0.155, abs=0.01)
            assert sounds._qt_outputs['purr'].volume() == pytest.approx(0.76, abs=0.01)
            assert sounds._qt_outputs['step'].volume() == pytest.approx(1.0, abs=0.01)
        sounds.set_volume('meow', 999)
        assert sounds.volume('meow') == 200
        sounds.set_volume('step', -5)
        assert sounds.volume('step') == 0
    finally:
        sounds.close()


def test_music_volume_is_adjustable_and_clamped(tmp_path):
    from malyshata.music import MusicPlayer
    player = MusicPlayer(tmp_path / 'missing.mp3')
    assert player.volume() == 100
    assert player._effective_volume() == pytest.approx(0.5)
    player.set_volume(150)
    assert player.volume() == 150 and player._effective_volume() == pytest.approx(0.75)
    player.set_volume(999)
    assert player.volume() == 200 and player._effective_volume() == pytest.approx(1.0)
    player.set_volume(-5)
    assert player.volume() == 0 and player._effective_volume() == pytest.approx(0.0)
    player.close()


def test_icon_stealing_can_be_switched_off_and_on():
    w = make_world(icon_mischief=100, icon_curiosity=0, icon_stealing=False)
    for c in w.cats:
        c.mode = 'sit'; c.next_think = 999.0; c.sleep_on_icon = False
    w.next_icon_drag_at = 0.0
    run(w, 4.0)
    assert all(c.mode == 'sit' for c in w.cats), 'при выключенном воровстве никто не тащит значки'
    w.configure_icon_behavior(0, 100, stealing=True)
    assert w.next_icon_drag_at < w.t + 30.0
    w.configure_icon_behavior(0, 100, stealing=False)
    assert w.next_icon_drag_at > w.t + 1000.0


def test_beds_are_priority_and_owned_beds_stay_with_owner():
    w = make_world(cat_count=3, rng_seed=3)
    for c in w.cats:
        c.mode = 'sit'; c.next_think = 999.0; c.sleep_on_icon = False
    c0, c1, c2 = w.cats
    bed = w.place_bed(c0.x, c0.y, owner_id=c0.id)
    assert bed in w.beds and bed.owner_id == c0.id
    assert c0.mode == 'walk' and c0.pending == 'sleep' and c0.sleep_bed_id == bed.id
    # Чужая лежанка не становится спальным местом для остальных.
    assert all((s is not None and s[3] is None)
               for s in (w._pick_sleep_spot(c1) for _ in range(30)))
    w._enter_sleep(c0)
    assert c0.sleep_bed_id == bed.id
    w.next_bed_request_at = 0.0
    w._bed_request_tick()
    assert any(p.kind == 'text' and p.text == 'Таня, поставь мне тоже лежанку' for p in w.particles)
    # Свободная общая лежанка всегда важнее пола.
    shared = w.place_bed(900.0, 600.0)
    assert all((s is not None and s[3] == shared.id)
               for s in (w._pick_sleep_spot(c1) for _ in range(30)))
    # Если все лежанки заняты, котик ложится на пол или греется рядом со спящим.
    c2.x, c2.y = shared.x, shared.y
    c2.mode = 'sleep'
    c2.sleep_bed_id = shared.id
    choices = [w._pick_sleep_spot(c1) for _ in range(30)]
    assert choices and all(s is not None and s[3] is None for s in choices)


def test_two_pets_flip_to_belly_and_scratch_extends_it():
    w = make_world(cat_count=1, rng_seed=5)
    c = w.cats[0]
    c.mode = 'sit'; c.next_think = 999.0; c.last_pet = -99.0; c.next_belly_at = 0.0
    assert w.poke_cat(c) == 'petted' and c.mode == 'sit'
    assert w.poke_cat(c) == 'belly' and c.mode == 'belly'
    from malyshata.pixel_art import PixelCatArt
    bank = PixelCatArt()
    assert bank.frame_name(c, w.t) == 'belly_1', 'перекат не должен пропускаться из-за поглаживания'
    before = c.state_dur
    assert w.poke_cat(c) == 'belly_rubbed'
    assert c.state_dur >= c.state_t + 2.8 and c.state_dur >= before
    assert any(p.kind == 'heart' for p in w.particles)
    run(w, 22.0)
    assert c.mode != 'belly', 'после почёсывания котик возвращается к обычной жизни'


def test_music_asset_and_installer_files_are_present():
    from pathlib import Path
    from malyshata.config import asset_path
    music = asset_path('music/columbina_lullaby.mp3')
    assert music.is_file() and music.stat().st_size > 1_000_000
    root = Path(__file__).resolve().parent.parent
    assert (root / 'Установить Малышат.bat').is_file()
    assert (root / 'install.ps1').is_file()


def test_treats_ui_icon_draws_picture():
    from PySide6.QtGui import QImage, QPainter
    from malyshata.ui_icons import paint_ui_icon
    im = QImage(80, 80, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    paint_ui_icon(p, 'treats', 40, 40, 72.0, accent='#f0ad46')
    p.end()
    painted = sum(1 for y in range(80) for x in range(80) if im.pixelColor(x, y).alpha() > 0)
    assert painted > 600, 'на кнопке «Вкусняшки» должна быть нарисована картинка'


def test_long_speech_bubble_dirty_rect_covers_full_caption_after_disappearing():
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from malyshata.effects_art import paint_particles, particle_bounds
    from malyshata.world import Particle
    part = Particle(kind='text', x=550.0, y=150.0, life=0.8, max_life=1.0, size=17.0,
                    text='Таня, ты сияешь ярче звёзд!', color='#5a3a50')
    w = SimpleNamespace(t=0.41, particles=[part])
    im = QImage(1100, 300, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    paint_particles(p, w)
    p.end()
    xs, ys = [], []
    for y in range(im.height()):
        for x in range(im.width()):
            if im.pixelColor(x, y).alpha() > 0:
                xs.append(x); ys.append(y)
    painted = QRectF(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
    bounds = particle_bounds(part)
    assert bounds.contains(painted), (bounds, painted)
    # Старый фиксированный прямоугольник 176×104 обрезал такие длинные фразы.
    assert painted.width() > 176.0

def test_blinks_have_irregular_3_to_6_second_gaps():
    from malyshata.pixel_art import PixelCatArt
    w = make_world(cat_count=1, rng_seed=5); c = w.cats[0]
    c.mode = 'sit'; c.sleep_until = 0.0; c.next_think = 999.0
    gaps = []; prev_next = c.next_blink_at; saw_blink = False; bank = PixelCatArt()
    for _ in range(60 * 26):
        w.update(1 / 60, QPointF(800, 450))
        if c.next_blink_at != prev_next:
            gaps.append(c.next_blink_at - w.t); prev_next = c.next_blink_at
        if c.blink_until > w.t:
            saw_blink = True
            assert bank.frame_name(c, w.t) in ('sit_quarter_blink', 'sit_front_blink')
    assert saw_blink and len(gaps) >= 4
    assert all(3.0 <= g <= 6.0 for g in gaps), gaps
    assert len({round(g, 2) for g in gaps}) >= 3, 'паузы должны быть нерегулярными'


def test_udochka_crouch_jump_land_and_hop_arc():
    from malyshata.world import TOY_CROUCH_SECONDS, TOY_JUMP_SECONDS, TOY_LAND_SECONDS
    w = make_world(cat_count=1, rng_seed=3)
    c = w.cats[0]; c.mode = 'sit'; c.sleep_until = 0.0; c.next_think = 999.0; c.x = 800; c.y = 500
    w.cursor = QPointF(1050, 500); w.prev_cursor = QPointF(1050, 500)
    w.set_fishing(True)
    order = []; starts = {}; min_hop = 0.0
    for _ in range(360):
        w.update(1 / 60, QPointF(1050, 500))
        if c.toy_stage and c.toy_stage not in starts:
            starts[c.toy_stage] = w.t; order.append(c.toy_stage)
        if c.toy_stage == 'jump': min_hop = min(min_hop, c.hop_offset)
        if 'land' in starts and c.toy_stage == '': break
    assert order[:3] == ['crouch', 'jump', 'land'], order
    assert abs((starts['jump'] - starts['crouch']) - TOY_CROUCH_SECONDS) < 0.03
    assert abs((starts['land'] - starts['jump']) - TOY_JUMP_SECONDS) < 0.03
    assert min_hop < -30.0
    # Посадка держится до конца своей фазы
    assert abs((w.t - starts['land']) - TOY_LAND_SECONDS) < 0.03
    assert TOY_CROUCH_SECONDS == 0.15 and TOY_LAND_SECONDS == 0.22


def test_call_turns_kitten_three_quarter_idle_into_front_facing_pose():
    from malyshata.pixel_art import PixelCatArt
    w = make_world(cat_count=1, rng_seed=3); c = w.cats[0]
    c.mode = 'sit'; c.sleep_until = 0.0; c.next_think = 999.0; c.x = 100; c.y = 300
    w.call_cats()
    cur = QPointF(800, 450); arrived = False
    for _ in range(60 * 8):
        w.update(1 / 60, cur)
        if c.mode == 'sit': arrived = True; break
    assert arrived and c.look_front_until > w.t
    bank = PixelCatArt(); assert bank.frame_name(c, w.t) == 'sit_front'
    c.look_front_until = -1.0; assert bank.frame_name(c, w.t) == 'sit_quarter'


def test_food_is_eaten_at_the_bowl_with_new_loop_final_lick_and_returns_to_sit():
    from malyshata.pixel_art import EAT_MOUTH_DX, EAT_MOUTH_DY, PixelCatArt
    from malyshata.world import BOWL_FOOD_TOP
    w = make_world(cat_count=3, rng_seed=5)
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0; c.sleep_until = 0.0
    bowl = w.place_bowl('food', 760, 610)
    cat = next(c for c in w.cats if c.mode == 'to_food' and c.bowl_id == bowl.id)
    side = cat.bowl_side
    for _ in range(60 * 15):
        w.update(1 / 60, QPointF(800, 450))
        if cat.mode == 'eat':
            break
    assert cat.mode == 'eat', 'котик должен подойти к миске и начать есть'
    assert abs(cat.x - (bowl.x + side * EAT_MOUTH_DX)) < 0.05
    assert abs(cat.y - (bowl.y + BOWL_FOOD_TOP - EAT_MOUTH_DY)) < 0.05
    assert cat.facing == (1 if side < 0 else -1), 'котик развёрнут к миске'
    # В кадре 3 язык находится ровно на корме в центре миски.
    assert abs((cat.x + cat.facing * EAT_MOUTH_DX) - bowl.x) < 0.05
    assert abs((cat.y + EAT_MOUTH_DY) - (bowl.y + BOWL_FOOD_TOP)) < 0.05
    assert bowl in w.bowls, 'миска остаётся на сцене — новые кадры её не содержат'
    assert not any(c is not cat and c.bowl_id == bowl.id and c.mode in ('to_food', 'eat') for c in w.cats), \
        'за одной миской одновременно ест только один котик'
    bank = PixelCatArt(); seq = []; x0, y0 = cat.x, cat.y
    for _ in range(60 * 8):
        w.update(1 / 60, QPointF(800, 450))
        if cat.mode != 'eat':
            break
        assert abs(cat.x - x0) < 1e-6 and abs(cat.y - y0) < 1e-6, 'лапы котика зафиксированы'
        name = bank.frame_name(cat, w.t)
        if not seq or seq[-1] != name:
            seq.append(name)
    assert seq[0] == 'eat_1', 'сначала котик смотрит на корм'
    assert seq[1:8] == ['eat_2', 'eat_3', 'eat_4', 'eat_5', 'eat_4', 'eat_5', 'eat_2'], seq
    assert seq[-1] == 'eat_6' and seq.count('eat_6') == 1, f'кадр 6 должен быть один раз: {seq}'
    assert cat.mode == 'sit', 'после облизывания котик возвращается в обычную позу'
    assert bowl.amount < 0.9, 'корм убывает во время еды'


def test_eating_keeps_paws_fixed_and_aligns_frame3_mouth_with_food_for_both_sides():
    from malyshata.pixel_art import EAT_MOUTH_DX, EAT_MOUTH_DY, EAT_SCALE
    from malyshata.world import BOWL_FOOD_TOP
    assert EAT_MOUTH_DX == 48.0 * EAT_SCALE and EAT_MOUTH_DY == -4.0 * EAT_SCALE
    assert EAT_SCALE == 0.70 and BOWL_FOOD_TOP == -34.0
    for side in (-1, 1):
        w = make_world(cat_count=1, rng_seed=5)
        cat = w.cats[0]
        cat.mode = 'sit'; cat.sleep_on_icon = False; cat.next_think = 999.0; cat.sleep_until = 0.0
        bowl = w.place_bowl('food', 760, 610)
        w._bowl_reminders.clear()
        w._send_cat_to_bowl(cat, bowl, side)
        for _ in range(60 * 15):
            w.update(1 / 60, QPointF(800, 450))
            if cat.mode == 'eat':
                break
        assert cat.mode == 'eat'
        assert cat.facing == (1 if side < 0 else -1)
        assert abs(cat.x - (bowl.x + side * EAT_MOUTH_DX)) < 0.05
        assert abs(cat.y - (bowl.y + BOWL_FOOD_TOP - EAT_MOUTH_DY)) < 0.05
        mouth_x = cat.x + cat.facing * EAT_MOUTH_DX
        mouth_y = cat.y + EAT_MOUTH_DY
        assert abs(mouth_x - bowl.x) < 0.05
        assert abs(mouth_y - (bowl.y + BOWL_FOOD_TOP)) < 0.05

def test_photo_pull_uses_left_photo_six_frame_steps_and_finishes_current_step():
    from malyshata.card_art import card_contains
    from malyshata.pixel_art import (PULL_ROPE_TIPS, PULL_STEP, PixelCatArt,
                                     pixel_cat_rope_tip, pull_frame_index)
    from malyshata.world import PULL_GAP, PULL_STRAIN_SECONDS
    assert PULL_GAP == 100.0 and PULL_STRAIN_SECONDS == 0.7
    bank = PixelCatArt()
    w = make_world()
    for c in w.cats:
        c.mode = 'sit'; c.sleep_on_icon = False; c.next_think = 999.0
        c.sleep_until = 0.0; c.groom_until = -1.0; c.pet_until = -1.0
        c.x = 700.0
    assert w.request_card(manual=True) is True
    card = w.card
    assert card.side == -1 and card.phase == 'fetch' and w._card_rect() is None
    cat = next(c for c in w.cats if c.id == card.carrier_id)
    assert cat.mode == 'fetch_card' and abs(cat.target_x - 90.0) < 0.01
    for _ in range(60 * 12):
        w.update(1 / 60, QPointF(800, 450))
        if card.phase == 'straining':
            break
    assert card.phase == 'straining' and cat.mode == 'pull_card'
    assert cat.facing == -1 and abs(cat.x - 90.0) < 0.01, 'котик слева, смотрит влево'
    center = QPointF(card.x + card.w / 2, card.y + card.h / 2)
    assert w._card_rect() is None and not card_contains(card, center), 'фото скрыто во время упора'
    strain_x = cat.x; strain_frames = set()
    for _ in range(30):
        w.update(1 / 60, QPointF(800, 450))
        assert card.phase == 'straining' and abs(cat.x - strain_x) < 0.01 and cat.facing == -1
        strain_frames.add(bank.frame_name(cat, w.t))
    assert len(strain_frames) >= 2, 'кадры походки сменяются уже во время упора'
    for _ in range(240):
        w.update(1 / 60, QPointF(800, 450))
        if card.phase == 'pulling':
            break
    assert card.phase == 'pulling' and w._card_rect() is not None
    assert abs(cat.x - strain_x) < 0.01 and cat.facing == -1
    assert card.x + card.w <= 0.01, 'в начале рывка фото ещё за левым краем'
    # Первые 180 мс — широкий упор кадра 1, котик и фото неподвижны.
    for _ in range(10):
        w.update(1 / 60, QPointF(800, 450))
    assert abs(cat.x - strain_x) < 0.01 and bank.frame_name(cat, w.t) == 'pull_1'
    for _ in range(2):
        w.update(1 / 60, QPointF(800, 450))
    assert abs((cat.x - strain_x) - PULL_STEP) < 0.01, 'на смене кадра — короткий шаг'
    assert bank.frame_name(cat, w.t) == 'pull_2'
    visible = max(0.0, min(w.W, card.x + card.w) - max(0.0, card.x))
    assert 0.0 < visible < card.w, 'после первого шага фото начинает выезжать слева'
    assert abs((card.x + card.w) - (cat.x - PULL_GAP)) < 0.01, 'фото следует за шагом с тем же зазором'
    tip = pixel_cat_rope_tip(cat, w.t)
    assert tip is not None
    frame_idx = pull_frame_index(cat.state_t)
    assert abs(tip[0] - (cat.x - PULL_ROPE_TIPS[frame_idx][0])) < 0.01
    assert tip[0] > card.x + card.w + 0.5, 'верёвочка продлевается от кончика влево к краю фото'
    # Идём до полного появления снимка и ловим момент, когда он доехал.
    reached = False
    for _ in range(60 * 20):
        w.update(1 / 60, QPointF(800, 450))
        if cat.mode == 'pull_card' and cat.pull_wait_finish:
            reached = True; break
    assert reached, 'фото должно полностью выехать'
    assert card.phase == 'pulling' and abs(card.x - card.target_x) < 0.01
    assert abs(card.y - card.target_y) < 0.01
    done_frame = cat.pull_frame
    w.update(1 / 60, QPointF(800, 450))
    assert cat.mode == 'pull_card' and card.phase == 'pulling' and cat.pull_frame == done_frame, \
        'текущий кадр-шаг доигрывается до конца'
    assert pixel_cat_rope_tip(cat, w.t) is not None
    for _ in range(60):
        w.update(1 / 60, QPointF(800, 450))
        if card.phase == 'settled':
            break
    assert card.phase == 'settled' and card.x == card.target_x and card.y == card.target_y
    assert abs(cat.x - (card.x + card.w + PULL_GAP)) < 0.01
    assert cat.mode == 'sit' and bank.frame_name(cat, w.t).startswith('sit_')
    assert cat.facing == -1, 'сидит справа от фото и смотрит на него влево'
    assert pixel_cat_rope_tip(cat, w.t) is None, 'верёвочка отпущена'
    assert 0 <= card.x and card.x + card.w <= w.W
    assert card_contains(card, QPointF(card.x + card.w / 2, card.y + card.h / 2))

def test_grass_step_sound_contains_16_slices_with_boost_headroom():
    import struct
    import wave
    from malyshata.config import asset_path
    from malyshata.sounds import CatSounds
    path = asset_path('sounds/step_grass.wav')
    assert path.is_file() and not asset_path('sounds/step_paw.wav').exists()
    assert CatSounds.SPEC['step'][0] == 'step_grass.wav'
    assert CatSounds.STEP_SLICES == 16 and CatSounds.STEP_SLICE_MS == 200
    w = wave.open(str(path), 'rb')
    assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == 44100
    assert abs(w.getnframes() / w.getframerate() - 3.2) < 1e-6
    values = struct.unpack('<%dh' % w.getnframes(), w.readframes(w.getnframes())); w.close()
    peak = max(abs(v) for v in values)
    # В файле заложен запас ×2 (пик ~−48 dBFS), а базовая громкость 0.5 в CatSounds
    # возвращает привычный уровень; запас нужен, чтобы ползунок мог прибавить шаги.
    assert CatSounds.SPEC['step'][2] == 500
    assert 0 < peak <= 140, f'громкость шага должна оставаться очень тихой, peak={peak}'
