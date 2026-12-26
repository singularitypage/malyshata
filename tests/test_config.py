from __future__ import annotations

import json
import os
from pathlib import Path

from PIL import Image

from malyshata import config, __version__


def test_settings_roundtrip_and_validation(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert s['cat_count'] == 3 and s['cursor_chase'] is True and s['auto_cards'] is True
    s['cat_count'] = 99
    config.save_settings(s)
    s2 = config.load_settings()
    assert s2['cat_count'] == 6
    assert s2['first_run'] is True


def test_user_photo_copy_and_reset(tmp_path, monkeypatch):
    monkeypatch.setenv('MALYSHATA_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert Path(config.photo_path_for(s)).name == 'moment_01.jpg'
    src = tmp_path / 'mine.png'
    Image.new('RGB', (120, 120), '#eccfd9').save(src)
    name = config.copy_user_photo(str(src))
    s['photo'] = name
    p = Path(config.photo_path_for(s))
    assert p.is_file() and p != config.default_photo_path()
    config.reset_user_photo(s)
    assert s['photo'] == ''
    assert Path(config.photo_path_for(s)) == config.default_photo_path()
    assert not p.exists()


def test_old_zaykotiki_settings_migrate_to_new_folder(tmp_path, monkeypatch):
    monkeypatch.delenv('MALYSHATA_DATA_DIR', raising=False)
    monkeypatch.delenv('ZAYKOTIKI_DATA_DIR', raising=False)
    monkeypatch.setenv('APPDATA', str(tmp_path / 'appdata'))
    old = tmp_path / 'appdata' / 'Zaykotiki'
    old.mkdir(parents=True)
    (old / 'settings.json').write_text(json.dumps({'cat_count': 5, 'first_run': False, 'photo': 'photo.png'}), encoding='utf-8')
    (old / 'photo.png').write_bytes(b'old photo')
    (old / 'instance.lock').write_text('old lock', encoding='utf-8')
    new = config.data_dir()
    assert new.name == 'Malyshata'
    assert (new / 'settings.json').is_file()
    assert (new / 'photo.png').read_bytes() == b'old photo'
    assert not (new / 'instance.lock').exists()
    s = config.load_settings()
    assert s['cat_count'] == 5 and s['first_run'] is False
    assert Path(config.photo_path_for(s)).is_file()


def test_version_is_1_2_0_everywhere():
    assert __version__ == config.APP_VERSION == '1.2.0'


def test_resources_are_found():
    assert config.asset_path('app_icon.ico').is_file()
    assert config.default_photo_path().is_file()
    assert config.autostart_command()
