"""X11-помощник для Linux-оверлея: форма ввода и глобальный Esc."""
from __future__ import annotations

import ctypes
import ctypes.util

SHAPE_INPUT = 2
SHAPE_BOUNDING = 0
XK_ESCAPE = 0xFF1B


class _XRectangle(ctypes.Structure):
    _fields_ = [('x', ctypes.c_short), ('y', ctypes.c_short),
                ('width', ctypes.c_ushort), ('height', ctypes.c_ushort)]


class X11Overlay:
    """Пустая input-форма пропускает мышь сквозь окно, полная — возвращает клики.

    Работает только с Qt-платформой xcb (X11/XWayland). Под чистой Wayland
    функция недоступна: там оверлей создаётся сразу click-through.
    """

    def __init__(self, window_id: int):
        self._x11 = None
        self._xfixes = None
        self._display = None
        self._window = 0
        self._empty = 0
        self._full = 0
        self._current_key = None
        self._error = ''
        self._xwayland = False
        self._escape = 0
        self._error_handler = None
        try:
            x11_name = ctypes.util.find_library('X11') or 'libX11.so.6'
            xfixes_name = ctypes.util.find_library('Xfixes') or 'libXfixes.so.3'
            x11 = ctypes.CDLL(x11_name)
            xfixes = ctypes.CDLL(xfixes_name)
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            x11.XCloseDisplay.restype = ctypes.c_int
            x11.XFlush.argtypes = [ctypes.c_void_p]
            x11.XFlush.restype = ctypes.c_int
            x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            x11.XKeysymToKeycode.restype = ctypes.c_ubyte
            x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            x11.XQueryKeymap.restype = ctypes.c_int
            x11.XQueryExtension.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                           ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                           ctypes.POINTER(ctypes.c_int)]
            x11.XQueryExtension.restype = ctypes.c_int
            xfixes.XFixesCreateRegion.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
            xfixes.XFixesCreateRegion.restype = ctypes.c_ulong
            xfixes.XFixesCreateRegionFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
            xfixes.XFixesCreateRegionFromWindow.restype = ctypes.c_ulong
            xfixes.XFixesSetWindowShapeRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                                                          ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
            xfixes.XFixesSetWindowShapeRegion.restype = None
            xfixes.XFixesDestroyRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            xfixes.XFixesDestroyRegion.restype = None
            self._x11 = x11
            self._xfixes = xfixes
            self._display = x11.XOpenDisplay(None)
            if not self._display:
                raise OSError('XOpenDisplay вернул NULL')
            operation = ctypes.c_int()
            event = ctypes.c_int()
            error = ctypes.c_int()
            self._xwayland = bool(x11.XQueryExtension(self._display, b'XWAYLAND',
                                                       ctypes.byref(operation), ctypes.byref(event),
                                                       ctypes.byref(error)))
            # Ошибки Xlib не должны ронять приложение: форму меняем на уже показанном окне.
            handler_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
            self._error_handler = handler_type(lambda _display, _event: 0)
            x11.XSetErrorHandler.argtypes = [handler_type]
            x11.XSetErrorHandler.restype = ctypes.c_void_p
            x11.XSetErrorHandler(self._error_handler)
            self._empty = xfixes.XFixesCreateRegion(self._display, None, 0)
            self._escape = int(x11.XKeysymToKeycode(self._display, XK_ESCAPE))
            self.bind(window_id)
        except Exception as exc:
            self._error = str(exc)
            self._x11 = None
            self._xfixes = None
            self._display = None

    @property
    def available(self) -> bool:
        return bool(self._x11 and self._display and self._window and self._empty)

    @property
    def is_xwayland(self) -> bool:
        return bool(self._xwayland)

    @property
    def error(self) -> str:
        return self._error

    def bind(self, window_id: int) -> None:
        if not (self._x11 and self._display and self._empty):
            return
        window_id = int(window_id)
        if window_id == self._window:
            return
        if self._full:
            self._xfixes.XFixesDestroyRegion(self._display, self._full)
            self._full = 0
        self._window = window_id
        self._full = self._xfixes.XFixesCreateRegionFromWindow(self._display, self._window, SHAPE_BOUNDING)
        self._current_key = None
        self._x11.XFlush(self._display)

    def set_click_through(self, through: bool) -> None:
        if not self.available:
            return
        region = self._empty if through else self._full
        self._xfixes.XFixesSetWindowShapeRegion(self._display, self._window, SHAPE_INPUT, 0, 0, region)
        self._x11.XFlush(self._display)

    def set_input(self, full: bool, rects=()) -> None:
        """Задать input-форму: всё окно (full) или только перечисленные прямоугольники.

        Пустой список означает полную прозрачность для мыши. Форма применяется
        только когда она изменилась — котики двигаются каждый кадр, а лишние
        X-запросы на 60 fps не нужны.
        """
        if not self.available:
            return
        rects = tuple((int(x), int(y), int(w), int(h)) for x, y, w, h in rects)
        key = (bool(full), rects)
        if key == self._current_key:
            return
        temporary = None
        if full:
            region = self._full
        elif rects:
            array = (_XRectangle * len(rects))()
            for index, (x, y, width, height) in enumerate(rects):
                array[index].x = x
                array[index].y = y
                array[index].width = max(0, width)
                array[index].height = max(0, height)
            region = self._xfixes.XFixesCreateRegion(self._display, array, len(rects))
            temporary = region
        else:
            region = self._empty
        self._xfixes.XFixesSetWindowShapeRegion(self._display, self._window, SHAPE_INPUT, 0, 0, region)
        self._x11.XFlush(self._display)
        if temporary:
            self._xfixes.XFixesDestroyRegion(self._display, temporary)
        self._current_key = key

    def escape_down(self) -> bool:
        if not self.available or not self._escape:
            return False
        keymap = (ctypes.c_ubyte * 32)()
        self._x11.XQueryKeymap(self._display, ctypes.cast(keymap, ctypes.c_void_p))
        keycode = self._escape
        return bool(keymap[keycode >> 3] & (1 << (keycode & 7)))

    def close(self) -> None:
        if not self._x11 or not self._display:
            return
        try:
            if self._empty:
                self._xfixes.XFixesDestroyRegion(self._display, self._empty)
            if self._full:
                self._xfixes.XFixesDestroyRegion(self._display, self._full)
            self._empty = 0
            self._full = 0
            self._current_key = None
            self._x11.XCloseDisplay(self._display)
        except Exception:
            pass
        self._display = None
        self._window = 0
        self._xwayland = False


__all__ = ['X11Overlay']
