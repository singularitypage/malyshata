"""Арт-слой обновления: висящий котик, прогулки в четырёх ракурсах, ТВ-лежанка."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageChops, ImageDraw

from malyshata import pixel_art, tv_art
from malyshata.cat_style import STYLES, style_for_key, style_for_slot
from malyshata.config import asset_path
from malyshata.pixel_art import (DRAG_ANCHOR_X, DRAG_ANCHOR_Y, DRAG_FEET_DY, DRAG_H, DRAG_W,
                                 PIVOT_Y, SPRITE_H, SPRITE_W, PixelCatArt)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tools' / 'kitten_sources'
WALK_DIRS = ('front', 'front_side', 'side', 'back')
NEW_DRAG = [f'drag_{i}' for i in range(1, 7)]
NEW_TV = [f'tv_{i}' for i in range(1, 7)]
NEW_WALK = [f'walk_{d}_{i}' for d in WALK_DIRS for i in range(1, 5)]
TV_ROWS = ('persik', 'tofu', 'chernika', 'miya')
SOURCE_SHEETS = {'busya': 'busya', 'miya': 'white', 'luna': 'white', 'vanil': 'white',
                 'chernika': 'tuxedo', 'tofu': 'peach', 'persik': 'orange'}


def proxy(mode='sit', **kw):
    data = dict(style=style_for_slot(0), seed=1.37, x=0.0, y=0.0, scale=1.0, facing=1,
                mode=mode, phase=0.0, hop_offset=0.0, state_t=0.0, state_dur=1.0,
                pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False,
                blink_until=-1.0, next_blink_at=99.0, look_front_until=-1.0, toy_stage='',
                walk_dir='', drag_anchor_x=0.0, drag_anchor_y=0.0, drag_angle=0.0, drag_phase=0.0)
    data.update(kw)
    return SimpleNamespace(**data)


def load(style_key: str, name: str) -> Image.Image:
    return Image.open(asset_path('kittens') / style_key / f'{name}.png').convert('RGBA')


def assert_clean_canvas(im: Image.Image, name: str) -> None:
    alpha = im.getchannel('A')
    bb = alpha.getbbox()
    assert bb is not None, name
    w, h = im.size
    assert alpha.crop((0, 0, w, 1)).getextrema() == (0, 0), name
    assert alpha.crop((0, h - 1, w, h)).getextrema() == (0, 0), name
    assert alpha.crop((0, 0, 1, h)).getextrema() == (0, 0), name
    assert alpha.crop((w - 1, 0, w, h)).getextrema() == (0, 0), name


# ----------------------------------------------------------------- артефакты на диске
def test_new_frames_exist_for_all_styles_with_clean_edges():
    for style in STYLES:
        for name in NEW_DRAG:
            im = load(style.key, name)
            assert im.size == (DRAG_W, DRAG_H), (style.key, name, im.size)
            assert_clean_canvas(im, f'{style.key}/{name}')
        for name in NEW_WALK:
            im = load(style.key, name)
            assert im.size == (SPRITE_W, SPRITE_H), (style.key, name, im.size)
            assert_clean_canvas(im, f'{style.key}/{name}')
            # лапы каждого кадра прогулки стоят на общей опорной линии (допуск 1 px на сглаживание)
            assert PIVOT_Y - 1 <= im.getchannel('A').getbbox()[3] <= PIVOT_Y, (style.key, name)
        for name in NEW_TV:
            im = load(style.key, name)
            assert im.size == (tv_art.TV_W, tv_art.TV_H), (style.key, name, im.size)
            assert_clean_canvas(im, f'{style.key}/{name}')
    icon = Image.open(asset_path('tv_bed_icon.png')).convert('RGBA')
    assert icon.size == (tv_art.TV_W, tv_art.TV_H)
    assert_clean_canvas(icon, 'tv_bed_icon')


def test_drag_frames_are_six_distinct_poses_per_style():
    for style in STYLES:
        frames = [load(style.key, f'drag_{i}') for i in range(1, 7)]
        assert len({im.tobytes() for im in frames}) == 6, style.key
        # разные кадры отличаются именно телом/лапами при общей голове
        bodies = [im.crop((0, DRAG_ANCHOR_Y + 60, DRAG_W, DRAG_H)).tobytes() for im in frames]
        assert len(set(bodies)) == 6, style.key


def test_manifest_records_new_frames_and_shared_constants():
    manifest = json.loads((asset_path('kittens') / 'manifest.json').read_text(encoding='utf-8'))
    frames = set(manifest['frames'])
    for name in NEW_DRAG + NEW_TV + NEW_WALK:
        assert name in frames, name
    for old in ('walk_1', 'walk_2', 'walk_3', 'walk_4', 'sit_quarter', 'belly_6', 'eat_6', 'pull_6'):
        assert old in frames, old
    assert manifest['drag_canvas'] == [DRAG_W, DRAG_H]
    assert manifest['drag_anchor'] == [DRAG_ANCHOR_X, DRAG_ANCHOR_Y]
    assert manifest['drag_feet_dy'] == DRAG_FEET_DY
    assert manifest['walk_views'] == list(WALK_DIRS)
    assert manifest['tv_canvas'] == [tv_art.TV_W, tv_art.TV_H]
    assert manifest['tv_anchor'] == [tv_art.TV_ANCHOR_X, tv_art.TV_ANCHOR_Y]
    assert manifest['tv_icon'] == 'tv_bed_icon.png'


def test_drag_constants_are_exported_from_pixel_art():
    for name in ('DRAG_W', 'DRAG_H', 'DRAG_ANCHOR_X', 'DRAG_ANCHOR_Y', 'DRAG_FEET_DY'):
        assert name in pixel_art.__all__, name
        assert hasattr(pixel_art, name), name
    assert (pixel_art.DRAG_W, pixel_art.DRAG_H) == (DRAG_W, DRAG_H)
    assert (DRAG_ANCHOR_X, DRAG_ANCHOR_Y) == (168, 64)
    assert DRAG_FEET_DY == 158.0


def test_busya_frames_have_transparent_background_without_white_boxes():
    folder = asset_path('kittens') / 'busya'
    files = sorted(folder.glob('*.png'))
    assert len(files) == 62
    for path in files:
        im = Image.open(path).convert('RGBA')
        bbox = im.getchannel('A').getbbox()
        assert bbox is not None, path.name
        body = im.getchannel('A').crop(bbox)
        opaque = sum(body.histogram()[32:])
        coverage = opaque / (body.width * body.height)
        # у кадра с белым прямоугольным фоном альфа заполняла бы почти весь bbox
        assert coverage < 0.9, (path.name, coverage)


# ----------------------------------------------------------------- голова висящего котика
def test_drag_frames_keep_head_under_anchor_and_feet_at_measured_distance():
    bottoms = []
    for style in STYLES:
        centers = []
        for i in range(1, 7):
            im = load(style.key, f'drag_{i}'); px = im.load()
            # загривок/голова под якорем и чуть ниже него непрозрачны во всех кадрах
            assert px[DRAG_ANCHOR_X, DRAG_ANCHOR_Y][3] > 200, (style.key, i)
            assert px[DRAG_ANCHOR_X, DRAG_ANCHOR_Y + 8][3] > 200, (style.key, i)
            # центр массы головной полосы (уши..щека) не гуляет между кадрами
            xs = [x for y in range(DRAG_ANCHOR_Y - 12, DRAG_ANCHOR_Y + 44)
                  for x in range(im.width) if px[x, y][3] > 128]
            centers.append(sum(xs) / len(xs))
            bottoms.append(im.getchannel('A').getbbox()[3])
        assert max(centers) - min(centers) <= 4.0, (style.key, centers)
        assert all(abs(c - DRAG_ANCHOR_X) <= 12.0 for c in centers), (style.key, centers)
    # DRAG_FEET_DY — расстояние от якоря до самого нижнего пикселя любого кадра
    assert max(bottoms) - DRAG_ANCHOR_Y == DRAG_FEET_DY
    assert DRAG_ANCHOR_Y + DRAG_FEET_DY < DRAG_H


def test_luna_and_vanil_are_tints_of_miya_for_new_frames():
    for name in NEW_DRAG + NEW_WALK + NEW_TV:
        base = load('miya', name)
        for extra in ('luna', 'vanil'):
            tinted = load(extra, name)
            assert base.getchannel('A').tobytes() == tinted.getchannel('A').tobytes(), (name, extra)
            assert base.tobytes() != tinted.tobytes(), (name, extra)


# ----------------------------------------------------------------- выбор кадров
@pytest.mark.parametrize('phase,expected', [
    (0.0, 'drag_1'), (0.999, 'drag_1'), (1.0, 'drag_2'), (2.75, 'drag_3'),
    (4.2, 'drag_5'), (5.5, 'drag_6'), (6.0, 'drag_1'), (6.9, 'drag_1'), (7.0, 'drag_2'),
])
def test_dragging_frame_name_is_floor_of_continuous_phase(phase, expected):
    name = PixelCatArt().frame_name(proxy('dragging', drag_phase=phase), 0.0)
    assert name == expected
    assert name.startswith('drag_') and 1 <= int(name.split('_')[1]) <= 6


def test_walk_dir_selects_directional_cycle_and_empty_keeps_old_walk():
    bank = PixelCatArt()
    for view in WALK_DIRS:
        c = proxy('walk', walk_dir=view)
        names = []
        for i in range(5):
            c.state_t = i * pixel_art.WALK_FRAME_SECONDS + 0.001
            names.append(bank.frame_name(c, 0.1))
        assert names == [f'walk_{view}_{i}' for i in (1, 2, 3, 4, 1)], (view, names)
        # быстрые состояния используют тот же выбор ракурса, но с FAST_FRAME_SECONDS
        assert bank.frame_name(proxy('chase_cursor', walk_dir=view, state_t=0.061), 0.1) == f'walk_{view}_2'
        assert bank.frame_name(proxy('chase_cursor', walk_dir=view, state_t=0.121), 0.1) == f'walk_{view}_3'
        # обычная скорость: 1 кадр = 120 мс
        assert bank.frame_name(proxy('walk', walk_dir=view, state_t=0.239), 0.1) == f'walk_{view}_2'
        assert bank.frame_name(proxy('walk', walk_dir=view, state_t=0.241), 0.1) == f'walk_{view}_3'
    # пустой, отсутствующий или неизвестный walk_dir — старые кадры walk_1..4
    for extra in ({'walk_dir': ''}, {'walk_dir': None}, {}, {'walk_dir': 'bogus'}):
        c = proxy('walk', **extra)
        if not extra:
            del c.walk_dir
        names = []
        for i in range(5):
            c.state_t = i * pixel_art.WALK_FRAME_SECONDS + 0.001
            names.append(bank.frame_name(c, 0.1))
        assert names == ['walk_1', 'walk_2', 'walk_3', 'walk_4', 'walk_1'], (extra, names)
        c2 = proxy('chase_cursor', state_t=0.061, **extra)
        if not extra:
            del c2.walk_dir
        assert bank.frame_name(c2, 0.1) == 'walk_2'


def test_new_walking_modes_and_landing_frame():
    from malyshata import pixel_art as pa
    assert 'to_tv' in pa.WALK_LIKE and 'leave' in pa.WALK_LIKE
    assert 'WALK_LIKE' in pa.__all__ and 'FAST_LIKE' in pa.__all__
    assert set(pa.FAST_LIKE) <= set(pa.WALK_LIKE)
    bank = PixelCatArt()
    for mode in ('to_tv', 'leave'):
        c = proxy(mode, walk_dir='side', state_t=0.121)
        assert bank.frame_name(c, 0.1) == 'walk_side_2', mode
        c = proxy(mode, walk_dir='', state_t=0.121)
        assert bank.frame_name(c, 0.1) == 'walk_2', mode
        assert bank.frame_name(proxy(mode, walk_dir='front', state_t=0.001), 0.1) == 'walk_front_1'
    # посадка после переноски показывает существующий статичный кадр 'land'
    assert bank.frame_name(proxy('landing', walk_dir='front', state_t=0.0), 0.1) == 'land'
    for style in STYLES:
        assert load(style.key, 'land').size == (SPRITE_W, SPRITE_H)


# ----------------------------------------------------------------- рисование в QPainter
def render_drag(cat, w=560, h=460):
    from PySide6.QtGui import QImage, QPainter
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    PixelCatArt().draw(p, cat, 0.0)
    p.end()
    return img


def alpha_at(img, x, y):
    return (img.pixel(x, y) >> 24) & 255


def alpha_centroid(img):
    sx = sy = total = 0
    for y in range(img.height()):
        for x in range(img.width()):
            a = alpha_at(img, x, y)
            if a:
                sx += x * a; sy += y * a; total += a
    assert total > 0
    return sx / total, sy / total


def diff_pixels(a, b):
    assert (a.width(), a.height()) == (b.width(), b.height())
    return sum(1 for y in range(a.height()) for x in range(a.width()) if a.pixel(x, y) != b.pixel(x, y))


def diff_amount(a, b):
    """Суммарная разница яркости кадров: плавный кроссфейд меняет её постепенно."""
    assert (a.width(), a.height()) == (b.width(), b.height())
    data_a = bytes(a.constBits())
    data_b = bytes(b.constBits())
    return sum(abs(x - y) for x, y in zip(data_a, data_b))


def test_dragging_draw_rotates_around_anchor_and_positive_angle_swings_right(qt_app):
    centroids = {}
    for angle in (-0.35, 0.0, 0.35):
        cat = proxy('dragging', style=style_for_key('persik'), x=60.0, y=60.0,
                    drag_anchor_x=260.0, drag_anchor_y=90.0, drag_angle=angle, drag_phase=0.0)
        img = render_drag(cat)
        # голова остаётся под курсором (якорь) при любом повороте
        assert alpha_at(img, 260, 90) > 200, angle
        assert alpha_at(img, 260, 96) > 200, angle
        centroids[angle] = alpha_centroid(img)[0]
    # положительный drag_angle уводит тело вправо, отрицательный — влево
    assert centroids[0.35] > centroids[0.0] + 12.0, centroids
    assert centroids[-0.35] < centroids[0.0] - 12.0, centroids


def test_dragging_draw_crossfades_adjacent_frames(qt_app):
    imgs = {}
    for phase in (0.0, 0.5, 1.0):
        cat = proxy('dragging', style=style_for_key('miya'), drag_anchor_x=260.0,
                    drag_anchor_y=90.0, drag_phase=phase)
        imgs[phase] = render_drag(cat)
    # в середине перехода картинка смешана из двух соседних кадров и не совпадает ни с одним
    assert diff_pixels(imgs[0.0], imgs[0.5]) > 1000
    assert diff_pixels(imgs[0.5], imgs[1.0]) > 1000
    # плавность: соседние фазы внутри одного перехода отличаются сильнее, чем скачок через кадр
    near = {}
    for phase in (0.2, 0.8):
        near[phase] = render_drag(proxy('dragging', style=style_for_key('miya'),
                                        drag_anchor_x=260.0, drag_anchor_y=90.0, drag_phase=phase))
    assert diff_amount(near[0.2], near[0.8]) < diff_amount(imgs[0.0], imgs[1.0])


def test_dragging_draw_skips_floor_shadow_and_ignores_floor_position(qt_app):
    a = render_drag(proxy('dragging', style=style_for_key('miya'), x=60.0, y=60.0,
                           drag_anchor_x=260.0, drag_anchor_y=90.0, drag_phase=0.0))
    b = render_drag(proxy('dragging', style=style_for_key('miya'), x=420.0, y=380.0,
                           drag_anchor_x=260.0, drag_anchor_y=90.0, drag_phase=0.0))
    # спрайт и тень не рисуются в старой «напольной» точке cat.x/cat.y
    assert diff_pixels(a, b) == 0
    for (x, y) in ((60, 60), (60, 63), (30, 64), (90, 58), (420, 383)):
        assert alpha_at(a, x, y) == 0, (x, y)
    # всё нарисованное — вокруг якоря, а не вокруг старой позиции
    xs, ys = [], []
    for y in range(a.height()):
        for x in range(a.width()):
            if alpha_at(a, x, y):
                xs.append(x); ys.append(y)
    assert min(xs) >= 260 - DRAG_W and max(xs) <= 260 + DRAG_W
    assert min(ys) >= 90 - DRAG_H and max(ys) <= 90 + DRAG_H
    assert min(ys) <= 90 - 8, 'голова/уши выше якоря'
    # DRAG_FEET_DY — максимум по всем окрасам/кадрам, у конкретного кадра допустимо отклонение
    assert max(ys) >= 90 + DRAG_FEET_DY - 4, (max(ys), 90 + DRAG_FEET_DY)
    assert max(ys) <= 90 + DRAG_FEET_DY, (max(ys), 90 + DRAG_FEET_DY)


# ----------------------------------------------------------------- сверка с исходниками
def row_bands(alpha, cut=32):
    w, h = alpha.size
    data = alpha.point(lambda a: 255 if a >= cut else 0).tobytes()
    on = [any(data[y * w:(y + 1) * w]) for y in range(h)]
    bands, start = [], None
    for y, flag in enumerate(on + [False]):
        if flag and start is None:
            start = y
        elif not flag and start is not None:
            bands.append((start, y)); start = None
    return bands


def col_bands(alpha, cut=32):
    return row_bands(alpha.transpose(Image.Transpose.TRANSPOSE), cut)


def tight(im):
    bb = im.getchannel('A').point(lambda a: 255 if a >= 32 else 0).getbbox()
    assert bb is not None
    return im.crop(bb)


def cut_white_background(cell):
    """Тестовый аналог генератора для RGB-листа: белое от края клетки
    (у walk_busya.png нет альфа-канала) становится прозрачным."""
    rgb = cell.convert('RGB')
    r, g, b = rgb.split()
    near = ImageChops.darker(ImageChops.darker(r, g), b).point(
        lambda v: 255 if v >= 245 else 0).copy()
    for xy in ((0, 0), (near.width - 1, 0), (0, near.height - 1), (near.width - 1, near.height - 1)):
        if near.getpixel(xy) == 255:
            ImageDraw.floodfill(near, xy, 128)
    out = rgb.convert('RGBA')
    out.putalpha(near.point(lambda v: 0 if v == 128 else 255))
    return out


def ink_map(im, size=(64, 64)):
    gray = im.convert('L')
    mask = im.getchannel('A').point(lambda a: 255 if a >= 32 else 0)
    canvas = Image.new('L', im.size, 255); canvas.paste(gray, (0, 0), mask)
    return canvas.resize(size, Image.Resampling.LANCZOS)


def corr(a, b):
    da = a.tobytes(); db = b.tobytes(); n = len(da)
    ma = sum(da) / n; mb = sum(db) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(da, db))
    den = (sum((x - ma) ** 2 for x in da) * sum((y - mb) ** 2 for y in db)) ** 0.5
    return num / (den or 1.0)


def test_walk_side_frames_are_mirrored_right_facing_copies_of_sources():
    for style in STYLES:
        raw = Image.open(SRC / f'walk_{SOURCE_SHEETS[style.key]}.png')
        needs_cut = raw.mode != 'RGBA'
        src = raw.convert('RGBA')
        cw = src.width / 4.0
        bands = row_bands(src.getchannel('A'))
        if len(bands) != 4:
            # У листа Буси ряды без прозрачных разрывов — режем по сетке 4×4, как генератор.
            bands = [(round(k * src.height / 4.0), round((k + 1) * src.height / 4.0)) for k in range(4)]
        assert len(bands) == 4, (style.key, bands)
        y0, y1 = bands[2]  # третий ряд исходника — боковой вид, котик смотрит влево
        for c in range(4):
            cell = src.crop((round(c * cw), y0, round((c + 1) * cw), y1))
            if needs_cut:
                cell = cut_white_background(cell)
            source = tight(cell)
            atlas = tight(load(style.key, f'walk_side_{c + 1}'))
            mirrored = ink_map(source.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
            plain = ink_map(source)
            got = ink_map(atlas)
            # в атласе кадр — зеркальная копия исходного рисунка (вправо), а не перерисовка.
            # У срезанного с белого фона Буси кромка дополнительно очищена от белой каймы.
            limit = 0.93 if needs_cut else 0.95
            assert corr(got, mirrored) > limit, (style.key, c + 1)
            assert corr(got, mirrored) > corr(got, plain) + 0.5, (style.key, c + 1)


def test_tv_scenes_keep_whole_source_scene_and_icon_is_size_matched():
    sheet = Image.open(SRC / 'tv_bed.png').convert('RGBA')
    bands = row_bands(sheet.getchannel('A'))
    assert len(bands) == 4, bands
    for row, style_key in enumerate(TV_ROWS):
        y0, y1 = bands[row]
        cols = col_bands(sheet.getchannel('A').crop((0, y0, sheet.width, y1)))
        assert len(cols) == 6, (row, cols)
        for c, (x0, x1) in enumerate(cols):
            source = tight(sheet.crop((x0, y0, x1, y1)))
            atlas_im = load(style_key, f'tv_{c + 1}')
            atlas = tight(atlas_im)
            # сценка целиком: котик, кровать, телевизор и звёздочки — как в исходнике
            assert corr(ink_map(atlas), ink_map(source)) > 0.95, (style_key, c + 1)
            # кровать и ТВ не отрезаны: сценка почти квадратная по ширине (а не только котик)
            assert atlas.width >= int(tv_art.TV_W * 0.9), (style_key, c + 1, atlas.size)
    icon_full = Image.open(asset_path('tv_bed_icon.png')).convert('RGBA')
    icon = tight(icon_full)
    assert abs(icon.width - 160) <= 1 and abs(icon.height - 140) <= 2, icon.size
    # низ значка и всех сценок лежит на одной линии якоря, ширина почти совпадает
    assert icon_full.getchannel('A').getbbox()[3] == tv_art.TV_ANCHOR_Y
    for style in STYLES:
        for name in NEW_TV:
            im = load(style.key, name); bb = im.getchannel('A').getbbox()
            assert bb[3] == tv_art.TV_ANCHOR_Y, (style.key, name)
            assert abs((bb[2] - bb[0]) - icon.width) <= 2, (style.key, name)
            assert abs((bb[3] - bb[1]) - icon.height) <= 12, (style.key, name)


def test_busya_tv_scenes_are_built_from_her_own_top_row():
    sheet = Image.open(SRC / 'busya_tv_bed.png').convert('RGBA')
    bands = row_bands(sheet.getchannel('A'))
    assert len(bands) == 4, bands
    y0, y1 = bands[0]  # верхняя строка листа Буси
    cols = col_bands(sheet.getchannel('A').crop((0, y0, sheet.width, y1)))
    assert len(cols) == 6, cols
    for c, (x0, x1) in enumerate(cols):
        source = tight(sheet.crop((x0, y0, x1, y1)))
        atlas = tight(load('busya', f'tv_{c + 1}'))
        assert corr(ink_map(atlas), ink_map(source)) > 0.95, c + 1


# ----------------------------------------------------------------- модуль tv_art
def render_tv(tv, watcher, t, w=400, h=300):
    from PySide6.QtGui import QImage, QPainter
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    tv_art.paint_tv_bed(p, tv, watcher, t)
    p.end()
    return img


def opaque_count(img):
    return sum(1 for y in range(img.height()) for x in range(img.width()) if alpha_at(img, x, y) > 128)


def drawn_bbox(img):
    xs, ys = [], []
    for y in range(img.height()):
        for x in range(img.width()):
            if alpha_at(img, x, y):
                xs.append(x); ys.append(y)
    assert xs, 'на холсте ничего не нарисовано'
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def test_tv_art_draws_cached_icon_without_watcher_and_cached_scene_with_watcher(qt_app):
    assert 'paint_tv_bed' in tv_art.__all__
    tv = SimpleNamespace(x=200.0, y=220.0, id=3)
    tv_art.clear_cache()
    empty = render_tv(tv, None, 0.0)
    icon_bb = Image.open(asset_path('tv_bed_icon_remaster.png')).convert('RGBA').getchannel('A').getbbox()
    origin_x = 200 - tv_art.TV_ANCHOR_X; origin_y = 220 - tv_art.TV_ANCHOR_Y
    assert drawn_bbox(empty) == (origin_x + icon_bb[0], origin_y + icon_bb[1],
                                origin_x + icon_bb[2], origin_y + icon_bb[3])
    assert tv_art.cache_keys() == [('', 'tv_bed_icon')]
    icon_opaque = opaque_count(empty)
    icon_w = icon_bb[2] - icon_bb[0]; icon_h = icon_bb[3] - icon_bb[1]
    # со зрителем рисуется сценка его окраса; QPixmap кэшируется и не читается с диска повторно
    watch = proxy('sleep', style=style_for_key('persik'), seed=1.37)
    expected_frame = tv_art.tv_frame_name(watch, tv, 0.0)
    first = render_tv(tv, watch, 0.0)
    keys = tv_art.cache_keys()
    assert ('persik', expected_frame) in keys, keys
    second = render_tv(tv, watch, 0.0)
    assert tv_art.cache_keys() == keys
    assert diff_pixels(first, second) == 0
    # сценка и пустой значок сопоставимы по размеру и оба стоят на tv.x/tv.y
    bb = drawn_bbox(first)
    # Нижняя лапка сценки может на пиксель заходить за опорную линию — это не сдвигает якорь.
    assert 220 <= bb[3] <= 222
    assert abs((bb[2] - bb[0]) - icon_w) <= 2, (bb, icon_w)
    assert abs((bb[3] - bb[1]) - icon_h) <= 12, (bb, icon_h)
    scene_opaque = opaque_count(first)
    assert 0.75 <= scene_opaque / icon_opaque <= 1.35, (icon_opaque, scene_opaque)
    # сценка со зрителем не равна пустому значку
    assert diff_pixels(empty, first) > 2000


def test_tv_art_uses_each_style_and_handles_missing_or_unknown_style(qt_app):
    tv = SimpleNamespace(x=200.0, y=220.0, id=1)
    tv_art.clear_cache()
    watch = proxy('sleep', style=style_for_key('tofu'), seed=3.0)
    frame = tv_art.tv_frame_name(watch, tv, 0.0)
    img = render_tv(tv, watch, 0.0)
    assert ('tofu', frame) in tv_art.cache_keys()
    tofu_im = load('tofu', frame)
    # нарисован именно tv-кадр этого окраса, а не другой стиль
    assert opaque_count(img) == sum(1 for v in tofu_im.getchannel('A').tobytes() if v > 128)
    # неизвестный ключ окраса падает в первого котика (Бусю), отсутствие style — тоже
    fallback = STYLES[0].key
    unknown = SimpleNamespace(style=SimpleNamespace(key='nope'), seed=3.0)
    assert tv_art.tv_frame_name(unknown, tv, 0.0) == frame
    from PySide6.QtGui import QImage, QPainter
    canvas = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied); canvas.fill(0)
    p = QPainter(canvas); tv_art.paint_tv_bed(p, tv, unknown, 0.0); tv_art.paint_tv_bed(p, tv, SimpleNamespace(seed=3.0), 0.0); p.end()
    assert (fallback, frame) in tv_art.cache_keys()


def test_tv_loop_is_slow_non_jarring_and_shifts_with_t_seed_and_tv_id(qt_app):
    assert tv_art.TV_FRAME_SECONDS >= 0.6
    assert len(tv_art.TV_LOOP_FRAMES) == 6 and len(set(tv_art.TV_LOOP_FRAMES)) >= 3
    # спокойные кадры: без резких «искр» (4) и «?» (5), соседние кадры отличаются не более чем на шаг
    assert 4 not in tv_art.TV_LOOP_FRAMES and 5 not in tv_art.TV_LOOP_FRAMES
    # плавный «маятник»: большинство соседних кадров отличаются на один шаг (1-2-3-2-1),
    # а переход 1 <-> 6 связывает два спокойных кадра с открытыми глазами
    steps = [abs(a - b) for a, b in zip(tv_art.TV_LOOP_FRAMES, tv_art.TV_LOOP_FRAMES[1:])]
    assert steps.count(1) >= 4, steps
    assert tv_art.TV_LOOP_FRAMES[0] == 1 and tv_art.TV_LOOP_FRAMES[-1] == 6
    tv = SimpleNamespace(x=0.0, y=0.0, id=1)
    cat = proxy('sleep', style=style_for_key('miya'), seed=1.37)
    total = len(tv_art.TV_LOOP_FRAMES) * tv_art.TV_FRAME_SECONDS
    seq = [tv_art.tv_frame_name(cat, tv, i * 0.05) for i in range(int(round(total / 0.05)) + 1)]
    # за полный цикл кадр меняется редко (медленный цикл), все выбранные кадры существуют
    changes = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
    assert 4 <= changes <= 8, changes
    assert set(seq) <= {f'tv_{n}' for n in range(1, 7)}
    # сдвиг фазы от seed и от id телевизора: у разных котиков/ТВ циклы не синхронны
    other_seed = proxy('sleep', style=style_for_key('miya'), seed=1.37 + total / 2)
    assert tv_art.tv_frame_name(other_seed, tv, 0.0) != tv_art.tv_frame_name(cat, tv, 0.0)
    other_tv = SimpleNamespace(x=0.0, y=0.0, id=1 + int((total / 2) / 0.37) + 1)
    assert tv_art.tv_frame_name(cat, other_tv, 0.0) != tv_art.tv_frame_name(cat, tv, 0.0)
    # t управляет фазой: через половину цикла кадр другой
    assert tv_art.tv_frame_name(cat, tv, total / 2) != tv_art.tv_frame_name(cat, tv, 0.0)
