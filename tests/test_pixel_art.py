from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from malyshata.cat_style import STYLES, style_for_slot
from malyshata.config import asset_path
from malyshata import pixel_art
from malyshata.pixel_art import (BELLY_ROLL_SECONDS, SPRITE_H, SPRITE_W, WALK_FRAME_SECONDS,
                                 WALK_SPEED, PixelCatArt)

ROOT = Path(__file__).resolve().parents[1]


def proxy(mode='sit', phase=0.0, **kw):
    data = dict(style=style_for_slot(0), seed=1.37, x=0.0, y=0.0, scale=1.0, facing=1,
                mode=mode, phase=phase, hop_offset=0.0, state_t=0.0, state_dur=1.0,
                pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False,
                blink_until=-1.0, next_blink_at=99.0, look_front_until=-1.0, toy_stage='')
    data.update(kw)
    return SimpleNamespace(**data)


def test_atlas_has_all_clean_transparent_frames_for_all_styles():
    required = {'sit_quarter', 'sit_front', 'sit_front_blink', 'sit_quarter_blink', 'sit_profile',
                'walk_1', 'walk_2', 'walk_3', 'walk_4', 'sleep', 'sleep_breath_1', 'sleep_breath_2',
                'crouch', 'jump', 'land', 'belly_1', 'belly_2', 'belly_3', 'belly_4', 'belly_5', 'belly_6',
                'eat_1', 'eat_2', 'eat_3', 'eat_4', 'eat_5', 'eat_6',
                'pull_1', 'pull_2', 'pull_3', 'pull_4', 'pull_5', 'pull_6'}
    for style in STYLES:
        for name in required:
            path = asset_path('kittens') / style.key / f'{name}.png'
            assert path.is_file(), path
            im = Image.open(path).convert('RGBA'); w, h = im.size
            assert (w, h) == (SPRITE_W, SPRITE_H)
            alpha = im.getchannel('A'); bb = alpha.getbbox()
            assert bb is not None and bb[0] > 0 and bb[1] > 0 and bb[2] < w and bb[3] < h
            assert alpha.crop((0, 0, w, 1)).getextrema() == (0, 0)
            assert alpha.crop((0, 0, 1, h)).getextrema() == (0, 0)
            assert alpha.crop((w - 1, 0, w, h)).getextrema() == (0, 0)
            assert alpha.crop((0, h - 1, w, h)).getextrema() == (0, 0)


def test_old_procedural_cat_renderer_is_removed_from_display_paths():
    assert not (ROOT / 'malyshata' / 'cat_art.py').exists()
    assert not hasattr(pixel_art, 'style_palette')
    assert not hasattr(PixelCatArt, '_build')
    src = (ROOT / 'malyshata' / 'pixel_art.py').read_text(encoding='utf-8')
    assert 'paint_cat(' not in src and 'QImage' not in src


def test_all_styles_use_direct_atlas_frames():
    bank = PixelCatArt(); keys = set()
    for style in STYLES:
        pm = bank.sprite(proxy('sit', style=style), 0.4)
        assert (pm.width(), pm.height()) == (SPRITE_W, SPRITE_H)
        keys.add(pm.cacheKey())
        assert pm.toImage().pixelColor(SPRITE_W // 2, SPRITE_H - 45).alpha() > 0
    assert len(keys) == len(STYLES)
    # В покое — только поза в три четверти; фронтальная — после «Позвать».
    c = proxy('sit', look_front_until=1.5)
    assert bank.frame_name(c, 0.2) == 'sit_front'
    assert bank.frame_name(proxy('sit'), 0.2) == 'sit_quarter'
    c.blink_until = 0.5; assert bank.frame_name(c, 0.2) == 'sit_front_blink'
    c.look_front_until = -1.0; assert bank.frame_name(c, 0.2) == 'sit_quarter_blink'


def test_pixel_filter_changes_cat_and_tv_frames_and_switches_back():
    from malyshata import pixel_art, tv_art
    c = proxy('sit')
    normal = PixelCatArt().sprite(c, 0.4).toImage()

    def sample(img):
        return [img.pixel(x, y) for y in range(0, img.height(), 3) for x in range(0, img.width(), 3)]

    def solid_neighbour_ratio(img):
        """Доля соседних непрозрачных пикселей одного цвета: у пиксельного кадра она высокая."""
        same = total = 0
        for y in range(img.height()):
            for x in range(img.width() - 1):
                a = img.pixel(x, y)
                b = img.pixel(x + 1, y)
                if ((a >> 24) & 255) and ((b >> 24) & 255):
                    total += 1
                    same += a == b
        return same / max(1, total)

    from PySide6.QtGui import QImage, QPainter
    tv = SimpleNamespace(x=200.0, y=220.0, id=1)
    watch = proxy('sleep', style=STYLES[0], seed=1.37)

    def render_tv():
        img = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        tv_art.paint_tv_bed(p, tv, watch, 0.0)
        p.end()
        return img

    tv_art.clear_cache()
    normal_tv = render_tv()
    pixel_art.set_pixel_filter(True)
    tv_art.set_pixel_filter(True)
    try:
        filtered = PixelCatArt().sprite(c, 0.4).toImage()
        assert filtered.size() == normal.size()
        assert sample(filtered) != sample(normal)
        assert (solid_neighbour_ratio(filtered) > 0.35
                and solid_neighbour_ratio(filtered) > solid_neighbour_ratio(normal) + 0.15), \
            'ретро-фильтр делает кадр крупнее пикселями'
        tv_art.clear_cache()
        filtered_tv = render_tv()
        assert sample(filtered_tv) != sample(normal_tv)
    finally:
        pixel_art.set_pixel_filter(False)
        tv_art.set_pixel_filter(False)
    assert PixelCatArt().sprite(c, 0.4).toImage().size() == normal.size()
    tv_art.clear_cache()
    assert sample(render_tv()) == sample(normal_tv), 'после выключения фильтра кадры снова обычные'


def test_walk_cycle_has_four_middle_row_frames_and_120ms_cadence():
    bank = PixelCatArt(); c = proxy('walk')
    names = []
    for i in range(5):
        c.state_t = i * WALK_FRAME_SECONDS + 0.001
        names.append(bank.frame_name(c, 0.1))
    assert names == ['walk_1', 'walk_2', 'walk_3', 'walk_4', 'walk_1']
    assert WALK_FRAME_SECONDS == 0.12 and 91.0 < WALK_SPEED < 92.0
    assert bank.frame_name(proxy('chase_cursor', state_t=0.061), 0.1).startswith('walk_')


def test_sleep_breathing_moves_only_back_pixels_and_keeps_face_paws_still():
    for style in STYLES:
        a = Image.open(asset_path('kittens') / style.key / 'sleep.png').convert('RGBA')
        b = Image.open(asset_path('kittens') / style.key / 'sleep_breath_2.png').convert('RGBA')
        assert a.tobytes() != b.tobytes()
        row = SPRITE_W * 4
        assert a.tobytes()[row * 125:] == b.tobytes()[row * 125:], style.key
        # разница только в верхней дуге спинки
        diff_rows = []
        for y in range(125):
            r0 = a.tobytes()[y * row:(y + 1) * row]; r2 = b.tobytes()[y * row:(y + 1) * row]
            if r0 != r2: diff_rows.append(y)
        assert diff_rows and min(diff_rows) < 80 and max(diff_rows) < 125


def test_belly_roll_runs_once_in_0_8s_holds_frame5_and_pet_shows_frame6():
    bank = PixelCatArt(); c = proxy('belly')
    assert BELLY_ROLL_SECONDS == 0.8
    pairs = [(0.01, 'belly_1'), (0.13, 'belly_2'), (0.25, 'belly_3'), (0.38, 'belly_4'),
             (0.51, 'belly_5'), (0.79, 'belly_5'), (0.81, 'belly_5'), (2.0, 'belly_5')]
    for st, expected in pairs:
        c.state_t = st; c.pet_until = -1.0
        assert bank.frame_name(c, 5.0) == expected
    c.state_t = 0.9; c.pet_until = 5.1
    assert bank.frame_name(c, 5.0) == 'belly_6'
    assert bank.frame_name(c, 5.2) == 'belly_5'


def test_breathing_uses_sleep_frame_and_is_visually_distinct_but_subtle():
    bank = PixelCatArt(); c = proxy('sleep')
    names = {bank.frame_name(c, i * 0.1) for i in range(60)}
    assert 'sleep' in names and len(names) >= 2


def test_eating_blinks_intro_then_loops_2_3_4_5_4_5_with_held_bite_and_final_lick():
    from malyshata.pixel_art import (EAT_BITE_SECONDS, EAT_FINISH_SECONDS,
                                     EAT_FRAME_SECONDS, EAT_LOOP_FRAMES)
    assert EAT_FRAME_SECONDS == 0.14 and EAT_BITE_SECONDS == 0.22
    assert EAT_FINISH_SECONDS == 0.14 and EAT_LOOP_FRAMES == (2, 3, 4, 5, 4, 5)
    bank = PixelCatArt(); c = proxy('eat')
    # 1 — взгляд на корм; затем 2→3→4→5→4→5, где кадр 3 держится 220 мс.
    cases = [(0.0, 'eat_1'), (0.139, 'eat_1'), (0.141, 'eat_2'), (0.279, 'eat_2'),
             (0.281, 'eat_3'), (0.499, 'eat_3'), (0.501, 'eat_4'), (0.639, 'eat_4'),
             (0.641, 'eat_5'), (0.779, 'eat_5'), (0.781, 'eat_4'), (0.919, 'eat_4'),
             (0.921, 'eat_5'), (1.059, 'eat_5'), (1.061, 'eat_2'), (1.25, 'eat_3'),
             (1.721, 'eat_4')]
    for st, expected in cases:
        c.state_t = st
        assert bank.frame_name(c, 0.1) == expected, (st, expected)
    # Кадр 6 (облизывает носик) не входит в цикл: он показывается один раз в конце.
    c.state_t = 0.42; assert bank.frame_name(c, 0.1) != 'eat_6'
    c.eat_finishing = True
    for st in (0.0, 0.07, 0.139):
        c.state_t = st
        assert bank.frame_name(c, 0.1) == 'eat_6'
    c.eat_finishing = False
    # Питьё и обнюхивание по-прежнему используют старую присевшую позу.
    assert bank.frame_name(proxy('drink'), 0.1) == 'crouch'
    assert bank.frame_name(proxy('sniff_icon'), 0.1) == 'crouch'


def test_pull_loops_six_frames_with_weighted_holds_and_rope_tip_table():
    from malyshata.pixel_art import (PULL_FRAME_SECONDS, PULL_ROPE_TIPS, PULL_STEP,
                                     pixel_cat_rope_tip)
    assert PULL_FRAME_SECONDS == (0.18, 0.12, 0.12, 0.18, 0.12, 0.12)
    assert abs(PULL_STEP - 26.0 * 0.78) < 1e-9 and len(PULL_ROPE_TIPS) == 6
    bank = PixelCatArt(); c = proxy('pull_card')
    cases = [(0.0, 'pull_1'), (0.179, 'pull_1'), (0.181, 'pull_2'), (0.299, 'pull_2'),
             (0.301, 'pull_3'), (0.419, 'pull_3'), (0.421, 'pull_4'), (0.599, 'pull_4'),
             (0.601, 'pull_5'), (0.719, 'pull_5'), (0.721, 'pull_6'), (0.839, 'pull_6'),
             (0.841, 'pull_1')]
    for st, expected in cases:
        c.state_t = st
        assert bank.frame_name(c, 0.1) == expected, (st, expected)
    tip = pixel_cat_rope_tip(proxy('pull_card', facing=-1, x=300.0, y=200.0, state_t=0.0), 0.1)
    assert tip is not None
    assert abs(tip[0] - (300.0 - PULL_ROPE_TIPS[0][0])) < 1e-6
    assert abs(tip[1] - (200.0 + PULL_ROPE_TIPS[0][1])) < 1e-6
    assert pixel_cat_rope_tip(proxy('sit'), 0.1) is None

def test_eating_frames_share_paw_pivot_and_show_six_distinct_poses():
    for style in STYLES:
        frames = [Image.open(asset_path('kittens') / style.key / f'eat_{i}.png').convert('RGBA')
                  for i in range(1, 7)]
        for i, im in enumerate(frames, 1):
            bb = im.getchannel('A').getbbox()
            assert bb is not None and pixel_art.PIVOT_Y - 1 <= bb[3] <= pixel_art.PIVOT_Y, \
                f'{style.key}/eat_{i}: лапки на опорной линии'
            assert bb[0] > 0 and bb[2] < SPRITE_W
        poses = [im.crop((0, 0, SPRITE_W, SPRITE_H - 60)).tobytes() for im in frames]
        assert len(set(poses)) == 6, f'{style.key}: все шесть кадров должны быть разными'

def test_pull_frames_keep_rope_sticking_out_toward_the_load():
    for style in STYLES:
        for i in range(1, 7):
            im = Image.open(asset_path('kittens') / style.key / f'pull_{i}.png').convert('RGBA')
            bb = im.getchannel('A').getbbox()
            assert bb is not None and bb[2] > pixel_art.PIVOT_X + 80, f'{style.key}/pull_{i}: верёвочка справа'
            assert pixel_art.PIVOT_Y - 2 <= bb[3] <= pixel_art.PIVOT_Y, f'{style.key}/pull_{i}: лапки у опорной линии'
