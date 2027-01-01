from __future__ import annotations

import os
import sys
import time
import traceback

from PySide6.QtCore import QLockFile, QPoint, QPointF, QTimer, Qt, QUrl
from PySide6.QtGui import QAction, QCursor, QDesktopServices, QFont, QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QSystemTrayIcon

from . import __version__, pixel_art, tv_art
from .blanket_dialog import BlanketDialog
from .card_art import prepare_photo_cover
from .cat_style import MAX_CATS, STYLES
from .config import (APP_NAME, APP_TITLE, DESKTOP_ICONS_SUPPORTED, IS_WINDOWS, asset_path, data_dir,
                     is_autostart_enabled, load_settings, save_settings, set_autostart)
from .gift_dialog import GiftDialog
from .icon_bridge import DesktopIconBridge
from .moments import MOMENTS
from .developer import (DEV_CATS_CODE, DEV_CATS_HARD_LIMIT, DEV_CATS_PER_PRESS,
                        DEV_COIN_AMOUNT, DEV_COIN_CODE, DEV_TRACK_CODE, normalize_code)
from .dock import DockWindow
from .music import MusicPlayer, OneShotMusicPlayer
from .sounds import CatSounds
from .overlay import Overlay
from .settings_dialog import SettingsDialog
from .theme import font, install_platform_fonts
from .updater import (RELEASES_URL, ReleaseCheckThread, UpdateDialog, installed_app_dir, is_newer,
                      launch_installer, update_install_supported)
from .world import BLANKET_COST, TV_BED_COST, World, moscow_minutes


def _install_excepthook() -> None:
    def hook(exc_type, exc, tb):
        try:
            path = data_dir() / 'error.log'
            with path.open('a', encoding='utf-8') as f:
                f.write(time.strftime('[%Y-%m-%d %H:%M:%S] ') + ''.join(traceback.format_exception(exc_type, exc, tb)) + '\n')
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc, tb)
    sys.excepthook = hook


def _set_windows_app_id() -> None:
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ArtishaStudio.Malyshata.1')
        except Exception:
            pass


class LazyPhotoCovers:
    """Ленивая галерея открыток: фото читается только в момент показа.

    Раньше при запуске готовились все 11 обложек 744×700 — около 23 МБ,
    которые лежали в памяти до конца работы. Теперь хранятся лишь текущая
    и предыдущая открытки (LRU на две штуки), а остальные читаются с диска,
    когда котик действительно принесёт фото.
    """

    def __init__(self, moments, *, max_cached: int = 2, width: int = 372,
                 height: int = 350, dpr: float = 2.0):
        self._moments = tuple(moments)
        self._max_cached = max(1, int(max_cached))
        self._width = int(width)
        self._height = int(height)
        self._dpr = float(dpr)
        self._cache = {}
        self._fallback = None
        self.loads = 0

    def __len__(self) -> int:
        return len(self._moments)

    def _prepare(self, path):
        self.loads += 1
        return prepare_photo_cover(str(path), width=self._width, height=self._height, dpr=self._dpr)

    def _fallback_cover(self):
        if self._fallback is None:
            self._fallback = prepare_photo_cover(str(asset_path('default_photo.png')),
                                                 width=self._width, height=self._height, dpr=self._dpr)
        return self._fallback

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        total = len(self._moments)
        if total == 0:
            raise IndexError(index)
        idx = int(index)
        if idx < 0:
            idx += total
        if idx < 0 or idx >= total:
            raise IndexError(index)
        cover = self._cache.pop(idx, None)
        if cover is None:
            cover = self._prepare(self._moments[idx].photo_path)
            if cover is None or cover.isNull():
                cover = self._fallback_cover()
        if cover is not None:
            self._cache[idx] = cover
            if len(self._cache) > self._max_cached:
                self._cache.pop(next(iter(self._cache)))
        return cover


class MalyshataApp:
    def __init__(self, app: QApplication, lock: QLockFile):
        self.app = app
        self.lock = lock
        self.settings = load_settings()
        self.primary = QGuiApplication.primaryScreen()
        if self.primary is None:
            raise RuntimeError('Не найден экран')
        self.avail = self.primary.availableGeometry()
        self.W = float(self.avail.width())
        self.H = float(self.avail.height())

        self.dpr = float(self.primary.devicePixelRatio() or 1.0)
        self._icons_supported = DESKTOP_ICONS_SUPPORTED
        self.icon_bridge = DesktopIconBridge(self.W, self.H, self.avail.x(), self.avail.y(), self.dpr)
        self.world = World(
            width=self.W, height=self.H, icon_anchors=self.icon_bridge.anchors,
            icon_names=self.icon_bridge.names,
            icon_curiosity=int(self.settings.get('icon_curiosity', 55)),
            icon_mischief=int(self.settings.get('icon_mischief', 4)),
            icon_stealing=bool(self.settings.get('icon_stealing', True)) and self._icons_supported,
            cat_count=int(self.settings.get('cat_count', 3)),
            rng_seed=int(time.time()) & 0x7fffffff,
            cursor_chase=bool(self.settings.get('cursor_chase', True)),
            auto_cards=bool(self.settings.get('auto_cards', True)),
            wallet=int(self.settings.get('wallet', 0)),
            unlimited_cats=bool(self.settings.get('dev_unlimited_cats', False)),
            power_saving=bool(self.settings.get('power_saving', False)),
            night_schedule=bool(self.settings.get('night_schedule', True)),
            sleep_start=int(self.settings.get('sleep_start', 60)),
            sleep_end=int(self.settings.get('sleep_end', 540)),
            fishing_spares_sleeping=bool(self.settings.get('fishing_spares_sleeping', True)),
            clock_provider=moscow_minutes,
        )
        pixel_filter = bool(self.settings.get('pixel_filter', False))
        pixel_art.set_pixel_filter(pixel_filter)
        tv_art.set_pixel_filter(pixel_filter)
        pixel_art.set_display_scale(self.dpr)
        tv_art.set_display_scale(self.dpr)
        self.world.wallet_callback = self._on_wallet_changed
        self._last_wallet_save = time.monotonic()
        self.icon_bridge.attach_world(self.world)
        self.photo_covers = self._build_photo_covers()
        self.overlay = Overlay(self.world, self.photo_covers, self.avail.topLeft(), self.avail.size())
        self.overlay.mode_changed.connect(self._on_mode_changed)
        self.dock = DockWindow()
        self.dock.set_theme('classic')
        self.dock.place_at_bottom_center(self.avail, self.settings.get('dock_pos'))
        self.dock.action.connect(self._on_dock_action)
        self.dock.moved.connect(self._on_dock_moved)
        self.dock.drag_started.connect(self._on_dock_drag_started)
        self.dock.drag_finished.connect(self._on_dock_drag_finished)
        self.dock.set_wallet(int(self.world.wallet))

        self._cats_visible = True
        self._dock_visible = True
        self._dock_was_visible_before_hide = True
        self._settings_open = False
        self._quitting = False
        self._cleaned = False
        self._update_dialog_open = False
        self._update_check_thread = None
        self._pending_restart = False
        self._gift_open = False
        self._blanket_open = False

        self.music = MusicPlayer(str(asset_path('music/columbina_lullaby.mp3')))
        self.music.set_volume(int(self.settings.get('music_volume', 100)))
        if self.settings.get('music_on', False) and not self.music.play():
            self.settings['music_on'] = False
        self.dock.set_music_active(self.music.is_playing())

        # Секретный трек из кода разработчика: играет один раз и исчезает.
        self.secret_track = OneShotMusicPlayer(str(asset_path('music/developer_track.mp3')))
        self._secret_active = False
        self._secret_started_at = 0.0
        self._music_before_secret = False
        self._secret_timer = QTimer(self.app)
        self._secret_timer.setInterval(400)
        self._secret_timer.timeout.connect(self._poll_secret_track)

        self.sounds = CatSounds(asset_path('sounds'))
        self.sounds.set_volume('meow', int(self.settings.get('meow_volume', 100)))
        self.sounds.set_volume('purr', int(self.settings.get('purr_volume', 100)))
        self.sounds.set_volume('step', int(self.settings.get('step_volume', 100)))
        self.sounds.set_enabled(bool(self.settings.get('sounds_on', True)))
        self.sounds.preload()
        self.world.sound_hook = self._play_cat_sound

        self._build_tray()
        self.overlay.show()
        self.dock.show()
        self.overlay.raise_()
        self.dock.raise_()
        self._on_mode_changed(None)

        # Первый запуск: дружелюбная подсказка. Позже не мешаем.
        if self.settings.get('first_run', True):
            QTimer.singleShot(550, self._show_first_run_toast)
            self.settings['first_run'] = False
            save_settings(self.settings)

        # Проверяем обновления в фоне: при запуске и раз в 3 часа.
        QTimer.singleShot(9000, self._auto_check_updates)
        self._update_timer = QTimer(self.app)
        self._update_timer.setInterval(3 * 60 * 60 * 1000)
        self._update_timer.timeout.connect(self._auto_check_updates)
        self._update_timer.start()

    def _build_photo_covers(self) -> LazyPhotoCovers:
        """Встроенная галерея: одиннадцать фото-моментов, читаются по требованию."""
        return LazyPhotoCovers(MOMENTS, max_cached=2, width=372, height=350, dpr=2.0)

    def _show_first_run_toast(self) -> None:
        self.world.show_toast(
            "Привет! Тронь соню — она проснётся и убежит. Угости котиков вкусняшкой, возьми удочку или загляни в «Сюрприз» ♥",
            9.0,
        )

    # ------------------------------------------------------------------ трей
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(QIcon(str(asset_path('app_icon.ico'))), self.app)
        self.tray.setToolTip('Малышата — пушистые котики от Artisha Studio')
        self.tray_menu = __import__('PySide6.QtWidgets', fromlist=['QMenu']).QMenu()
        self.tray_menu.setToolTipsVisible(True)

        self.act_show_dock = QAction('Скрыть панель', self.tray_menu)
        self.act_show_dock.triggered.connect(self._toggle_dock)
        self.tray_menu.addAction(self.act_show_dock)
        self.tray_menu.addSeparator()

        self.act_feed = QAction('Покормить…', self.tray_menu)
        self.act_feed.triggered.connect(lambda: self._tray_action('food'))
        self.tray_menu.addAction(self.act_feed)
        self.act_treats = QAction('Дать вкусняшки…', self.tray_menu)
        self.act_treats.triggered.connect(lambda: self._tray_action('treats'))
        self.tray_menu.addAction(self.act_treats)
        self.act_water = QAction('Поставить водичку…', self.tray_menu)
        self.act_water.triggered.connect(lambda: self._tray_action('water'))
        self.tray_menu.addAction(self.act_water)
        self.act_rod = QAction('Удочка с рыбкой', self.tray_menu)
        self.act_rod.setCheckable(True)
        self.act_rod.triggered.connect(lambda: self._tray_action('rod'))
        self.tray_menu.addAction(self.act_rod)
        self.act_music = QAction('Музыка (включить / выключить)', self.tray_menu)
        self.act_music.setCheckable(True)
        self.act_music.triggered.connect(lambda: self._toggle_music())
        self.tray_menu.addAction(self.act_music)
        self.act_sounds = QAction('Звуки малышат', self.tray_menu)
        self.act_sounds.setCheckable(True)
        self.act_sounds.triggered.connect(lambda: self._toggle_sounds())
        self.tray_menu.addAction(self.act_sounds)
        self.act_call = QAction('Позвать котиков', self.tray_menu)
        self.act_call.triggered.connect(lambda: self._tray_action('call'))
        self.tray_menu.addAction(self.act_call)
        self.act_return = QAction('Вернуть убежавших', self.tray_menu)
        self.act_return.triggered.connect(lambda: self._tray_action('return'))
        self.tray_menu.addAction(self.act_return)
        self.act_release = QAction('Отпустить котиков гулять', self.tray_menu)
        self.act_release.triggered.connect(lambda: self._tray_action('release'))
        self.tray_menu.addAction(self.act_release)
        self.act_blanket = QAction('Пледик на котика…', self.tray_menu)
        self.act_blanket.triggered.connect(lambda: self._tray_action('blanket_pick'))
        self.tray_menu.addAction(self.act_blanket)
        self.act_card = QAction('Романтическая открытка', self.tray_menu)
        self.act_card.triggered.connect(lambda: self._tray_action('photo'))
        self.tray_menu.addAction(self.act_card)
        self.act_gift = QAction('Подарочек от Артура', self.tray_menu)
        self.act_gift.triggered.connect(lambda: self.open_gift_dialog())
        self.tray_menu.addAction(self.act_gift)
        self.act_restore_icons = QAction('Вернуть значки на место', self.tray_menu)
        self.act_restore_icons.triggered.connect(lambda: self.restore_desktop_icons())
        self.tray_menu.addAction(self.act_restore_icons)
        if not self._icons_supported:
            self.act_restore_icons.setVisible(False)
        self.act_clear_items = QAction('Убрать все предметы с рабочего стола', self.tray_menu)
        self.act_clear_items.setToolTip('Миски, лежанки и ТВ-кровати; за ТВ-кровати малышарики вернутся')
        self.act_clear_items.triggered.connect(lambda: self.clear_all_items())
        self.tray_menu.addAction(self.act_clear_items)
        self.tray_menu.addSeparator()

        if IS_WINDOWS:
            self.act_update = QAction('Проверить обновления…', self.tray_menu)
            self.act_update.triggered.connect(lambda: self.open_update_dialog())
        else:
            self.act_update = QAction('Релизы на GitHub…', self.tray_menu)
            self.act_update.triggered.connect(self._open_releases_page)
        self.tray_menu.addAction(self.act_update)
        self.act_settings = QAction('Настройки…', self.tray_menu)
        self.act_settings.triggered.connect(self.open_settings)
        self.tray_menu.addAction(self.act_settings)
        self.act_toggle_cats = QAction('Скрыть котиков', self.tray_menu)
        self.act_toggle_cats.triggered.connect(self._toggle_cats)
        self.tray_menu.addAction(self.act_toggle_cats)
        self.tray_menu.addSeparator()
        self.act_exit = QAction('Закрыть Малышат', self.tray_menu)
        self.act_exit.triggered.connect(self.quit)
        self.tray_menu.addAction(self.act_exit)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()
        self._sync_tray()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_dock()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.show_dock()

    def _sync_tray(self) -> None:
        self.act_show_dock.setText('Скрыть панель' if self.dock.isVisible() else 'Показать панель')
        self.act_toggle_cats.setText('Скрыть котиков' if self._cats_visible else 'Показать котиков')
        self.act_rod.setChecked(bool(self.world.fishing))
        if hasattr(self, 'act_music'):
            self.act_music.setChecked(self.music.is_playing())
        if hasattr(self, 'act_sounds'):
            self.act_sounds.setChecked(bool(self.settings.get('sounds_on', True)))

    def _on_mode_changed(self, mode) -> None:
        self.dock.set_active_key(mode)
        if hasattr(self, 'act_rod'):
            self.act_rod.setChecked(bool(self.world.fishing))

    def _toggle_dock(self) -> None:
        if self.dock.isVisible():
            self.hide_dock()
        else:
            self.show_dock()

    def show_dock(self) -> None:
        if not self._cats_visible:
            self._cats_visible = True
            self.overlay.show()
            self.overlay.raise_()
        self.dock.show()
        self.dock.raise_()
        self._dock_visible = True
        self._sync_tray()

    def hide_dock(self) -> None:
        self.dock.hide()
        self._dock_visible = False
        self._sync_tray()
        if hasattr(self, 'tray') and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.showMessage('Малышата', 'Панель спрятана. Клик по значку в трее вернёт её.',
                                  QSystemTrayIcon.MessageIcon.Information, 3500)

    def _toggle_cats(self) -> None:
        if self._cats_visible:
            self._dock_was_visible_before_hide = self.dock.isVisible()
            self.overlay.cancel_tool()
            self.overlay.hide()
            self.dock.hide()
            self._cats_visible = False
        else:
            self._cats_visible = True
            self.overlay.show()
            self.overlay.raise_()
            if self._dock_was_visible_before_hide:
                self.dock.show()
                self.dock.raise_()
            self._sync_tray()
        self._sync_tray()

    def _tray_action(self, key: str) -> None:
        if not self._cats_visible:
            self._cats_visible = True
            self.overlay.show()
            self.overlay.raise_()
            if self._dock_was_visible_before_hide:
                self.dock.show()
                self.dock.raise_()
            self._sync_tray()
        self._on_dock_action(key)

    # ------------------------------------------------------------------ действия панели
    def _on_dock_action(self, key: str) -> None:
        if key in ('food', 'water', 'treats', 'bed', 'tv', 'blanket'):
            if key == 'tv' and self.world.wallet < TV_BED_COST:
                self.world.show_toast(
                    f'Телевизор стоит {TV_BED_COST} малышариков — пока не хватает. Рыбачь удочкой: 1 малышарик в секунду за каждого котика ♥',
                    4.2)
                return
            if self.overlay.placement == key:
                self.overlay.cancel_placement_only()
                return
            if not self._cats_visible:
                self._cats_visible = True
                self.overlay.show()
                self.overlay.raise_()
            self.overlay.start_placement(key)
            self._sync_tray()
            if key == 'food':
                self.world.show_toast("Кликни по рабочему столу — поставлю миску с кормом. Esc — отмена.", 5.2)
            elif key == 'water':
                self.world.show_toast("Кликни по рабочему столу — налью водички. Esc — отмена.", 5.2)
            elif key == 'bed':
                self.world.show_toast("Кликни по котику — постелю лежанку под него. Или по свободному месту — общую. Потом её можно перетащить, а ПКМ — убрать. Esc — отмена.", 6.2)
            elif key == 'tv':
                self.world.show_toast(
                    f"Кликни по котику — ТВ-кровать встанет под него. {TV_BED_COST} малышариков · потяни — перетащить, ПКМ — убрать с возвратом монет. Esc — отмена.", 6.2)
            elif key == 'blanket':
                self.world.show_toast(
                    f'Кликни по котику — накину пледик за {BLANKET_COST} малышариков, а с укутанного сниму бесплатно. '
                    'Или перетащи значок «Пледик» с панели на котика. Esc — отмена.', 6.6)
            else:
                self.world.show_toast("Кликни по рабочему столу — насыплю вкусняшек. Esc — отмена.", 5.2)
            return
        if key == 'blanket_pick':
            self.open_blanket_dialog()
            return
        if key == 'rod':
            if not self._cats_visible:
                self._cats_visible = True
                self.overlay.show()
                self.overlay.raise_()
            active = self.overlay.toggle_fishing()
            self._sync_tray()
            if active:
                if self.world.fishing_spares_sleeping:
                    self.world.show_toast("Води мышкой — рыбка поплывёт за курсором. Сонь не бужу — пусть досыпают. За каждого котика — 1 малышарик в секунду. Ещё раз нажми «Удочка» или Esc, чтобы убрать.", 6.2)
                else:
                    self.world.show_toast("Води мышкой — рыбка поплывёт за курсором. За каждого котика — 1 малышарик в секунду. Ещё раз нажми «Удочка» или Esc, чтобы убрать.", 6.2)
            return
        if key == 'call':
            self.overlay.cancel_tool()
            n = self.world.call_cats()
            if n:
                self.world.show_toast("Котята бегут знакомиться! ♥", 2.8)
            return
        if key == 'return':
            self.overlay.cancel_tool()
            n = self.world.invite_back_cats()
            if n:
                self.world.show_toast("Котята возвращаются домой ♥", 2.8)
            else:
                self.world.show_toast("Все котята уже дома ♥", 2.4)
            return
        if key == 'release':
            self.overlay.cancel_tool()
            self.world.release_cats()
            self._sync_tray()
            return
        if key == 'photo':
            self.overlay.cancel_tool()
            started = self.world.request_card(manual=True)
            if not started and self.world.card is not None and self.world.card.phase not in ('settled',):
                self.world.show_toast("Открытка уже в пути — котик старается! ♥", 2.5)
            return
        if key == 'restore':
            self.restore_desktop_icons()
            return
        if key == 'clear_items':
            self.clear_all_items()
            return
        if key == 'settings':
            self.open_settings()
            return
        if key == 'update':
            self.open_update_dialog()
            return
        if key == 'hide':
            self.hide_dock()
            return
        if key == 'music':
            self._toggle_music()
            return
        if key == 'gift':
            self.open_gift_dialog()
            return
        if key == 'quit':
            self.quit()
            return

    # ------------------------------------------------------------------ перетаскивание пледика с панели
    def _on_dock_drag_started(self, key: str) -> None:
        if key != 'blanket':
            return
        if not self._cats_visible:
            self._cats_visible = True
            self.overlay.show()
            self.overlay.raise_()
        self.overlay.cancel_tool()
        self.overlay.set_blanket_drag(True)
        self.world.show_toast(
            f'Брось пледик на котика: накину за {BLANKET_COST} малышариков, а с укутанного сниму ♥', 3.2)

    def _on_dock_drag_finished(self, key: str, pos) -> None:
        if key != 'blanket':
            return
        local = self.overlay.mapFromGlobal(pos)
        self.overlay.drop_blanket(QPointF(local))

    # ------------------------------------------------------------------ коды разработчика
    def _apply_developer_code(self, code: str) -> dict:
        code = normalize_code(code)
        if code == DEV_COIN_CODE:
            self.world.add_wallet(DEV_COIN_AMOUNT)
            self.settings['wallet'] = int(self.world.wallet)
            save_settings(self.settings)
            formatted = f'{DEV_COIN_AMOUNT:,}'.replace(',', ' ')
            return {'ok': True, 'message': f'Начислено {formatted} малышариков ♥'}
        if code == DEV_CATS_CODE:
            already = bool(self.settings.get('dev_unlimited_cats', False))
            self.settings['dev_unlimited_cats'] = True
            save_settings(self.settings)
            message = ('Кнопка подселения котиков уже открыта.' if already else
                       f'Кнопка подселения котиков открыта: +{DEV_CATS_PER_PRESS} котиков за нажатие, '
                       f'без обычного лимита в {MAX_CATS}.')
            return {'ok': True, 'message': message, 'unlock_cats': True}
        if code == DEV_TRACK_CODE:
            if self._play_secret_track():
                return {'ok': True, 'message': 'Секретный трек включён. Он играет один раз — после окончания исчезнет.'}
            return {'ok': False, 'message': 'Не удалось включить трек: ' + (self.secret_track.last_error or 'проверь файл трека')}
        return {'ok': False, 'message': 'Неизвестный код.'}

    def _spawn_developer_cats(self) -> int:
        current = self.world.total_cat_count()
        if current >= DEV_CATS_HARD_LIMIT:
            raise ValueError(f'Достигнут технический предел {DEV_CATS_HARD_LIMIT} котиков')
        target = min(DEV_CATS_HARD_LIMIT, current + DEV_CATS_PER_PRESS)
        self.settings['dev_unlimited_cats'] = True
        self.world.set_cat_count(target, allow_more=True)
        self.settings['cat_count'] = self.world.total_cat_count()
        save_settings(self.settings)
        self.world.show_toast(f'Котиков теперь {self.world.total_cat_count()} — целая пушистая банда! ♥', 2.8)
        return self.world.total_cat_count()

    # ------------------------------------------------------------------ секретный трек
    def _play_secret_track(self) -> bool:
        if not self._secret_active:
            self._music_before_secret = bool(self.music.is_playing())
        if self.music.is_playing():
            self.music.pause()
            self.dock.set_music_active(False)
            if hasattr(self, 'act_music'):
                self.act_music.setChecked(False)
        if not self.secret_track.play_once():
            self._secret_active = False
            self._secret_timer.stop()
            self._restore_music_after_secret()
            return False
        self._secret_active = True
        self._secret_started_at = time.monotonic()
        if not self._secret_timer.isActive():
            self._secret_timer.start()
        return True

    def _restore_music_after_secret(self) -> None:
        should_play = bool(self._music_before_secret)
        self._music_before_secret = False
        if should_play and not self.music.is_playing():
            now = bool(self.music.play())
            self.dock.set_music_active(now)
            if hasattr(self, 'act_music'):
                self.act_music.setChecked(now)
            if not now:
                self.world.show_toast('Фоновая музыка не включилась: ' + (self.music.last_error or 'проверь файл'), 3.4)

    def _poll_secret_track(self) -> None:
        if not self._secret_active:
            self._secret_timer.stop()
            return
        if time.monotonic() - self._secret_started_at < 0.8:
            return
        if not self.secret_track.is_finished():
            return
        self._secret_active = False
        self._secret_timer.stop()
        self.secret_track.close()
        self._restore_music_after_secret()
        self.world.show_toast('Секретный трек закончился ♥', 2.4)
        self._sync_tray()

    def _on_wallet_changed(self, value: int) -> None:
        """Кошелёк изменился: обновляем панель и бережно сохраняем настройки."""
        self.settings['wallet'] = max(0, int(value))
        dock = getattr(self, 'dock', None)
        if dock is not None:
            dock.set_wallet(int(value))
        now = time.monotonic()
        if now - getattr(self, '_last_wallet_save', 0.0) >= 2.0:
            self._last_wallet_save = now
            try:
                save_settings(self.settings)
            except Exception:
                pass

    def _play_cat_sound(self, name: str) -> None:
        try:
            self.sounds.play(name)
        except Exception:
            pass

    def _toggle_sounds(self) -> None:
        now = not bool(self.settings.get('sounds_on', True))
        self.settings['sounds_on'] = now
        save_settings(self.settings)
        self.sounds.set_enabled(now)
        if hasattr(self, 'act_sounds'):
            self.act_sounds.setChecked(now)
        self.world.show_toast('Звуки малышат включены ♥' if now else 'Звуки малышат выключены', 2.2)

    def _toggle_music(self) -> None:
        if self._secret_active:
            self.world.show_toast('Сначала пусть секретный трек доиграет ♥', 2.4)
            return
        if self.music.is_playing():
            self.music.pause()
            now = False
        else:
            now = bool(self.music.play())
            if not now:
                self.world.show_toast('Не получилось включить музыку: ' + (self.music.last_error or 'проверь файл'), 3.4)
                self.dock.set_music_active(False)
                self.act_music.setChecked(False)
                return
        self.settings['music_on'] = now
        save_settings(self.settings)
        self.dock.set_music_active(now)
        self.act_music.setChecked(now)
        self._sync_tray()
        if now:
            self.world.show_toast('Музыка зазвучала ♥', 2.6)
        else:
            self.world.show_toast('Музыка выключена', 2.2)

    def open_blanket_dialog(self) -> None:
        """Открыть список котиков, чтобы накинуть или снять пледик у выбранного."""
        if (getattr(self, '_blanket_open', False) or self._settings_open or self._update_dialog_open
                or self._gift_open or self._quitting):
            return
        self._blanket_open = True
        try:
            if not self._cats_visible:
                self._cats_visible = True
                self.overlay.show()
                self.overlay.raise_()
            if self.overlay.placement is not None:
                self.overlay.cancel_placement_only()
            self._sync_tray()
            dlg = BlanketDialog(self.world)
            dlg.adjustSize()
            avail = self.primary.availableGeometry()
            dlg.move(avail.center().x() - dlg.width() // 2,
                     avail.center().y() - dlg.height() // 2)
            dlg.exec()
            dlg.deleteLater()
        finally:
            self._blanket_open = False

    def open_gift_dialog(self) -> None:
        if self._gift_open or self._settings_open or self._update_dialog_open or self._quitting:
            return
        self._gift_open = True
        dock_was_visible = self.dock.isVisible()
        cats_were_visible = self._cats_visible
        self.overlay.cancel_tool()
        self.overlay.hide()
        self.dock.hide()
        self._sync_tray()
        try:
            dlg = GiftDialog()
            dlg.adjustSize()
            avail = self.primary.availableGeometry()
            dlg.move(avail.center().x() - dlg.width() // 2, avail.center().y() - dlg.height() // 2)
            dlg.exec()
            dlg.deleteLater()
        finally:
            self._gift_open = False
            self.dock.set_active_key(None)
            if cats_were_visible:
                self._cats_visible = True
                self.overlay.show()
                self.overlay.raise_()
            if dock_was_visible:
                self.dock.show()
                self.dock.raise_()
                self._dock_visible = True
            self._sync_tray()

    def _on_dock_moved(self, pos: QPoint) -> None:
        self.settings['dock_pos'] = [int(pos.x()), int(pos.y())]
        save_settings(self.settings)

    def restore_desktop_icons(self, announce: bool = True) -> int:
        """Кнопка «Вернуть значки на место» и уборка при выходе."""
        try:
            restored = int(self.icon_bridge.restore_all())
        except Exception:
            restored = 0
        if announce:
            text = 'Готово: значки снова на своих местах ♥' if restored else 'Значки уже на своих местах ♥'
            self.world.show_toast(text, 2.8)
        return restored

    def clear_all_items(self, announce: bool = True) -> tuple[int, int]:
        """Убрать все миски, лежанки и ТВ-кровати. Возвращает (убрано, возвращено монет)."""
        removed, refund = self.world.remove_all_items()
        if announce:
            if removed:
                text = f'Убрано предметов: {removed}'
                if refund:
                    text += f' · вернулось {refund} малышариков ♥'
                else:
                    text += ' ♥'
            else:
                text = 'На рабочем столе нет предметов ♥'
            self.world.show_toast(text, 3.2)
        return removed, refund

    # ------------------------------------------------------------------ обновления
    def _auto_check_updates(self) -> None:
        # В Linux-сборке нет автоустановки: релизы пока содержат только Windows-архивы.
        if not IS_WINDOWS:
            return
        if self._quitting or self._settings_open or self._update_dialog_open or self._gift_open:
            return
        if self._update_check_thread is not None:
            return
        th = ReleaseCheckThread(parent=self.app)
        th.done.connect(self._auto_update_checked)
        self._update_check_thread = th
        th.start()

    def _open_releases_page(self) -> None:
        QDesktopServices.openUrl(QUrl(RELEASES_URL))

    def _auto_update_checked(self, info, error: str) -> None:
        self._update_check_thread = None
        if error or info is None:
            return
        if is_newer(info.version, __version__) and not self._quitting:
            self.open_update_dialog(info)

    def open_update_dialog(self, info=None) -> None:
        if self._update_dialog_open or self._quitting or self._gift_open or self._settings_open:
            return
        self._update_dialog_open = True
        dock_was_visible = self.dock.isVisible()
        cats_were_visible = self._cats_visible
        self.overlay.cancel_tool()
        self.overlay.hide()
        self.dock.hide()
        self._sync_tray()
        try:
            dlg = UpdateDialog(__version__, info=info,
                               auto_install=update_install_supported(),
                               install_handler=self._install_update)
            dlg.adjustSize()
            avail = self.primary.availableGeometry()
            dlg.move(avail.center().x() - dlg.width() // 2,
                     avail.center().y() - dlg.height() // 2)
            dlg.exec()
            dlg.deleteLater()
        finally:
            self._update_dialog_open = False
            if self._pending_restart:
                self.quit()
            else:
                self.dock.set_active_key(None)
                if cats_were_visible:
                    self._cats_visible = True
                    self.overlay.show()
                    self.overlay.raise_()
                if dock_was_visible:
                    self.dock.show()
                    self.dock.raise_()
                    self._dock_visible = True
                self._sync_tray()

    def _install_update(self, source_dir, info) -> bool:
        try:
            launch_installer(source_dir, installed_app_dir(), os.getpid())
        except Exception as exc:
            QMessageBox.warning(None, 'Малышата',
                                f'Не удалось запустить установку обновления:\n{exc}')
            return False
        self._pending_restart = True
        return True

    # ------------------------------------------------------------------ настройки
    def open_settings(self) -> None:
        if self._settings_open:
            return
        self._settings_open = True
        dock_was_visible = self.dock.isVisible()
        cats_were_visible = self._cats_visible
        self.overlay.cancel_tool()
        self.overlay.hide()
        self.dock.hide()
        self._sync_tray()
        try:
            self.settings['autostart'] = is_autostart_enabled()
            names = [c.name for c in self.world.cats]
            dlg = SettingsDialog(self.settings, names, restore_callback=self.restore_desktop_icons,
                                 developer_callback=self._apply_developer_code,
                                 spawn_cats_callback=self._spawn_developer_cats,
                                 items_callback=self.clear_all_items,
                                 icons_supported=self._icons_supported)
            # центрируем на экране
            dlg.adjustSize()
            avail = self.primary.availableGeometry()
            dlg.move(avail.center().x() - dlg.width() // 2, avail.center().y() - dlg.height() // 2)
            result = dlg.exec()
            if result == QDialog.DialogCode.Accepted:
                self._apply_settings_dialog(dlg)
            dlg.deleteLater()
        finally:
            self._settings_open = False
            self.dock.set_active_key(None)
            if cats_were_visible:
                self._cats_visible = True
                self.overlay.show()
                self.overlay.raise_()
            if dock_was_visible:
                self.dock.show()
                self.dock.raise_()
                self._dock_visible = True
            self._sync_tray()

    def _apply_settings_dialog(self, dlg: SettingsDialog) -> None:
        vals = dlg.result_values()
        errors: list[str] = []
        self.settings['cursor_chase'] = bool(vals['cursor_chase'])
        self.settings['auto_cards'] = bool(vals['auto_cards'])
        self.world.cursor_chase = bool(vals['cursor_chase'])
        self.world.auto_cards = bool(vals['auto_cards'])
        self.settings['fishing_spares_sleeping'] = bool(
            vals.get('fishing_spares_sleeping', self.settings.get('fishing_spares_sleeping', True)))
        self.world.fishing_spares_sleeping = self.settings['fishing_spares_sleeping']
        if not vals['cursor_chase']:
            for c in self.world.cats:
                if c.mode == 'chase_cursor' and c.chase_kind == 'play':
                    self.world._enter_sit(c)
        if vals['auto_cards'] and not self.world.auto_cards:
            pass
        if vals['auto_cards']:
            # при включении не ждём полчаса, но и не мешаем сразу
            self.world.next_card_at = min(self.world.next_card_at, self.world.t + 35.0)
        new_count = int(vals['cat_count'])
        if new_count != self.world.total_cat_count():
            self.world.set_cat_count(new_count, allow_more=bool(self.settings.get('dev_unlimited_cats', False)))
        self.settings['cat_count'] = self.world.total_cat_count()
        curiosity = int(vals.get('icon_curiosity', self.settings.get('icon_curiosity', 55)))
        mischief = int(vals.get('icon_mischief', self.settings.get('icon_mischief', 4)))
        self.settings['icon_curiosity'] = curiosity
        self.settings['icon_mischief'] = mischief
        stealing = bool(vals.get('icon_stealing', self.settings.get('icon_stealing', True))) and self._icons_supported
        self.settings['icon_stealing'] = stealing
        self.world.configure_icon_behavior(curiosity, mischief, stealing=stealing)
        pixel_filter = bool(vals.get('pixel_filter', self.settings.get('pixel_filter', False)))
        power_saving = bool(vals.get('power_saving', self.settings.get('power_saving', False)))
        self.settings['pixel_filter'] = pixel_filter
        self.settings['power_saving'] = power_saving
        pixel_art.set_pixel_filter(pixel_filter)
        tv_art.set_pixel_filter(pixel_filter)
        self.world.power_saving = power_saving
        night_schedule = bool(vals.get('night_schedule', self.settings.get('night_schedule', True)))
        sleep_start = int(vals.get('sleep_start', self.settings.get('sleep_start', 60)))
        sleep_end = int(vals.get('sleep_end', self.settings.get('sleep_end', 540)))
        self.settings['night_schedule'] = night_schedule
        self.settings['sleep_start'] = sleep_start % 1440
        self.settings['sleep_end'] = sleep_end % 1440
        self.world.apply_sleep_schedule(night_schedule, sleep_start, sleep_end)
        # Выбор темы отключён — всегда классика 1.16.
        self.settings['ui_theme'] = 'classic'
        self.dock.set_theme('classic')
        sounds_on = bool(vals.get('sounds_on', self.settings.get('sounds_on', True)))
        self.settings['sounds_on'] = sounds_on
        self.sounds.set_enabled(sounds_on)
        for key in ('meow_volume', 'purr_volume', 'step_volume', 'music_volume'):
            try:
                value = max(0, min(200, int(vals.get(key, self.settings.get(key, 100)))))
            except (TypeError, ValueError):
                value = 100
            self.settings[key] = value
        self.sounds.set_volume('meow', self.settings['meow_volume'])
        self.sounds.set_volume('purr', self.settings['purr_volume'])
        self.sounds.set_volume('step', self.settings['step_volume'])
        self.music.set_volume(self.settings['music_volume'])
        desired_music = bool(vals.get('music_on', self.settings.get('music_on', False)))
        if self._secret_active:
            # Секретный трек ещё играет: запомним желание и вернёмся к нему после него.
            self.settings['music_on'] = desired_music
            self._music_before_secret = desired_music
        else:
            if desired_music != bool(self.music.is_playing()):
                self._toggle_music()
            self.settings['music_on'] = bool(self.music.is_playing())
        try:
            if bool(vals['autostart']) != is_autostart_enabled():
                set_autostart(bool(vals['autostart']))
        except Exception as exc:
            errors.append(f'Не удалось изменить автозапуск: {exc}')
        save_settings(self.settings)
        if errors:
            QMessageBox.warning(self.dock, 'Малышата', '\n'.join(errors))

    # ------------------------------------------------------------------ завершение
    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self.cleanup()
        self.app.quit()

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        try:
            if self.dock.isVisible():
                p = self.dock.pos()
                self.settings['dock_pos'] = [int(p.x()), int(p.y())]
            self.settings['cat_count'] = self.world.total_cat_count()
            self.settings['wallet'] = int(self.world.wallet)
            save_settings(self.settings)
        except Exception:
            pass
        try:
            self.icon_bridge.restore_all()
        except Exception:
            pass
        try:
            timer = getattr(self, '_secret_timer', None)
            if timer is not None:
                timer.stop()
            secret = getattr(self, 'secret_track', None)
            if secret is not None:
                secret.close()
        except Exception:
            pass
        try:
            self.music.close()
        except Exception:
            pass
        try:
            self.sounds.close()
        except Exception:
            pass
        try:
            self._update_timer.stop()
        except Exception:
            pass
        th = self._update_check_thread
        if th is not None:
            try:
                th.wait(2000)
            except Exception:
                pass
            self._update_check_thread = None
        try:
            self.overlay._timer.stop()
            self.overlay.hide()
            self.dock.hide()
            self.tray.hide()
        except Exception:
            pass
        try:
            x11 = getattr(self.overlay, '_x11', None)
            if x11 is not None:
                x11.close()
        except Exception:
            pass
        try:
            self.lock.unlock()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    _install_excepthook()
    # В GNOME/KDE с XWayland клики сквозь оверлей работают только на xcb.
    if (not IS_WINDOWS and 'QT_QPA_PLATFORM' not in os.environ
            and os.environ.get('DISPLAY')):
        os.environ['QT_QPA_PLATFORM'] = 'xcb'
    _set_windows_app_id()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(argv if argv is not None else sys.argv)
    install_platform_fonts()
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setOrganizationName('Artisha Studio')
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    app.setFont(font(13.5))
    if not IS_WINDOWS:
        app.setDesktopFileName('malyshata')
    icon = QIcon(str(asset_path('app_icon.ico')))
    if icon.isNull():
        icon = QIcon(str(asset_path('app_icon.png')))
    app.setWindowIcon(icon)

    lock = QLockFile(str(data_dir() / 'instance.lock'))
    lock.setStaleLockTime(30000)
    if not lock.tryLock(100):
        box = QMessageBox()
        box.setWindowTitle(APP_TITLE)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowIcon(icon)
        box.setText('Малышата уже гуляют по рабочему столу.')
        box.setInformativeText('Поищи панель внизу экрана или значок в системном трее.')
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
        return 0

    try:
        controller = MalyshataApp(app, lock)
    except Exception as exc:
        lock.unlock()
        try:
            (data_dir() / 'error.log').write_text(traceback.format_exc(), encoding='utf-8')
        except Exception:
            pass
        box = QMessageBox()
        box.setWindowTitle(APP_TITLE)
        box.setIcon(QMessageBox.Icon.Critical)
        box.setText('Не удалось запустить Малышат.')
        box.setInformativeText(str(exc))
        box.exec()
        return 1

    app.aboutToQuit.connect(controller.cleanup)
    return int(app.exec())


if __name__ == '__main__':
    raise SystemExit(main())
