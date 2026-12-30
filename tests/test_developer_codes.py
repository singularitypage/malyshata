from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from malyshata import config
from malyshata.cat_style import STYLES
from malyshata.developer import (DEV_CATS_CODE, DEV_CATS_HARD_LIMIT, DEV_CATS_PER_PRESS,
                                 DEV_COIN_AMOUNT, DEV_COIN_CODE, DEV_TRACK_CODE)
from malyshata.music import OneShotMusicPlayer
from malyshata.settings_dialog import SettingsDialog
from malyshata.world import World


def make_world(**kw) -> World:
    data = dict(width=1200, height=800, icon_anchors=(), cat_count=2, rng_seed=3,
                cursor_chase=False, auto_cards=False, icon_curiosity=0, icon_mischief=0,
                icon_stealing=False)
    data.update(kw)
    return World(**data)


def test_developer_unlock_persists_cat_count_above_normal_limit(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert s['dev_unlimited_cats'] is False
    s['cat_count'] = 99
    config.save_settings(s)
    assert config.load_settings()['cat_count'] == 10, 'без кода разработчика действует обычный лимит'
    s = config.load_settings()
    s['dev_unlimited_cats'] = True
    s['cat_count'] = 16
    config.save_settings(s)
    loaded = config.load_settings()
    assert loaded['dev_unlimited_cats'] is True and loaded['cat_count'] == 16
    s = dict(loaded)
    s['cat_count'] = 10 ** 9
    config.save_settings(s)
    assert config.load_settings()['cat_count'] == DEV_CATS_HARD_LIMIT


def test_world_allows_more_than_normal_cats_only_in_developer_mode():
    w = make_world(cat_count=2)
    w.set_cat_count(16, allow_more=True)
    assert w.total_cat_count() == 16
    assert len({c.id for c in w.cats}) == 16
    assert {c.style.key for c in w.cats} == {s.key for s in STYLES}, 'семь окрасов повторяются по кругу'
    w.set_cat_count(8)  # обычный вызов ограничен десятком котиков
    assert w.total_cat_count() == 8
    assert len(make_world(cat_count=9, unlimited_cats=True).cats) == 9
    assert len(make_world(cat_count=9).cats) == 9
    assert len(make_world(cat_count=10).cats) == 10
    assert len(make_world(cat_count=20).cats) == 10


def test_developer_track_asset_is_bundled():
    from malyshata.config import asset_path
    assert asset_path('music/developer_track.mp3').is_file()
    assert DEV_TRACK_CODE == '19072020'


@pytest.mark.skipif(sys.platform != 'win32', reason='MCI-плеер доступен только в Windows')
def test_oneshot_music_player_does_not_repeat_and_reports_finish(monkeypatch):
    player = OneShotMusicPlayer('track.mp3')
    assert player.VOLUME == 1000, 'секретный трек звучит на обычной громкости'
    commands = []
    mode = {'value': 'playing'}

    def fake_open():
        player._opened = True
        return True

    def fake_cmd(command):
        commands.append(command)
        return mode['value'] if command.startswith('status') else ''

    monkeypatch.setattr(player, '_open', fake_open)
    monkeypatch.setattr(player, '_safe', lambda command: None)
    monkeypatch.setattr(player, '_cmd', fake_cmd)
    assert player.play_once() is True
    assert commands == [f'play {player.alias}']
    assert player.is_playing() is True
    assert player.is_finished() is False, 'пока MCI сообщает playing, трек ещё звучит'
    mode['value'] = 'stopped'
    assert player.is_finished() is True
    assert player.is_playing() is False, 'после конца трек больше не активен'


def test_developer_settings_codes_reveal_button_and_update_count():
    calls = []
    spawned = []

    def developer(code):
        calls.append(code)
        if code == DEV_CATS_CODE:
            return {'ok': True, 'message': 'Кнопка открыта', 'unlock_cats': True}
        if code == DEV_COIN_CODE:
            return {'ok': True, 'message': 'Начислено 99 999 малышариков'}
        if code == DEV_TRACK_CODE:
            return {'ok': True, 'message': 'Трек включён'}
        return {'ok': False, 'message': 'Неизвестный код.'}

    def spawn():
        spawned.append(True)
        return 16

    settings = {'cat_count': 3, 'cursor_chase': True, 'auto_cards': True, 'autostart': False}
    dlg = SettingsDialog(settings, ['Муся'], developer_callback=developer, spawn_cats_callback=spawn)
    assert dlg.btn_dev_cats.isHidden(), 'кнопка подселения скрыта до кода 27032000'
    dlg.dev_code_edit.setText(DEV_CATS_CODE)
    dlg._apply_dev_code()
    assert calls[-1] == DEV_CATS_CODE
    assert dlg.dev_status.text() == 'Кнопка открыта'
    assert dlg.dev_code_edit.text() == ''
    assert dlg.btn_dev_cats.isHidden() is False
    assert dlg._settings['dev_unlimited_cats'] is True
    dlg.dev_code_edit.setText(DEV_COIN_CODE)
    dlg._apply_dev_code()
    assert dlg.dev_status.text() == 'Начислено 99 999 малышариков'
    dlg.dev_code_edit.setText('000')
    dlg._apply_dev_code()
    assert 'Неизвестный' in dlg.dev_status.text() and dlg.dev_code_edit.text() == '000'
    dlg.btn_dev_cats.click()
    assert spawned == [True]
    assert dlg.count_row.value() == 16
    assert dlg.count_row.slider.maximum() >= 16
    assert dlg.count_row.end_label.text() == '16'
    assert dlg.result_values()['cat_count'] == 16
    dlg.close()


def test_app_developer_callbacks_apply_coins_unlock_track_and_spawn(monkeypatch):
    import malyshata.app as app_module
    from malyshata.app import MalyshataApp

    monkeypatch.setattr(app_module, 'save_settings', lambda settings: None)

    class FakeWorld:
        def __init__(self):
            self.wallet = 0
            self.toasts = []

        def add_wallet(self, amount):
            self.wallet += int(amount)
            return amount

        def show_toast(self, *args, **kwargs):
            self.toasts.append(args[0] if args else '')

    fake = SimpleNamespace(world=FakeWorld(), settings={}, _play_secret_track=lambda: True)
    result = MalyshataApp._apply_developer_code(fake, DEV_COIN_CODE)
    assert result['ok'] is True
    assert fake.world.wallet == DEV_COIN_AMOUNT and fake.settings['wallet'] == DEV_COIN_AMOUNT
    result = MalyshataApp._apply_developer_code(fake, DEV_CATS_CODE)
    assert result['ok'] is True and result.get('unlock_cats') is True
    assert fake.settings['dev_unlimited_cats'] is True
    result = MalyshataApp._apply_developer_code(fake, DEV_TRACK_CODE)
    assert result['ok'] is True and 'один раз' in result['message']
    result = MalyshataApp._apply_developer_code(fake, '111')
    assert result['ok'] is False and 'Неизвестный' in result['message']

    world = make_world(cat_count=6)
    spawn_fake = SimpleNamespace(world=world, settings={})
    new_count = MalyshataApp._spawn_developer_cats(spawn_fake)
    assert new_count == 6 + DEV_CATS_PER_PRESS
    assert world.total_cat_count() == new_count
    assert spawn_fake.settings['cat_count'] == new_count
    assert spawn_fake.settings['dev_unlimited_cats'] is True
    assert str(new_count) in world.toast_text, 'тост сообщает новое число котиков'


def test_secret_track_plays_once_and_restores_background_music(monkeypatch):
    import malyshata.app as app_module
    from malyshata.app import MalyshataApp

    class FakeTimer:
        def __init__(self):
            self.active = False

        def start(self):
            self.active = True

        def stop(self):
            self.active = False

        def isActive(self):
            return self.active

    class FakeMusic:
        def __init__(self):
            self.playing = True
            self.starts = 0

        def is_playing(self):
            return self.playing

        def pause(self):
            self.playing = False

        def play(self):
            self.starts += 1
            self.playing = True
            return True

    class FakeSecret:
        def __init__(self):
            self.calls = 0
            self.closed = 0
            self.finished = False

        def play_once(self):
            self.calls += 1
            self.finished = False
            return True

        def is_finished(self):
            return self.finished

        def close(self):
            self.closed += 1

    class FakeDock:
        def __init__(self):
            self.states = []

        def set_music_active(self, value):
            self.states.append(bool(value))

    clock = [100.0]
    monkeypatch.setattr(app_module.time, 'monotonic', lambda: clock[0])
    fake = SimpleNamespace(
        _secret_active=False, _music_before_secret=False,
        music=FakeMusic(), secret_track=FakeSecret(), dock=FakeDock(),
        _secret_timer=FakeTimer(), _secret_started_at=0.0,
        world=SimpleNamespace(show_toast=lambda *args, **kwargs: None),
        act_music=SimpleNamespace(setChecked=lambda value: None),
        _sync_tray=lambda: None,
    )
    fake._restore_music_after_secret = lambda: MalyshataApp._restore_music_after_secret(fake)
    assert MalyshataApp._play_secret_track(fake) is True
    assert fake.secret_track.calls == 1
    assert fake._secret_active is True and fake._secret_timer.isActive() is True
    assert fake.music.is_playing() is False, 'фоновая музыка уступает секретному треку'
    fake.secret_track.finished = True
    clock[0] = 100.5
    MalyshataApp._poll_secret_track(fake)
    assert fake._secret_active is True, 'в первые 0.8 с окончание не засчитывается'
    clock[0] = 101.1
    MalyshataApp._poll_secret_track(fake)
    assert fake._secret_active is False
    assert fake._secret_timer.isActive() is False
    assert fake.secret_track.closed == 1
    assert fake.music.starts == 1 and fake.music.is_playing() is True
    assert fake.dock.states[-1] is True
    # Повторный ввод кода снова запускает трек, а не оставляет его выключенным.
    assert MalyshataApp._play_secret_track(fake) is True
    assert fake.secret_track.calls == 2

