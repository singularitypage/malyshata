from __future__ import annotations

import json
import os
from pathlib import Path

from malyshata import config, __version__


def test_settings_roundtrip_and_validation(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert s['cat_count'] == 3 and s['cursor_chase'] is True and s['auto_cards'] is True
    assert s['icon_curiosity'] == 55 and s['icon_mischief'] == 4
    assert s['sounds_on'] is True and s['icon_stealing'] is True
    assert s['meow_volume'] == s['purr_volume'] == s['step_volume'] == s['music_volume'] == 100
    assert s['pixel_filter'] is False and s['power_saving'] is False
    assert s['ui_theme'] == 'classic'
    assert s['night_schedule'] is True
    assert s['fishing_spares_sleeping'] is True
    assert 'photo' not in s
    s['cat_count'] = 99
    s['icon_curiosity'] = -10
    s['icon_mischief'] = 500
    s['fishing_spares_sleeping'] = False
    s['meow_volume'] = 250
    s['purr_volume'] = 'мур-мур'
    s['step_volume'] = -10
    s['music_volume'] = 'громко'
    config.save_settings(s)
    s2 = config.load_settings()
    assert s2['cat_count'] == 10
    assert s2['icon_curiosity'] == 0 and s2['icon_mischief'] == 100
    assert s2['fishing_spares_sleeping'] is False
    assert (s2['meow_volume'] == 200 and s2['purr_volume'] == 100
            and s2['step_volume'] == 0 and s2['music_volume'] == 100)
    assert s2['first_run'] is True


def test_legacy_experimental_setting_is_ignored(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'settings.json').write_text(
        json.dumps({'experimental_models': False, 'cat_count': 2}), encoding='utf-8')
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(data))
    s = config.load_settings()
    assert 'experimental_models' not in s
    assert s['cat_count'] == 2


def test_upgrade_from_full_company_adds_busya_without_dropping_anyone(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'settings.json').write_text(json.dumps({'cat_count': 6, 'wallet': 123}), encoding='utf-8')
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(data))
    s = config.load_settings()
    assert s['cat_count'] == 7, 'прежний максимум 6 расширяется до 7, чтобы Черныш не пропал'
    saved = json.loads((data / 'settings.json').read_text(encoding='utf-8'))
    assert saved['cat_count'] == 7 and saved['cats_limit_7'] is True
    # если пользователь сам вернёт шестёрку, миграция больше не сработает
    s['cat_count'] = 6
    config.save_settings(s)
    assert config.load_settings()['cat_count'] == 6
    # те, у кого было меньше котиков, сохраняют свой выбор
    other = tmp_path / 'other'
    other.mkdir()
    (other / 'settings.json').write_text(json.dumps({'cat_count': 3}), encoding='utf-8')
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(other))
    assert config.load_settings()['cat_count'] == 3


def test_ui_theme_setting_accepts_classic_and_falls_back(tmp_path, monkeypatch):
    data = tmp_path / 'data'
    data.mkdir()
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(data))
    (data / 'settings.json').write_text(json.dumps({'ui_theme': 'classic'}), encoding='utf-8')
    assert config.load_settings()['ui_theme'] == 'classic'
    (data / 'settings.json').write_text(json.dumps({'ui_theme': 'чего-то неизвестное'}), encoding='utf-8')
    assert config.load_settings()['ui_theme'] == 'classic'
    # Выбор темы отключён: даже старая экспериментальная настройка становится классикой.
    (data / 'settings.json').write_text(json.dumps({'ui_theme': 'experimental'}), encoding='utf-8')
    assert config.load_settings()['ui_theme'] == 'classic'


def test_old_zaykotiki_settings_migrate_to_new_folder(tmp_path, monkeypatch):
    monkeypatch.delenv('MALYSHATA_DATA_DIR', raising=False)
    monkeypatch.delenv('ZAYKOTIKI_DATA_DIR', raising=False)
    if os.name == 'nt':
        monkeypatch.setenv('APPDATA', str(tmp_path / 'appdata'))
    else:
        monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'appdata'))
    old = tmp_path / 'appdata' / 'Zaykotiki'
    old.mkdir(parents=True)
    (old / 'settings.json').write_text(json.dumps({'cat_count': 5, 'first_run': False, 'photo': 'photo.png'}), encoding='utf-8')
    (old / 'instance.lock').write_text('old lock', encoding='utf-8')
    new = config.data_dir()
    assert new.name == 'Malyshata'
    assert (new / 'settings.json').is_file()
    assert not (new / 'instance.lock').exists()
    s = config.load_settings()
    assert s['cat_count'] == 5 and s['first_run'] is False
    # Старое поле photo больше не поддерживается: галерея только встроенная.
    assert 'photo' not in s
    assert not hasattr(config, 'copy_user_photo') and not hasattr(config, 'photo_path_for')


def test_version_is_1_28_0_everywhere():
    assert __version__ == config.APP_VERSION == '1.28.0'


def test_resources_are_found():
    assert config.asset_path('app_icon.ico').is_file()
    assert config.default_photo_path().is_file()
    assert config.autostart_command()
