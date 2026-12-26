from __future__ import annotations

import math
from types import SimpleNamespace

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from zaykotiki.cat_style import style_for_slot
from zaykotiki.config import asset_path, default_photo_path
from zaykotiki.pixel_art import (_PAL_BYTES, BLUSH, DEEP, INK, PINK, SHADE, SPRITE_H, SPRITE_W,
                                 WHITE, PixelCatArt)


def proxy(mode='sit', phase=0.0, **kw):
    data = dict(style=style_for_slot(0), seed=1.37, x=0.0, y=0.0, scale=1.0, facing=1,
                mode=mode, phase=phase, hop_offset=0.0, state_t=0.0,
                pet_until=-1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False)
    data.update(kw)
    return SimpleNamespace(**data)


def opaque_image(pm) -> QImage:
    return pm.toImage().convertToFormat(QImage.Format.Format_RGBA8888)


def test_all_cat_states_generate_clean_2x_pixel_sprites():
    bank = PixelCatArt()
    cases = [('sit', 0.25), ('sleep', 0.3), ('walk', 0.0), ('chase_cursor', 0.0),
             ('eat', 0.1), ('drink', 0.1), ('wake', 0.2), ('pull_card', 0.0)]
    allowed = set(_PAL_BYTES) | {(INK.red(), INK.green(), INK.blue())}
    for mode, tv in cases:
        c = proxy(mode, phase=1.2)
        pm = bank.sprite(c, tv)
        assert (pm.width(), pm.height()) == (SPRITE_W, SPRITE_H)
        im = opaque_image(pm)
        assert im.width() == 208 and im.height() == 208
        # каждый пиксель спрайта — ровный блок 2×2, без сглаживания
        for y in range(0, SPRITE_H, 2):
            for x in range(0, SPRITE_W, 2):
                c0 = im.pixel(x, y)
                assert im.pixel(x + 1, y) == c0
                assert im.pixel(x, y + 1) == c0
                assert im.pixel(x + 1, y + 1) == c0
        colors = set()
        for y in range(0, SPRITE_H, 2):
            for x in range(0, SPRITE_W, 2):
                col = im.pixelColor(x, y)
                if col.alpha() == 0:
                    continue
                assert col.alpha() == 255
                colors.add((col.red(), col.green(), col.blue()))
        assert colors <= allowed, f'{mode}: лишние цвета {colors - allowed}'
        assert (WHITE.red(), WHITE.green(), WHITE.blue()) in colors
        assert (INK.red(), INK.green(), INK.blue()) in colors
        assert len(colors) >= 4


def test_white_blush_pink_ears_are_present_in_sit_sprite():
    bank = PixelCatArt()
    im = opaque_image(bank.sprite(proxy('sit'), 0.4))
    colors = {(im.pixelColor(x, y).red(), im.pixelColor(x, y).green(), im.pixelColor(x, y).blue())
              for y in range(0, SPRITE_H, 2) for x in range(0, SPRITE_W, 2)
              if im.pixelColor(x, y).alpha() > 0}
    assert (PINK.red(), PINK.green(), PINK.blue()) in colors
    assert (BLUSH.red(), BLUSH.green(), BLUSH.blue()) in colors
    assert (SHADE.red(), SHADE.green(), SHADE.blue()) in colors


def test_idle_animation_changes_frames_and_reuses_cache():
    bank = PixelCatArt()
    c = proxy('sit')
    assert bank.sprite(c, 0.0) is bank.sprite(c, 0.0)  # кэш
    p0 = bank.sprite(c, 0.0)
    p1 = bank.sprite(c, 2.0)
    assert p0.cacheKey() != p1.cacheKey()
    # кадр моргания должен отличаться
    assert bank.sprite(c, 14 / 8.0 + 0.01).cacheKey() != p0.cacheKey()


def test_sleep_and_fast_cycles_have_multiple_distinct_frames():
    bank = PixelCatArt()
    sleep_keys = {bank.sprite(proxy('sleep'), i / 4.0 + 0.01).cacheKey() for i in range(12)}
    assert len(sleep_keys) >= 2
    fast = proxy('chase_cursor')
    fast_keys = set()
    for i in range(8):
        fast.phase = i * math.tau / 8
        fast_keys.add(bank.sprite(fast, 1.0).cacheKey())
    assert len(fast_keys) >= 4


def test_asset_files_are_present_and_icon_is_512():
    assert default_photo_path().is_file()
    ico = asset_path('app_icon.ico')
    assert ico.is_file() and ico.stat().st_size > 5000
    png = asset_path('app_icon.png')
    assert png.is_file()
    im = QImage(str(png))
    assert (im.width(), im.height()) == (512, 512)
