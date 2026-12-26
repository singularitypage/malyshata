from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

APP_NAME = 'Malyshata'
APP_TITLE = 'Малышата'
LEGACY_APP_NAME = 'Zaykotiki'
APP_VERSION = '1.2.0'

DEFAULTS: dict = {
    'cursor_chase': True,
    'auto_cards': True,
    'cat_count': 3,
    'disabled': False,
    'dock_pos': None,
    'photo': '',
    'first_run': True,
}


def resource_root() -> Path:
    """Папка ресурсов: работает и из исходников, и из PyInstaller (--onedir/--onefile)."""
    if getattr(sys, 'frozen', False):
        return Path(getattr(sys, '_MEIPASS', Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def asset_path(name: str) -> Path:
    return resource_root() / 'malyshata' / 'assets' / name


def data_dir() -> Path:
    override = os.environ.get('MALYSHATA_DATA_DIR') or os.environ.get('ZAYKOTIKI_DATA_DIR')
    if override:
        path = Path(override)
    else:
        base = (Path(os.environ.get('APPDATA', str(Path.home()))) if os.name == 'nt'
                else Path.home() / '.config')
        path = base / APP_NAME
        legacy = base / LEGACY_APP_NAME
        # Один раз переносим настройки и фото из папки старого имени «Zaykotiki».
        if not path.exists() and legacy.is_dir():
            try:
                shutil.copytree(legacy, path, ignore=shutil.ignore_patterns('instance.lock', 'error.log'))
            except OSError:
                pass
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return data_dir() / 'settings.json'


def load_settings() -> dict:
    settings = dict(DEFAULTS)
    try:
        raw = json.loads(config_path().read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            for key in DEFAULTS:
                if key in raw:
                    settings[key] = raw[key]
    except (OSError, ValueError):
        pass
    # валидация
    try:
        settings['cat_count'] = max(1, min(6, int(settings.get('cat_count', 3))))
    except (TypeError, ValueError):
        settings['cat_count'] = 3
    settings['cursor_chase'] = bool(settings.get('cursor_chase', True))
    settings['auto_cards'] = bool(settings.get('auto_cards', True))
    settings['disabled'] = bool(settings.get('disabled', False))
    settings['first_run'] = bool(settings.get('first_run', True))
    if not isinstance(settings.get('photo'), str):
        settings['photo'] = ''
    pos = settings.get('dock_pos')
    if not (isinstance(pos, (list, tuple)) and len(pos) == 2 and all(isinstance(v, (int, float)) for v in pos)):
        settings['dock_pos'] = None
    return settings


def save_settings(settings: dict) -> None:
    try:
        config_path().write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError:
        pass


def default_photo_path() -> Path:
    # Первая фотография встроенной галереи (старый рисунок остаётся запасным).
    return asset_path('moments/moment_01.jpg')


def photo_path_for(settings: dict) -> str:
    """Путь к фото для открытки: пользовательское, если оно есть, иначе встроенный портрет."""
    custom = settings.get('photo') or ''
    if custom:
        p = Path(custom)
        if not p.is_absolute():
            p = data_dir() / p
        if p.is_file():
            return str(p)
    return str(default_photo_path())


def copy_user_photo(src: str) -> str:
    """Копирует выбранное фото в профиль приложения и возвращает путь для settings['photo']."""
    source = Path(src)
    if not source.is_file():
        raise FileNotFoundError(src)
    suffix = source.suffix.lower()
    if suffix not in ('.png', '.jpg', '.jpeg', '.webp', '.bmp', '.gif', '.tif', '.tiff'):
        suffix = '.png'
    target_name = f'photo{suffix}'
    target = data_dir() / target_name
    # Удаляем предыдущие пользовательские фото с другими расширениями.
    for old in data_dir().glob('photo.*'):
        try:
            if old.resolve() != target.resolve():
                old.unlink()
        except OSError:
            pass
    shutil.copyfile(source, target)
    return target_name


def reset_user_photo(settings: dict) -> None:
    settings['photo'] = ''
    for old in data_dir().glob('photo.*'):
        try:
            old.unlink()
        except OSError:
            pass


def autostart_command() -> str:
    if getattr(sys, 'frozen', False):
        return f'"{Path(sys.executable).resolve()}"'
    exe = Path(sys.executable).resolve()
    pyw = exe.with_name('pythonw.exe')
    launcher = pyw if pyw.exists() else exe
    entry = resource_root() / 'main.py'
    return f'"{launcher}" "{entry}"'


def is_autostart_enabled() -> bool:
    if os.name != 'nt':
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Run', 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return bool(value)
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    if os.name != 'nt':
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r'Software\Microsoft\Windows\CurrentVersion\Run', 0,
                        winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
            try:
                winreg.DeleteValue(key, LEGACY_APP_NAME)
            except FileNotFoundError:
                pass
        else:
            for value_name in (APP_NAME, LEGACY_APP_NAME):
                try:
                    winreg.DeleteValue(key, value_name)
                except FileNotFoundError:
                    pass
