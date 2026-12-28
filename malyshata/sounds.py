"""Короткие звуки малышат: мурлыканье, мяу и мягкое топанье лапками."""
from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path


class CatSounds:
    """Windows MCI-плеер для нескольких коротких звуков одновременно."""

    # ключ: (файл, MCI-тип, громкость 0..1000; 0 — громкость уже в WAV)
    SPEC = {"purr": ("purr.mp3", "mpegvideo", 380),
            "meow": ("meow.mp3", "mpegvideo", 310),
            "step": ("step_grass.wav", "waveaudio", 0)}
    # В step_grass.wav подряд лежат 16 настоящих шагов по траве. Каждый шаг —
    # отрезок 200 мс; громкость уже в WAV (пик около −54 dBFS).
    STEP_SLICE_MS = 200
    STEP_SLICES = 16
    # Не даём одному и тому же звуку захлёбываться от слишком частых вызовов.
    MIN_GAP = {"purr": 0.45, "meow": 0.30, "step": 0.20}

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.enabled = True
        self.last_error = ""
        self._aliases: dict[str, str] = {}
        self._failed: set[str] = set()
        self._last_played: dict[str, float] = {}
        self._step_slice = 0
        self._winmm = None
        if sys.platform == "win32":
            try:
                self._winmm = ctypes.windll.winmm
                self._winmm.mciSendStringW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p,
                                                         ctypes.c_uint, ctypes.c_void_p]
                self._winmm.mciSendStringW.restype = ctypes.c_uint
            except Exception as exc:
                self._winmm = None
                self.last_error = str(exc)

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
        filename, mci_type, volume = self.SPEC[key]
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
        if volume:
            self._send(f"setaudio {alias} volume to {int(volume)}")
        if mci_type == 'waveaudio':
            self._send(f"set {alias} time format milliseconds")
        self._aliases[key] = alias
        return alias

    def preload(self) -> None:
        if not self.enabled:
            return
        for key in self.SPEC:
            self._alias(key)

    def play(self, key: str) -> bool:
        if not self.enabled or key not in self.SPEC:
            return False
        now = time.monotonic()
        if now - self._last_played.get(key, -99.0) < self.MIN_GAP[key]:
            return False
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
            for alias in list(self._aliases.values()):
                self._send(f"stop {alias}")

    def close(self) -> None:
        for alias in list(self._aliases.values()):
            self._send(f"stop {alias}")
            self._send(f"close {alias}")
        self._aliases.clear()


__all__ = ["CatSounds"]
