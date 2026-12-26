"""Находим настоящие значки рабочего стола Windows, чтобы котики спали именно на них."""
from __future__ import annotations

import ctypes
import os
import struct
from ctypes import wintypes


def _find_desktop_listview() -> tuple[int, int] | tuple[None, None]:
    if os.name != 'nt':
        return None, None
    user32 = ctypes.windll.user32
    windows: list[int] = []
    progman = user32.FindWindowW('Progman', None)
    if progman:
        windows.append(progman)
    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def enum_proc(hwnd, _lparam):
        buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, buf, 64)
        if buf.value == 'WorkerW':
            windows.append(hwnd)
        return True

    callback = enum_proc_type(enum_proc)
    user32.EnumWindows(callback, 0)
    for top in windows:
        defview = user32.FindWindowExW(top, None, 'SHELLDLL_DefView', None)
        if defview:
            lv = user32.FindWindowExW(defview, None, 'SysListView32', None)
            if lv:
                pid = wintypes.DWORD(0)
                user32.GetWindowThreadProcessId(lv, ctypes.byref(pid))
                return int(lv), int(pid.value)
    return None, None


def query_desktop_icon_anchors() -> list[tuple[int, int]]:
    """Возвращает центры значков в физических координатах экрана (Windows)."""
    if os.name != 'nt':
        return []
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    lv, pid = _find_desktop_listview()
    if not lv or not pid:
        return []
    PROCESS_VM = 0x0008 | 0x0010 | 0x0020 | 0x0400
    MEM = 0x1000 | 0x2000
    PAGE_READWRITE = 0x04
    try:
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.VirtualAllocEx.restype = ctypes.c_void_p
        kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
        kernel32.VirtualFreeEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
        kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                               ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                                ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(PROCESS_VM, False, pid)
        if not handle:
            return []
        remote = kernel32.VirtualAllocEx(handle, None, 64, MEM, PAGE_READWRITE)
        if not remote:
            kernel32.CloseHandle(handle)
            return []
        count = int(user32.SendMessageW(lv, 0x1004, 0, 0))  # LVM_GETITEMCOUNT
        count = max(0, min(count, 500))
        anchors: list[tuple[int, int]] = []
        positions: list[tuple[int, int]] = []
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        for i in range(count):
            # LVM_GETITEMPOSITION = 0x1010
            user32.SendMessageW(lv, 0x1010, i, int(remote))
            raw = ctypes.create_string_buffer(8)
            read = ctypes.c_size_t(0)
            if not kernel32.ReadProcessMemory(handle, ctypes.c_void_p(remote), raw, 8, ctypes.byref(read)):
                continue
            x, y = struct.unpack('ii', raw.raw)
            positions.append((x, y))
        for i, (posx, posy) in enumerate(positions):
            # Размер области значка из LVM_GETITEMRECT (LVIR_BOUNDS = 0)
            rect_data = struct.pack('iiii', 0, 0, 0, 0)
            wrote = ctypes.c_size_t(0)
            kernel32.WriteProcessMemory(handle, ctypes.c_void_p(remote), rect_data, 16, ctypes.byref(wrote))
            ok = user32.SendMessageW(lv, 0x100E, i, int(remote))  # LVM_GETITEMRECT
            width, height = 76, 48
            if ok:
                raw = ctypes.create_string_buffer(16)
                read = ctypes.c_size_t(0)
                if kernel32.ReadProcessMemory(handle, ctypes.c_void_p(remote), raw, 16, ctypes.byref(read)):
                    left, top, right, bottom = struct.unpack('iiii', raw.raw)
                    if right - left >= 24 and bottom - top >= 16:
                        width, height = right - left, bottom - top
            pt = wintypes.POINT(int(posx + width / 2), int(posy + height / 2))
            user32.ClientToScreen(lv, ctypes.byref(pt))
            anchors.append((int(pt.x), int(pt.y)))
        kernel32.VirtualFreeEx(handle, ctypes.c_void_p(remote), 0, 0x8000)
        kernel32.CloseHandle(handle)
        # убираем дубли и явный мусор
        unique: list[tuple[int, int]] = []
        for p in anchors:
            if -5000 < p[0] < 20000 and -5000 < p[1] < 20000 and p not in unique:
                unique.append(p)
        return unique
    except Exception:
        return []


def fallback_icon_anchors(width: float, height: float) -> list[tuple[float, float]]:
    """Сетка на случай, если проводник недоступен: всё равно есть где поспать."""
    result: list[tuple[float, float]] = []
    for col in range(3):
        for row in range(5):
            x = 94.0 + col * 96.0
            y = 150.0 + row * 104.0
            if x < width - 80 and y < height - 150:
                result.append((x, y))
    return result
