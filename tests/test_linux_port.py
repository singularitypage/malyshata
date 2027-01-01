from __future__ import annotations

import sys

import pytest

from malyshata import config

pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='Проверки Linux-порта')


def test_linux_data_dir_uses_xdg_config_home(tmp_path, monkeypatch):
    monkeypatch.delenv('MALYSHATA_DATA_DIR', raising=False)
    monkeypatch.delenv('ZAYKOTIKI_DATA_DIR', raising=False)
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    path = config.data_dir()
    assert path == tmp_path / 'config' / 'Malyshata'
    assert path.is_dir()


def test_linux_autostart_desktop_file(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    assert config.is_autostart_enabled() is False
    config.set_autostart(True)
    desktop = tmp_path / 'config' / 'autostart' / 'malyshata.desktop'
    assert desktop.is_file()
    text = desktop.read_text(encoding='utf-8')
    assert '[Desktop Entry]' in text
    assert 'Type=Application' in text
    assert 'Name=Малышата' in text
    assert 'Exec=' in text and 'main.py' in text
    assert 'X-GNOME-Autostart-enabled=true' in text
    assert config.is_autostart_enabled() is True
    config.set_autostart(False)
    assert not desktop.exists()
    assert config.is_autostart_enabled() is False


def test_linux_icon_bridge_has_no_simulated_desktop_icons():
    from malyshata.icon_bridge import DesktopIconBridge
    bridge = DesktopIconBridge(1200, 800, 0, 0, 1.0)
    assert bridge.anchors == []
    assert bridge.names == []
    assert bridge.infos == []


def test_settings_hide_desktop_icons_on_linux():
    from malyshata.settings_dialog import SettingsDialog
    dlg = SettingsDialog({'cat_count': 3, 'autostart': False, 'icon_stealing': True},
                         ['Буся'], icons_supported=False)
    assert dlg.icons_card.isHidden() is True
    dlg.chk_steal.setChecked(True)
    assert dlg.result_values()['icon_stealing'] is False


def test_linux_music_reports_missing_file(tmp_path):
    from malyshata.music import MusicPlayer
    player = MusicPlayer(tmp_path / 'missing.mp3')
    assert player.play() is False
    assert player.last_error


def test_linux_fonts_are_bundled():
    for name in ('Nunito[wght].ttf', 'Caveat[wght].ttf', 'OFL-Nunito.txt', 'OFL-Caveat.txt'):
        assert config.asset_path(f'fonts/{name}').is_file()


def test_linux_shortcut_uses_venv_python(monkeypatch):
    # В исходниках команда автозапуска должна сохранять путь к venv-python, а не
    # подменять его системным интерпретатором.
    args = config._launch_args()
    assert args[-1].endswith('main.py')
    assert '-m' not in args


def test_linux_input_rects_include_a_cat_and_follow_it():
    from PySide6.QtCore import QPoint, QSize
    from PySide6.QtWidgets import QApplication
    from malyshata.overlay import Overlay
    from malyshata.world import World, cat_hit_shape
    app = QApplication.instance() or QApplication([])
    w = World(width=1000, height=800, icon_anchors=(), cat_count=1, rng_seed=3,
              cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
              icon_stealing=False, hour_provider=lambda: 12)
    cat = w.cats[0]
    cat.mode = 'sit'
    cat.x, cat.y = 500.0, 600.0
    cat.next_think = 999.0
    overlay = Overlay(w, None, QPoint(0, 0), QSize(1000, 800))
    overlay.resize(1000, 800)

    def covers(rects, point):
        return any(x <= point[0] <= x + rw and y <= point[1] <= y + rh for x, y, rw, rh in rects)

    first = overlay._linux_input_rects()
    cx, cy, _rx, _ry = cat_hit_shape(cat, w.tv_beds)
    assert covers(first, (cx, cy))
    cat.x, cat.y = 200.0, 300.0
    second = overlay._linux_input_rects()
    cx2, cy2, _rx2, _ry2 = cat_hit_shape(cat, w.tv_beds)
    assert covers(second, (cx2, cy2))
    assert (cx, cy) != (cx2, cy2)
    overlay.close()


def test_linux_input_region_is_not_gated_by_hover():
    from PySide6.QtCore import QPoint, QSize
    from PySide6.QtWidgets import QApplication
    from malyshata.overlay import Overlay
    from malyshata.world import World
    app = QApplication.instance() or QApplication([])
    w = World(width=1000, height=800, icon_anchors=(), cat_count=1, rng_seed=3,
              cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
              icon_stealing=False, hour_provider=lambda: 12)
    cat = w.cats[0]
    cat.mode = 'sit'
    cat.x, cat.y = 500.0, 600.0
    overlay = Overlay(w, None, QPoint(0, 0), QSize(1000, 800))
    overlay.resize(1000, 800)
    calls = []

    class FakeX11:
        def set_input(self, full, rects=()):
            calls.append((full, tuple(rects)))

    overlay._x11 = FakeX11()
    overlay._hwnd = 1
    overlay._click_through = None
    overlay._set_click_through(True)
    assert calls and calls[-1][0] is False and calls[-1][1], 'котик должен ловить клик без наведения'
    overlay.placement = 'food'
    overlay._set_click_through(True)
    assert calls[-1][0] is True, 'в режиме установки предмета нужен весь экран'
    overlay.placement = None
    overlay._x11 = None
    overlay.close()


def test_linux_fishing_takes_full_input_only_on_xwayland():
    from PySide6.QtCore import QPoint, QSize
    from PySide6.QtWidgets import QApplication
    from malyshata.overlay import Overlay
    from malyshata.world import World

    app = QApplication.instance() or QApplication([])
    w = World(width=1000, height=800, icon_anchors=(), cat_count=1, rng_seed=3,
              cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
              icon_stealing=False, hour_provider=lambda: 12)
    # Для проверки областей ввода котик должен быть уже на экране.
    w.cats[0].x, w.cats[0].y = 500.0, 400.0
    w.cats[0].mode = 'sit'
    w.cats[0].entering = False
    overlay = Overlay(w, None, QPoint(0, 0), QSize(1000, 800))
    overlay.resize(1000, 800)
    calls = []

    class FakeX11:
        def __init__(self, xwayland):
            self.is_xwayland = xwayland

        def set_input(self, full, rects=()):
            calls.append((full, tuple(rects)))

    w.set_fishing(True)
    overlay._x11 = FakeX11(True)
    overlay._hwnd = 1
    overlay._click_through = None
    overlay._set_click_through(True)
    assert calls[-1][0] is True, 'на XWayland удочке нужен весь экран для слежения за курсором'

    overlay._x11 = FakeX11(False)
    overlay._click_through = None
    overlay._set_click_through(True)
    assert calls[-1][0] is False and calls[-1][1], (
        'на обычном X11 клики по пустым местам должны проходить сквозь окно')

    overlay._x11 = None
    overlay.close()
