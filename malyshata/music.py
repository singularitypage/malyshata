"""Фоновая музыка через Windows MCI (MP3, плавный повтор, средняя громкость)."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path


class MusicError(OSError):
    pass


class MusicPlayer:
    """Один MP3-плейлист на процесс: включить, выключить (пауза) и закрыть при выходе."""
    VOLUME = 500  # 500 из 1000 — средняя громкость

    def __init__(self, path: str | Path):
        self.path = str(path)
        self.alias = f'malyshata_bgm_{os.getpid()}'
        self._opened = False
        self._paused = False
        self._playing = False
        self.last_error = ''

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
            self._cmd(f'setaudio {self.alias} volume to {self.VOLUME}')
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

    def play(self) -> bool:
        if self._playing:
            return True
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
        if not self._opened:
            return
        self._safe('stop ' + self.alias)
        self._safe('close ' + self.alias)
        self._opened = False
        self._paused = False
        self._playing = False


class OneShotMusicPlayer(MusicPlayer):
    """MP3, который играет один раз без повтора; обычная (полная) громкость MCI."""

    VOLUME = 1000

    def __init__(self, path: str | Path):
        super().__init__(path)
        self.alias = f'malyshata_oneshot_{os.getpid()}'

    def play_once(self) -> bool:
        """Начать трек с начала. Повтор (repeat) не используется."""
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
        """True, когда трек доиграл до конца (MCI сообщает stopped/not ready)."""
        if not self._playing:
            return False
        try:
            mode = self._cmd(f'status {self.alias} mode').strip().lower()
        except Exception:
            return True
        if mode in ('stopped', 'not ready'):
            self._playing = False
            return True
        return False
