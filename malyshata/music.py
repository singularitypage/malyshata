"""Фоновая музыка: Windows MCI (MP3, плавный повтор) и QtMultimedia в Linux."""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path


class MusicError(OSError):
    pass


class MusicPlayer:
    """Один MP3-плейлист на процесс: включить, выключить (пауза) и закрыть при выходе."""

    VOLUME = 500  # 500 из 1000 — средняя громкость
    LOOP = True

    def __init__(self, path: str | Path):
        self.path = str(path)
        self.alias = f'malyshata_bgm_{os.getpid()}'
        self._opened = False
        self._paused = False
        self._playing = False
        self.last_error = ''
        self._volume_percent = 100
        self._qt_player = None
        self._qt_audio = None
        if sys.platform != 'win32':
            self._init_qt()

    # ------------------------------------------------------------------ Qt (Linux)
    def _init_qt(self) -> None:
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except Exception as exc:
            self.last_error = f'QtMultimedia недоступно: {exc}'
            return
        if not Path(self.path).is_file():
            self.last_error = 'Файл музыки не найден.'
            return
        try:
            audio = QAudioOutput()
            audio.setVolume(self._effective_volume())
            player = QMediaPlayer()
            player.setAudioOutput(audio)
            player.setLoops(QMediaPlayer.Loops.Infinite if self.LOOP else QMediaPlayer.Loops.Once)
            player.setSource(QUrl.fromLocalFile(self.path))
            self._qt_player = player
            self._qt_audio = audio
            self._opened = True
        except Exception as exc:
            self.last_error = str(exc)
            self._qt_player = None
            self._qt_audio = None

    def _qt_supported(self) -> bool:
        return self._qt_player is not None

    # ------------------------------------------------------------------ Windows MCI
    @staticmethod
    def _winmm():
        winmm = ctypes.windll.winmm
        winmm.mciSendStringW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        winmm.mciSendStringW.restype = ctypes.c_uint
        return winmm

    def _cmd(self, command: str) -> str:
        buf = ctypes.create_unicode_buffer(512)
        rc = self._winmm().mciSendStringW(command, buf, 511, None)
        if rc:
            raise MusicError(rc, buf.value or 'Windows не смог проиграть музыку')
        return buf.value

    def _open(self) -> bool:
        if self._opened:
            return True
        if not Path(self.path).is_file():
            self.last_error = 'Файл музыки не найден.'
            return False
        try:
            try:
                self._cmd(f'open "{self.path}" type mpegvideo alias {self.alias}')
            except MusicError:
                self._cmd(f'open "{self.path}" alias {self.alias}')
            self._cmd(f'setaudio {self.alias} volume to {int(round(self._effective_volume() * 1000))}')
            self._opened = True
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self._safe('close ' + self.alias)
            self._opened = False
            return False

    def _safe(self, command: str) -> None:
        try:
            self._winmm().mciSendStringW(command, None, 0, None)
        except Exception:
            pass

    # ------------------------------------------------------------------ общий API
    MAX_VOLUME_PERCENT = 200

    def _effective_volume(self) -> float:
        base = max(0.0, min(1.0, self.VOLUME / 1000.0))
        percent = max(0, min(self.MAX_VOLUME_PERCENT, int(self._volume_percent)))
        return max(0.0, min(1.0, base * percent / 100.0))

    def set_volume(self, percent: int) -> None:
        """Громкость основной музыки в процентах от обычной (0…200)."""
        try:
            percent = int(percent)
        except (TypeError, ValueError):
            return
        self._volume_percent = max(0, min(self.MAX_VOLUME_PERCENT, percent))
        if sys.platform != 'win32':
            if self._qt_audio is not None:
                try:
                    self._qt_audio.setVolume(self._effective_volume())
                except Exception:
                    pass
        elif self._opened:
            try:
                self._cmd(f'setaudio {self.alias} volume to {int(round(self._effective_volume() * 1000))}')
            except Exception:
                pass

    def volume(self) -> int:
        return int(self._volume_percent)

    def play(self) -> bool:
        if self._playing:
            return True
        if sys.platform != 'win32':
            if not self._qt_supported():
                return False
            try:
                if not self._paused:
                    self._qt_player.setPosition(0)
                self._qt_player.play()
                self._paused = False
                self._playing = True
                self.last_error = ''
                return True
            except Exception as exc:
                self.last_error = str(exc)
                return False
        if not self._open():
            return False
        try:
            if self._paused:
                self._cmd(f'resume {self.alias}')
            else:
                self._cmd(f'play {self.alias} repeat')
            self._paused = False
            self._playing = True
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False

    def pause(self) -> None:
        if not self._playing:
            return
        if sys.platform != 'win32':
            if self._qt_supported():
                try:
                    self._qt_player.pause()
                except Exception:
                    pass
            self._paused = True
            self._playing = False
            return
        try:
            self._cmd(f'pause {self.alias}')
        except Exception:
            pass
        self._paused = True
        self._playing = False

    def toggle(self) -> bool:
        if self._playing:
            self.pause()
            return False
        return self.play()

    def is_playing(self) -> bool:
        return bool(self._playing)

    def close(self) -> None:
        if sys.platform != 'win32':
            if self._qt_player is not None:
                try:
                    self._qt_player.stop()
                except Exception:
                    pass
            self._opened = False
            self._paused = False
            self._playing = False
            return
        if not self._opened:
            return
        self._safe('stop ' + self.alias)
        self._safe('close ' + self.alias)
        self._opened = False
        self._paused = False
        self._playing = False


class OneShotMusicPlayer(MusicPlayer):
    """MP3, который играет один раз без повтора; обычная (полная) громкость."""

    VOLUME = 1000
    LOOP = False

    def __init__(self, path: str | Path):
        super().__init__(path)
        self.alias = f'malyshata_oneshot_{os.getpid()}'

    def play_once(self) -> bool:
        """Начать трек с начала. Повтор (repeat) не используется."""
        if sys.platform != 'win32':
            if not self._qt_supported():
                return False
            try:
                self._qt_player.stop()
                self._qt_player.setPosition(0)
                self._qt_player.play()
                self._playing = True
                self._paused = False
                self.last_error = ''
                return True
            except Exception as exc:
                self.last_error = str(exc)
                return False
        self.close()
        if not self._open():
            return False
        try:
            self._cmd(f'play {self.alias}')
            self._playing = True
            self._paused = False
            return True
        except Exception as exc:
            self.last_error = str(exc)
            self.close()
            return False

    def is_finished(self) -> bool:
        """True, когда трек доиграл до конца."""
        if not self._playing:
            return False
        if sys.platform != 'win32':
            if self._qt_player is None:
                self._playing = False
                return True
            try:
                from PySide6.QtMultimedia import QMediaPlayer
                status = self._qt_player.mediaStatus()
                if status in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
                    self._playing = False
                    return True
            except Exception:
                self._playing = False
                return True
            return False
        try:
            mode = self._cmd(f'status {self.alias} mode').strip().lower()
        except Exception:
            return True
        if mode in ('stopped', 'not ready'):
            self._playing = False
            return True
        return False
