"""Значки рабочего стола Windows: чтение позиций и имён, перемещение и возврат."""
from __future__ import annotations

import ctypes
import os
import struct
from ctypes import wintypes
from dataclasses import dataclass


@dataclass
class DesktopIconInfo:
    index: int
    name: str
    raw_x: int
    raw_y: int
    width: int
    height: int
    screen_x: int
    screen_y: int


class _LVITEMW(ctypes.Structure):
    _fields_ = [
        ('mask', wintypes.UINT), ('iItem', ctypes.c_int), ('iSubItem', ctypes.c_int),
        ('state', wintypes.UINT), ('stateMask', wintypes.UINT), ('pszText', ctypes.c_void_p),
        ('cchTextMax', ctypes.c_int), ('iImage', ctypes.c_int), ('lParam', ctypes.c_ssize_t),
        ('iIndent', ctypes.c_int), ('iGroupId', ctypes.c_int), ('cColumns', wintypes.UINT),
        ('puColumns', ctypes.c_void_p), ('piColFmt', ctypes.c_void_p), ('iGroup', ctypes.c_int),
    ]


LVM_GETITEMCOUNT = 0x1004
LVM_GETITEMRECT = 0x100E
LVM_SETITEMPOSITION = 0x100F
LVM_GETITEMPOSITION = 0x1010
LVM_GETITEMTEXTW = 0x1073
LVM_SETEXTENDEDLISTVIEWSTYLE = 0x1036
LVM_GETEXTENDEDLISTVIEWSTYLE = 0x1037
LVS_EX_SNAPTOGRID = 0x00080000

# Список значков рабочего стола ищем один раз и переиспользуем, пока окно живо.
# При перетаскивании значков это сотни миллисекунд экономии на каждом кадре.
_LV_CACHE: tuple[int, int] | None = None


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


def _cached_desktop_listview() -> tuple[int, int] | tuple[None, None]:
    """Кэшированный хендл списка значков; при перезапуске проводника найдёт заново."""
    global _LV_CACHE
    if _LV_CACHE is not None:
        lv, pid = _LV_CACHE
        try:
            if ctypes.windll.user32.IsWindow(lv):
                return lv, pid
        except Exception:
            pass
        _LV_CACHE = None
    lv, pid = _find_desktop_listview()
    if lv and pid:
        _LV_CACHE = (int(lv), int(pid))
        return _LV_CACHE
    return lv, pid


def set_desktop_icon_snap(enabled: bool) -> bool:
    """Включить/снять привязку ярлыков к сетке рабочего стола на время переноса.

    Проводник по умолчанию включает LVS_EX_SNAPTOGRID: тогда LVM_SETITEMPOSITION
    округляет позицию до клетки, и значок «прыгает блоками». Пока котик тащит
    ярлык, привязку снимаем, а после переноса возвращаем как было.
    """
    if os.name != 'nt':
        return False
    user32 = _user32_args()
    lv, _pid = _cached_desktop_listview()
    if not lv:
        return False
    old = int(user32.SendMessageW(lv, LVM_GETEXTENDEDLISTVIEWSTYLE, 0, 0)) & 0xFFFFFFFF
    new = (old | LVS_EX_SNAPTOGRID) if enabled else (old & ~LVS_EX_SNAPTOGRID)
    if new == old:
        return True
    user32.SendMessageW(lv, LVM_SETEXTENDEDLISTVIEWSTYLE, LVS_EX_SNAPTOGRID, new)
    now = int(user32.SendMessageW(lv, LVM_GETEXTENDEDLISTVIEWSTYLE, 0, 0)) & 0xFFFFFFFF
    return bool(now & LVS_EX_SNAPTOGRID) == bool(enabled)


def desktop_icon_snap_enabled() -> bool | None:
    if os.name != 'nt':
        return None
    user32 = _user32_args()
    lv, _pid = _cached_desktop_listview()
    if not lv:
        return None
    style = int(user32.SendMessageW(lv, LVM_GETEXTENDEDLISTVIEWSTYLE, 0, 0)) & 0xFFFFFFFF
    return bool(style & LVS_EX_SNAPTOGRID)


def _kernel32_args():
    kernel32 = ctypes.windll.kernel32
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
    return kernel32


def _user32_args():
    user32 = ctypes.windll.user32
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    return user32


def _read_icon_position(lv, handle, remote, index: int) -> tuple[int, int]:
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.SendMessageW(lv, LVM_GETITEMPOSITION, int(index), int(remote))
    raw = ctypes.create_string_buffer(8)
    read = ctypes.c_size_t(0)
    if not kernel32.ReadProcessMemory(handle, ctypes.c_void_p(remote), raw, 8, ctypes.byref(read)):
        return (0, 0)
    return struct.unpack('ii', raw.raw)


def query_desktop_icons() -> list[DesktopIconInfo]:
    """Все значки рабочего стола: индекс, имя, позиция в списке и центр на экране."""
    if os.name != 'nt':
        return []
    user32 = _user32_args()
    kernel32 = _kernel32_args()
    lv, pid = _cached_desktop_listview()
    if not lv or not pid:
        return []
    PROCESS_VM = 0x0008 | 0x0010 | 0x0020 | 0x0400
    handle = kernel32.OpenProcess(PROCESS_VM, False, pid)
    if not handle:
        return []
    remote = kernel32.VirtualAllocEx(handle, None, 4096, 0x1000 | 0x2000, 0x04)
    if not remote:
        kernel32.CloseHandle(handle)
        return []
    try:
        count = int(user32.SendMessageW(lv, LVM_GETITEMCOUNT, 0, 0))
        count = max(0, min(count, 500))
        icons: list[DesktopIconInfo] = []
        for i in range(count):
            posx, posy = _read_icon_position(lv, handle, remote, i)
            rect_data = struct.pack('iiii', 0, 0, 0, 0)
            wrote = ctypes.c_size_t(0)
            kernel32.WriteProcessMemory(handle, ctypes.c_void_p(remote), rect_data, 16, ctypes.byref(wrote))
            ok = user32.SendMessageW(lv, LVM_GETITEMRECT, i, int(remote))
            width, height = 76, 48
            if ok:
                raw = ctypes.create_string_buffer(16)
                read = ctypes.c_size_t(0)
                if kernel32.ReadProcessMemory(handle, ctypes.c_void_p(remote), raw, 16, ctypes.byref(read)):
                    left, top, right, bottom = struct.unpack('iiii', raw.raw)
                    if right - left >= 24 and bottom - top >= 16:
                        width, height = right - left, bottom - top
            # Имя значка через LVM_GETITEMTEXTW: LVITEMW лежит в remote, текст — сразу за ним.
            text_ptr = remote + ctypes.sizeof(_LVITEMW)
            item = _LVITEMW()
            item.iItem = i
            item.iSubItem = 0
            item.pszText = text_ptr
            item.cchTextMax = 1024
            kernel32.WriteProcessMemory(handle, ctypes.c_void_p(remote), ctypes.byref(item), ctypes.sizeof(item), ctypes.byref(wrote))
            n = int(user32.SendMessageW(lv, LVM_GETITEMTEXTW, i, int(remote)))
            name = ''
            if n > 0:
                buf = ctypes.create_string_buffer(2048)
                read = ctypes.c_size_t(0)
                if kernel32.ReadProcessMemory(handle, ctypes.c_void_p(text_ptr), buf, 2048, ctypes.byref(read)):
                    name = buf.raw.decode('utf-16le', 'replace').split('\x00')[0]
            pt = wintypes.POINT(int(posx + width / 2), int(posy + height / 2))
            user32.ClientToScreen(lv, ctypes.byref(pt))
            if -5000 < pt.x < 20000 and -5000 < pt.y < 20000:
                icons.append(DesktopIconInfo(i, name, int(posx), int(posy), int(width), int(height), int(pt.x), int(pt.y)))
        return icons
    except Exception:
        return []
    finally:
        kernel32.VirtualFreeEx(handle, ctypes.c_void_p(remote), 0, 0x8000)
        kernel32.CloseHandle(handle)


def query_desktop_icon_anchors() -> list[tuple[int, int]]:
    """Совместимый вариант: только центры значков в физических координатах экрана."""
    return [(i.screen_x, i.screen_y) for i in query_desktop_icons()]


def get_desktop_icon_position(index: int) -> tuple[int, int] | None:
    """Текущая позиция значка в координатах списка (для синхронизации после прыжка по сетке)."""
    if os.name != 'nt':
        return None
    user32 = _user32_args()
    kernel32 = _kernel32_args()
    lv, pid = _cached_desktop_listview()
    if not lv or not pid:
        return None
    handle = kernel32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid)
    if not handle:
        return None
    remote = kernel32.VirtualAllocEx(handle, None, 8, 0x1000 | 0x2000, 0x04)
    if not remote:
        kernel32.CloseHandle(handle)
        return None
    try:
        return _read_icon_position(lv, handle, remote, index)
    finally:
        kernel32.VirtualFreeEx(handle, ctypes.c_void_p(remote), 0, 0x8000)
        kernel32.CloseHandle(handle)


def set_desktop_icon_position(index: int, raw_x: int, raw_y: int) -> tuple[int, int] | None:
    """Передвигает значок и возвращает фактическую позицию.

    Открытие процесса и буфер в памяти проводника переиспользуются для чтения
    результата — это вдвое меньше обращений к системе на каждый кадр переноса.
    """
    if os.name != 'nt':
        return None
    user32 = _user32_args()
    kernel32 = _kernel32_args()
    lv, pid = _cached_desktop_listview()
    if not lv or not pid:
        return None
    handle = kernel32.OpenProcess(0x0008 | 0x0010 | 0x0020 | 0x0400, False, pid)
    if not handle:
        return None
    remote = kernel32.VirtualAllocEx(handle, None, 8, 0x1000 | 0x2000, 0x04)
    if not remote:
        kernel32.CloseHandle(handle)
        return None
    try:
        lp = ((int(raw_y) & 0xFFFF) << 16) | (int(raw_x) & 0xFFFF)
        if not user32.SendMessageW(lv, LVM_SETITEMPOSITION, int(index), lp):
            return None
        return _read_icon_position(lv, handle, remote, int(index))
    finally:
        kernel32.VirtualFreeEx(handle, ctypes.c_void_p(remote), 0, 0x8000)
        kernel32.CloseHandle(handle)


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
