from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter

import malyshata.cat_art as cat_art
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


def test_running_cats_have_normal_round_eyes_not_wild_wide_eyes(monkeypatch):
    img = QImage(500, 500, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    seen_eyes = []
    orig = cat_art.draw_head
    def spy(*args, **kwargs):
        seen_eyes.append(kwargs.get('eyes'))
        return orig(*args, **kwargs)
    monkeypatch.setattr(cat_art, 'draw_head', spy)
    for mode in ('chase_cursor', 'chase_toy', 'flee', 'fetch_card'):
        seen_eyes.clear()
        cat = SimpleNamespace(style=style_for_slot(0), seed=1.3, x=0.0, y=0.0, scale=1.0, facing=1,
                              mode=mode, phase=0.4, hop_offset=0.0, state_t=0.2, state_dur=1.0,
                              pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False)
        cat_art.paint_cat(p, cat, 0.3)
        assert seen_eyes and seen_eyes[-1] == 'open', f'{mode}: глаза должны быть обычными'
    seen_eyes.clear()
    cat.mode = 'joy'
    cat_art.paint_cat(p, cat, 0.3)
    assert seen_eyes and seen_eyes[-1] == 'happy'
    p.end()


def test_settings_sliders_and_no_custom_photo_ui():
    settings = {'cat_count': 3, 'cursor_chase': True, 'auto_cards': True, 'autostart': False,
                'icon_curiosity': 55, 'icon_mischief': 4}
    dlg = SettingsDialog(settings, ['Мия', 'Луна', 'Тофу'])
    assert not hasattr(dlg, 'photo_preview') and not hasattr(dlg, 'btn_choose')
    assert dlg.count_row.value() == 3 and dlg.count_row.slider.minimum() == 1
    assert dlg.curiosity_row.slider.value() == 55
    assert dlg.mischief_row.slider.value() == 4
    dlg.count_row.slider.setValue(5)
    dlg.curiosity_row.slider.setValue(80)
    dlg.mischief_row.slider.setValue(0)
    assert dlg.chk_sounds.isChecked() is True
    assert dlg.chk_steal.isChecked() is True
    dlg.chk_sounds.setChecked(False)
    dlg.chk_steal.setChecked(False)
    vals = dlg.result_values()
    assert vals['cat_count'] == 5 and vals['icon_curiosity'] == 80 and vals['icon_mischief'] == 0
    assert vals['sounds_on'] is False and vals['icon_stealing'] is False
    assert 'photo_changed' not in vals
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
    from malyshata.speech import TANYA_PRAISE
    assert len(TANYA_PRAISE) >= 20 and len(set(TANYA_PRAISE)) == len(TANYA_PRAISE)
    assert all(any(form in phrase for form in ('Таня', 'Таню', 'Таней')) for phrase in TANYA_PRAISE)
    w = make_world(cat_count=2)
    w.next_praise_at = 0.0
    run(w, 0.5)
    texts = [p.text for p in w.particles if p.kind == 'text']
    assert any(text in TANYA_PRAISE for text in texts), texts


def test_gift_text_is_warm_and_complete():
    from malyshata.gift_dialog import GIFT_TEXT, GIFT_TITLE
    assert GIFT_TITLE == 'Подарочек от Артура'
    for part in ('Дорогая Татьяна.', 'Хочу поздравить тебя от всей души', 'наступающим новым годом',
                 'я очень сильно тебя люблю и мне дико тебя не хватает',
                 'Я тебя очень-очень сильно люблю!'):
        assert part in GIFT_TEXT
    for gone in ('Сашк', 'Миш', 'маму', 'семь', 'вас', ' их '):
        assert gone not in GIFT_TEXT


def test_gift_closing_links_and_year_present():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel
    from malyshata.gift_dialog import (GIFT_ACCOUNT_EMAIL, GIFT_CABINET_URL, GIFT_CLOSING, GIFT_PLAN_UNTIL,
                                       GIFT_PC_URL, GIFT_SITE_URL, GIFT_SUBSCRIPTION_URL, GIFT_TEXT, GiftDialog)
    assert 'Я тебя очень-очень сильно люблю!' in GIFT_TEXT
    assert GIFT_PC_URL.startswith('https://github.com/singularitypage/ArtishaConnect-Desktop/releases/download/')
    assert GIFT_PC_URL.endswith('ArtishaConnect-Setup-1.3.1-beta.exe')
    assert GIFT_SITE_URL == 'https://artishavpn.hopto.org/'
    assert GIFT_CABINET_URL.endswith('/cabinet')
    assert GIFT_ACCOUNT_EMAIL == 'tatyana.gift.artisha@gmail.com'
    assert GIFT_PLAN_UNTIL == '26 декабря 2027 года'
    assert GIFT_SUBSCRIPTION_URL.startswith('https://artishavpn.hopto.org:1488/')
    assert len(GIFT_SUBSCRIPTION_URL.rsplit('/', 1)[-1]) == 36
    dlg = GiftDialog()
    texts = [w.text() for w in dlg.findChildren(QLabel)]
    links = [w for w in dlg.findChildren(QLabel) if GIFT_PC_URL in w.text()]
    assert links and 'Скачать Artisha Connect для ПК' in links[0].text()
    assert links[0].openExternalLinks()
    assert links[0].textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByMouse
    assert any(GIFT_CLOSING in t for t in texts)
    assert any(GIFT_ACCOUNT_EMAIL in t for t in texts)
    assert any(GIFT_SUBSCRIPTION_URL in t for t in texts)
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
    for name in ('purr.mp3', 'meow.mp3', 'step_paw.wav'):
        assert asset_path('sounds/' + name).is_file()
    sounds = CatSounds(asset_path('sounds'))
    sounds.set_enabled(False)
    assert sounds.play('purr') is False
    sounds.close()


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


def test_bed_belongs_to_chosen_cat_and_others_can_still_sleep_anywhere():
    w = make_world(cat_count=3, rng_seed=3)
    for c in w.cats:
        c.mode = 'sit'; c.next_think = 999.0; c.sleep_on_icon = False
    c0, c1, c2 = w.cats
    bed = w.place_bed(c0.x, c0.y, owner_id=c0.id)
    assert bed in w.beds and bed.owner_id == c0.id
    assert c0.mode == 'walk' and c0.pending == 'sleep' and c0.sleep_bed_id == bed.id
    assert all((s is None or s[3] != bed.id) for s in (w._pick_sleep_spot(c1) for _ in range(30)))
    w._enter_sleep(c0)
    assert c0.sleep_bed_id == bed.id
    w.next_bed_request_at = 0.0
    w._bed_request_tick()
    assert any(p.kind == 'text' and p.text == 'Таня, поставь мне тоже лежанку' for p in w.particles)
    choices = [w._pick_sleep_spot(c0) for _ in range(30)]
    assert any(s is not None and s[3] == bed.id for s in choices)
    assert any(s is not None and s[3] != bed.id for s in choices), 'котики могут спать и не только на лежанке'


def test_two_pets_flip_to_belly_and_scratch_extends_it():
    w = make_world(cat_count=1, rng_seed=5)
    c = w.cats[0]
    c.mode = 'sit'; c.next_think = 999.0; c.last_pet = -99.0; c.next_belly_at = 0.0
    assert w.poke_cat(c) == 'petted' and c.mode == 'sit'
    assert w.poke_cat(c) == 'belly' and c.mode == 'belly'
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
