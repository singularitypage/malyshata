"""Короткие звуки малышат: Windows MCI и QtMultimedia в Linux."""
from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path


class CatSounds:
    """Несколько коротких звуков одновременно: MCI или Qt-плееры."""

    # ключ: (файл, MCI-тип, базовая громкость 0..1000)
    SPEC = {"purr": ("purr.mp3", "mpegvideo", 380),
            "meow": ("meow.mp3", "mpegvideo", 310),
            # WAV шагов записан с запасом ×2, а базовая громкость 0.5 возвращает
            # привычный уровень; запас нужен, чтобы ползунок мог прибавить громкость.
            "step": ("step_grass.wav", "waveaudio", 500)}
    MAX_VOLUME_PERCENT = 200
    # В step_grass.wav подряд лежат 16 настоящих шагов по траве. Каждый шаг —
    # отрезок 200 мс; громкость уже в WAV (пик около −54 dBFS).
    STEP_SLICE_MS = 200
    STEP_SLICES = 16
    # Не даём одному и тому же звуку захлёбываться от слишком частых вызовов.
    MIN_GAP = {"purr": 0.45, "meow": 0.30, "step": 0.20}

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.enabled = True
        self._volumes = {key: 100 for key in self.SPEC}
        self.last_error = ""
        self._aliases: dict[str, str] = {}
        self._failed: set[str] = set()
        self._last_played: dict[str, float] = {}
        self._step_slice = 0
        self._winmm = None
        self._qt = sys.platform != 'win32'
        self._qt_players: dict[str, object] = {}
        self._qt_outputs: dict[str, object] = {}
        self._step_token = 0
        if self._qt:
            self._init_qt()
        else:
            try:
                self._winmm = ctypes.windll.winmm
                self._winmm.mciSendStringW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p,
                                                         ctypes.c_uint, ctypes.c_void_p]
                self._winmm.mciSendStringW.restype = ctypes.c_uint
            except Exception as exc:
                self._winmm = None
                self.last_error = str(exc)

    # ------------------------------------------------------------------ Qt (Linux)
    def _init_qt(self) -> None:
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except Exception as exc:
            self._qt = False
            self.last_error = f'QtMultimedia недоступно: {exc}'
            return
        for key, (filename, _mci_type, volume) in self.SPEC.items():
            path = self.directory / filename
            if not path.is_file():
                self._failed.add(key)
                self.last_error = f"Нет файла {filename}"
                continue
            try:
                player = QMediaPlayer()
                audio = QAudioOutput()
                audio.setVolume(self._effective_volume(key))
                player.setAudioOutput(audio)
                player.setLoops(QMediaPlayer.Loops.Once)
                player.setSource(QUrl.fromLocalFile(str(path.resolve())))
                self._qt_players[key] = player
                self._qt_outputs[key] = audio
            except Exception as exc:
                self._failed.add(key)
                self.last_error = str(exc)

    # ------------------------------------------------------------------ Windows MCI
    def _send(self, command: str) -> tuple[int, str]:
        if self._winmm is None:
            return 1, "MCI недоступно"
        buf = ctypes.create_unicode_buffer(512)
        try:
            rc = int(self._winmm.mciSendStringW(command, buf, 511, None))
        except Exception as exc:
            return 2, str(exc)
        if rc:
            self.last_error = buf.value or f"MCI error {rc}"
        return rc, buf.value

    def _alias(self, key: str) -> str | None:
        if key in self._aliases:
            return self._aliases[key]
        if key in self._failed or self._winmm is None:
            return None
        filename, mci_type, _volume = self.SPEC[key]
        path = (self.directory / filename).resolve()
        if not path.is_file():
            self._failed.add(key)
            self.last_error = f"Нет файла {filename}"
            return None
        alias = f"malyshata_sfx_{os.getpid()}_{key}"
        rc, text = self._send(f'open "{path}" type {mci_type} alias {alias}')
        if rc:
            self._failed.add(key)
            return None
        self._send(f"setaudio {alias} volume to {int(round(self._effective_volume(key) * 1000))}")
        if mci_type == 'waveaudio':
            self._send(f"set {alias} time format milliseconds")
        self._aliases[key] = alias
        return alias

    # ------------------------------------------------------------------ общий API
    def _effective_volume(self, key: str) -> float:
        base = max(0.0, min(1.0, self.SPEC[key][2] / 1000.0))
        percent = max(0, min(self.MAX_VOLUME_PERCENT, int(self._volumes.get(key, 100))))
        return max(0.0, min(1.0, base * percent / 100.0))

    def set_volume(self, key: str, percent: int) -> None:
        """Громкость конкретного звука в процентах от обычной (0…200)."""
        if key not in self.SPEC:
            return
        try:
            percent = int(percent)
        except (TypeError, ValueError):
            return
        self._volumes[key] = max(0, min(self.MAX_VOLUME_PERCENT, percent))
        if self._qt:
            audio = self._qt_outputs.get(key)
            if audio is not None:
                try:
                    audio.setVolume(self._effective_volume(key))
                except Exception as exc:
                    self.last_error = str(exc)
        else:
            alias = self._aliases.get(key)
            if alias is not None:
                self._send(f"setaudio {alias} volume to {int(round(self._effective_volume(key) * 1000))}")

    def volume(self, key: str) -> int:
        return int(self._volumes.get(key, 100))

    def preload(self) -> None:
        if not self.enabled:
            return
        if self._qt:
            return  # Qt-плееры уже загружены в __init__, остальной звук догрузится сам
        for key in self.SPEC:
            self._alias(key)

    def _stop_step_slice(self, token: int) -> None:
        if token != self._step_token:
            return
        player = self._qt_players.get('step')
        if player is not None:
            try:
                player.stop()
            except Exception:
                pass

    def play(self, key: str) -> bool:
        if not self.enabled or key not in self.SPEC:
            return False
        now = time.monotonic()
        if now - self._last_played.get(key, -99.0) < self.MIN_GAP[key]:
            return False
        if self._qt:
            player = self._qt_players.get(key)
            if player is None:
                return False
            try:
                player.stop()
                if key == 'step':
                    index = self._step_slice % self.STEP_SLICES
                    player.setPosition(index * self.STEP_SLICE_MS)
                    self._step_slice = (index + 1) % self.STEP_SLICES
                    self._step_token += 1
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(self.STEP_SLICE_MS - 10,
                                      lambda token=self._step_token: self._stop_step_slice(token))
                else:
                    player.setPosition(0)
                player.play()
            except Exception as exc:
                self.last_error = str(exc)
                return False
            self._last_played[key] = now
            return True
        alias = self._alias(key)
        if alias is None:
            return False
        self._send(f"stop {alias}")
        if key == 'step':
            index = self._step_slice % self.STEP_SLICES
            start = index * self.STEP_SLICE_MS
            rc, _ = self._send(f"play {alias} from {start} to {start + self.STEP_SLICE_MS}")
            if rc:
                return False
            self._step_slice = (index + 1) % self.STEP_SLICES
        else:
            rc, _ = self._send(f"play {alias} from 0")
            if rc:
                return False
        self._last_played[key] = now
        return True

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self.enabled:
            return
        self.enabled = enabled
        if not enabled:
            if self._qt:
                for player in self._qt_players.values():
                    try:
                        player.stop()
                    except Exception:
                        pass
            else:
                for alias in list(self._aliases.values()):
                    self._send(f"stop {alias}")

    def close(self) -> None:
        if self._qt:
            for player in self._qt_players.values():
                try:
                    player.stop()
                except Exception:
                    pass
            self._qt_players.clear()
            self._qt_outputs.clear()
            return
        for alias in list(self._aliases.values()):
            self._send(f"stop {alias}")
            self._send(f"close {alias}")
        self._aliases.clear()


__all__ = ["CatSounds"]
