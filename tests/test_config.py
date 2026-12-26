from __future__ import annotations

from pathlib import Path

from PIL import Image

from zaykotiki import config


def test_settings_roundtrip_and_validation(tmp_path, monkeypatch):
    monkeypatch.setenv('ZAYKOTIKI_DATA_DIR', str(tmp_path / 'data'))
    s = config.load_settings()
    assert s['cat_count'] == 3 and s['cursor_chase'] is True and s['auto_cards'] is True
    s['cat_count'] = 99
    config.save_settings(s)
    s2 = config.load_settings()
    assert s2['cat_count'] == 6
    assert s2['first_run'] is True


def test_user_photo_copy_and_reset(tmp_path, monkeypatch):
    monkeypatch.setenv('ZAYKOTIKI_DATA_DIR', str(tmp_path / 'data'))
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


def test_resources_are_found():
    assert config.asset_path('app_icon.ico').is_file()
    assert config.default_photo_path().is_file()
    assert config.autostart_command()
