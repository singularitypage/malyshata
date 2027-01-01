from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

from .cat_style import MAX_CATS
from .developer import DEV_CATS_HARD_LIMIT
from .ui_theme import DEFAULT_UI_THEME, normalize_ui_theme

APP_NAME = 'Malyshata'
APP_TITLE = 'Малышата'
LEGACY_APP_NAME = 'Zaykotiki'
APP_VERSION = '1.30.0'
IS_WINDOWS = os.name == 'nt'
# В Linux нельзя надёжно двигать настоящие значки рабочего стола, поэтому
# «воровство» и разглядывание значков там отключаются.
DESKTOP_ICONS_SUPPORTED = IS_WINDOWS

DEFAULTS: dict = {
    'cursor_chase': True,
    'auto_cards': True,
    'fishing_spares_sleeping': True,
    'pixel_filter': False,
    'power_saving': False,
    'night_schedule': True,
    # Расписание сна: минуты от полуночи по Москве. 60 и 540 — это 01:00 и 09:00.
    'sleep_start': 60,
    'sleep_end': 540,
    'ui_theme': DEFAULT_UI_THEME,
    'cat_count': 3,
    'disabled': False,
    'dock_pos': None,
    'icon_curiosity': 55,
    'icon_mischief': 4,
    'icon_stealing': True,
    'music_on': False,
    'sounds_on': True,
    'meow_volume': 100,
    'purr_volume': 100,
    'step_volume': 100,
    'music_volume': 100,
    'first_run': True,
    'wallet': 0,
    'dev_unlimited_cats': False,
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
        if IS_WINDOWS:
            base = Path(os.environ.get('APPDATA', str(Path.home())))
        else:
            xdg = os.environ.get('XDG_CONFIG_HOME')
            base = Path(xdg) if xdg else Path.home() / '.config'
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
    raw = {}
    try:
        raw = json.loads(config_path().read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            for key in DEFAULTS:
                if key in raw:
                    settings[key] = raw[key]
    except (OSError, ValueError):
        pass
    # 1.17: Буся встал первым, а прежний максимум — 6 котиков. Если у пользователя компания
    # была заполнена до предела, один раз расширяем её до 7 — Буся добавляется, никто не пропадает.
    expanded_company = False
    if isinstance(raw, dict) and not raw.get('cats_limit_7', False):
        try:
            legacy_count = int(raw.get('cat_count', 3))
        except (TypeError, ValueError):
            legacy_count = 3
        if legacy_count == 6:
            settings['cat_count'] = 7
            expanded_company = True
    settings['cats_limit_7'] = True
    # валидация
    settings['dev_unlimited_cats'] = bool(settings.get('dev_unlimited_cats', False))
    try:
        raw_count = int(settings.get('cat_count', 3))
    except (TypeError, ValueError):
        raw_count = 3
    count_limit = DEV_CATS_HARD_LIMIT if settings['dev_unlimited_cats'] else MAX_CATS
    settings['cat_count'] = max(1, min(count_limit, raw_count))
    settings['cursor_chase'] = bool(settings.get('cursor_chase', True))
    settings['auto_cards'] = bool(settings.get('auto_cards', True))
    settings['pixel_filter'] = bool(settings.get('pixel_filter', False))
    settings['power_saving'] = bool(settings.get('power_saving', False))
    settings['night_schedule'] = bool(settings.get('night_schedule', True))
    for key, fallback in (('sleep_start', 60), ('sleep_end', 540)):
        try:
            settings[key] = int(settings.get(key, fallback)) % 1440
        except (TypeError, ValueError):
            settings[key] = fallback
    settings['fishing_spares_sleeping'] = bool(settings.get('fishing_spares_sleeping', True))
    settings['ui_theme'] = normalize_ui_theme(settings.get('ui_theme', DEFAULT_UI_THEME))
    settings['disabled'] = bool(settings.get('disabled', False))
    settings['first_run'] = bool(settings.get('first_run', True))
    settings['music_on'] = bool(settings.get('music_on', False))
    settings['sounds_on'] = bool(settings.get('sounds_on', True))
    for key in ('meow_volume', 'purr_volume', 'step_volume', 'music_volume'):
        try:
            settings[key] = max(0, min(200, int(settings.get(key, 100))))
        except (TypeError, ValueError):
            settings[key] = 100
    settings['icon_stealing'] = bool(settings.get('icon_stealing', True))
    try:
        settings['wallet'] = max(0, int(settings.get('wallet', 0)))
    except (TypeError, ValueError):
        settings['wallet'] = 0
    for key in ('icon_curiosity', 'icon_mischief'):
        try:
            settings[key] = max(0, min(100, int(settings.get(key, DEFAULTS[key]))))
        except (TypeError, ValueError):
            settings[key] = DEFAULTS[key]
    pos = settings.get('dock_pos')
    if not (isinstance(pos, (list, tuple)) and len(pos) == 2 and all(isinstance(v, (int, float)) for v in pos)):
        settings['dock_pos'] = None
    if expanded_company:
        save_settings(settings)
    return settings


def save_settings(settings: dict) -> None:
    try:
        config_path().write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
    except OSError:
        pass


def default_photo_path() -> Path:
    # Первая фотография встроенной галереи (старый рисунок остаётся запасным).
    return asset_path('moments/moment_01.jpg')


def _launch_args() -> list[str]:
    """Команда запуска игры без оболочки: exe (frozen) или python + main.py."""
    if getattr(sys, 'frozen', False):
        return [str(Path(sys.executable).resolve())]
    entry = str(resource_root() / 'main.py')
    if not IS_WINDOWS:
        # Не разворачиваем symlink venv: иначе автозапуск возьмёт системный Python.
        return [str(Path(sys.executable)), entry]
    exe = Path(sys.executable).resolve()
    pyw = exe.with_name('pythonw.exe')
    exe = pyw if pyw.exists() else exe
    return [str(exe), entry]


def autostart_command() -> str:
    args = _launch_args()
    if IS_WINDOWS:
        return ' '.join(f'"{arg}"' for arg in args)
    return shlex.join(args)


def _xdg_autostart_path() -> Path:
    xdg = os.environ.get('XDG_CONFIG_HOME')
    base = Path(xdg) if xdg else Path.home() / '.config'
    return base / 'autostart' / 'malyshata.desktop'


def _desktop_exec_quote(arg: str) -> str:
    """Кавычки по правилам поля Exec в .desktop-файле."""
    arg = str(arg).replace('%', '%%')
    if arg and not re.search(r'[\s"\'\\><~|&;$*?#()`]', arg):
        return arg
    escaped = (arg.replace('\\', '\\\\').replace('"', '\\"')
               .replace('`', '\\`').replace('$', '\\$'))
    return f'"{escaped}"'


def _linux_autostart_text() -> str:
    launch = ' '.join(_desktop_exec_quote(arg) for arg in _launch_args())
    lines = [
        '[Desktop Entry]',
        'Type=Application',
        'Version=1.0',
        'Name=Малышата',
        'Name[en]=Malyshata',
        'Comment=Пиксельные котята на рабочем столе',
        'Comment[en]=Pixel kittens on your desktop',
        f'Exec={launch}',
    ]
    icon = asset_path('app_icon.png')
    if icon.is_file():
        lines.append(f'Icon={icon}')
    lines += [
        'Terminal=false',
        'X-GNOME-Autostart-enabled=true',
        'X-GNOME-Autostart-Delay=4',
        'StartupNotify=false',
    ]
    return '\n'.join(lines) + '\n'


def is_autostart_enabled() -> bool:
    if not IS_WINDOWS:
        try:
            return _xdg_autostart_path().is_file()
        except OSError:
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
    if not IS_WINDOWS:
        path = _xdg_autostart_path()
        legacy = path.with_name('zaykotiki.desktop')
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_linux_autostart_text(), encoding='utf-8')
        else:
            for target in (path, legacy):
                try:
                    target.unlink()
                except FileNotFoundError:
                    pass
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
