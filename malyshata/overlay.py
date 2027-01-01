from __future__ import annotations

import ctypes
import math
import sys
import time
import traceback
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen,
                           QPixmap, QRegion)
from PySide6.QtWidgets import QWidget

from .bed_art import paint_bed
from .bowl_art import bowl_plus_hit, paint_bowl, paint_bowl_plus
from .card_art import card_contains, close_button_hit, paint_card
from .pixel_art import _ART as PIXEL_ART, draw_pixel_cat, paint_pixel_zzz, pixel_cat_rope_tip
from .effects_art import particle_bounds, paint_particles, paint_toast
from .fishing_art import paint_fishing
from .moments import moment_index_for_quote
from .theme import INK, draw_heart, draw_soft_shadow, draw_sparkle, font, handwritten
from .tv_art import tv_frame_name
from .ui_icons import paint_ui_icon
from .world import BLANKET_COST, TV_BED_COST, cat_hit_shape
from .x11_overlay import X11Overlay

# Удержание ЛКМ дольше этого времени (или сдвиг мыши) начинает перетаскивание.
DRAG_HOLD_SECONDS = 0.14
DRAG_START_DISTANCE = 6.0


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


if sys.platform == 'win32':
    _user32 = ctypes.windll.user32
    _LONG_PTR = ctypes.c_ssize_t
    _user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _user32.GetWindowLongPtrW.restype = _LONG_PTR
    _user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, _LONG_PTR]
    _user32.SetWindowLongPtrW.restype = _LONG_PTR
    _user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _user32.SetWindowPos.restype = ctypes.c_bool
    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short
else:
    _user32 = None

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
VK_ESCAPE = 0x1B


class Overlay(QWidget):
    mode_changed = Signal(object)  # 'food' | 'water' | 'rod' | None
    placed_bowl = Signal(object)

    def __init__(self, world, photo_cover: QPixmap | None, origin: QPoint, size):
        window_flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                        Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                        Qt.WindowType.NoDropShadowWindowHint)
        # Под чистым Wayland нельзя менять input-форму на лету. Делаем оверлей
        # прозрачным для мыши навсегда, чтобы он не перекрывал рабочий стол.
        wayland = QGuiApplication.platformName() == 'wayland'
        if wayland:
            window_flags |= Qt.WindowType.WindowTransparentForInput
        super().__init__(None, window_flags)
        self._wayland = wayland
        self.world = world
        if isinstance(photo_cover, (list, tuple)):
            self.photo_covers = list(photo_cover)
            self.photo_cover = next((p for p in self.photo_covers if p is not None and not p.isNull()), None)
        elif photo_cover is not None and hasattr(photo_cover, '__len__') and hasattr(photo_cover, '__getitem__'):
            # Ленивая галерея: QPixmap читается только при показе открытки.
            self.photo_covers = photo_cover
            self.photo_cover = None
        else:
            self.photo_cover = photo_cover
            self.photo_covers = None
        self.origin = QPoint(origin)
        self.setWindowTitle('Малышата')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.setGeometry(int(origin.x()), int(origin.y()), int(size.width()), int(size.height()))

        self.placement: str | None = None
        self._pointer = QPointF(-1000, -1000)
        self._hover_cat_id: int | None = None
        self._hover_bowl_id: int | None = None
        self._hover_close = False
        self._cursor_kind = 'arrow'
        self._click_through: bool | None = None
        self._hwnd: int | None = None
        self._x11: X11Overlay | None = None
        self._esc_down = False
        self._last_frame = None
        self.sprites = PIXEL_ART
        self._frame_ms: float = 16.7
        self._prev_dirty = QRegion()
        # Сигнатуры и прямоугольники объектов с прошлого кадра — умная перерисовка.
        self._dirty_signatures: dict[tuple[str, int], tuple] = {}
        self._dirty_rects: dict[tuple[str, int], QRectF] = {}
        self._interval_ms: int = 33
        self._applied_interval: int = 15
        # Нажатие-кандидат (клик или удержание) и активное перетаскивание.
        self._press_candidate: dict | None = None
        self._drag_kind: str | None = None
        self._drag_id: int | None = None
        self._hover_plus_bowl_id: int | None = None
        self._hover_tv_id: int | None = None
        self._hover_bed_id: int | None = None
        self._hover_thief = False
        self._blanket_drag = False

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(15)
        self._timer.timeout.connect(self._tick)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    # ------------------------------------------------------------------ показ/скрытие и таймер
    def _reset_dirty_tracking(self) -> None:
        """Забыть сигнатуры и старые прямоугольники: следующая отрисовка будет полной."""
        self._prev_dirty = QRegion()
        self._dirty_signatures.clear()
        self._dirty_rects.clear()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._hwnd = int(self.winId())
        if not self._wayland and sys.platform.startswith('linux') and QGuiApplication.platformName() == 'xcb':
            if self._x11 is None:
                self._x11 = X11Overlay(self._hwnd)
            else:
                self._x11.bind(self._hwnd)
        self._click_through = None
        self._set_click_through(self._should_pass_through())
        self._last_frame = None
        self._reset_dirty_tracking()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def hideEvent(self, event) -> None:
        # Если окно спрятали посреди удержания, аккуратно завершаем жест.
        if self._press_candidate is not None or self._drag_kind is not None:
            self._finish_pointer_action(cancelled=True)
        self._blanket_drag = False
        self._timer.stop()
        super().hideEvent(event)

    def _tick(self) -> None:
        if not self.isVisible():
            return
        now = time.perf_counter()
        if self._last_frame is None:
            dt = 1.0 / 60.0
        else:
            dt = min(0.05, max(0.001, now - self._last_frame))
        self._last_frame = now
        self._frame_ms = self._frame_ms * 0.92 + dt * 1000.0 * 0.08

        gp = QCursor.pos()
        local = self.mapFromGlobal(gp)
        self._pointer = QPointF(local)
        self._maybe_begin_drag()
        try:
            self.world.update(dt, self._pointer)
        except Exception:
            # Ошибка в одном кадре не должна навсегда замораживать оверлей.
            traceback.print_exc()
        self._poll_escape()
        self._update_hover(self._pointer)
        want_through = self._should_pass_through()
        self._set_click_through(want_through)
        self._set_adaptive_interval()
        self._update_dirty()

    def _set_adaptive_interval(self) -> None:
        """30 fps в покое и до 60 fps, когда котики играют или пользователь активен."""
        w = self.world
        if (self.placement is not None or self._press_candidate is not None
                or self._drag_kind is not None or self._blanket_drag):
            ms = 15
        elif w.dragged_cat_id is not None or w.hold_bowl_id is not None or w.hold_tv_id is not None:
            ms = 15
        elif w.fishing:
            ms = 20
        elif w.t - w.last_cursor_move < 0.55 and w.cursor_speed > 70.0:
            ms = 20
        elif (w.card is not None and (w.card.phase in ('fetch', 'straining', 'pulling', 'returning', 'closing') or
              (w.card.phase == 'settled' and w.t - w.card.settle_t < 1.2))):
            ms = 20
        else:
            active = False
            for c in w.cats:
                if c.mode in ('wake', 'flee', 'chase_cursor', 'chase_toy', 'fetch_card', 'pull_card',
                              'to_food', 'to_water', 'eat', 'drink', 'landing', 'leave', 'to_tv',
                              'drag_icon', 'return_icon') or c.pending == 'return_icon':
                    active = True
                    break
                if w.t < getattr(c, 'pet_until', -1.0) or w.t < getattr(c, 'groom_until', -1.0):
                    active = True
                    break
            if active or w.particles or (w.toast_text and w.t < w.toast_until):
                ms = 22
            else:
                ms = 33
        if getattr(w, 'power_saving', False):
            # Режим экономии: не чаще 30 кадров в секунду даже в активных сценах.
            ms = max(ms, 33)
        if ms != self._applied_interval:
            self._applied_interval = ms
            self._timer.setInterval(ms)

    def _dirty_region(self) -> QRegion:
        """Область перерисовки: только объекты, у которых изменилась картинка.

        Раньше каждый кадр перерисовывались все котики, миски и лежанки — при
        семи-десяти котиках это сотни тысяч пикселей даже в полной тишине.
        Теперь для каждого объекта хранится компактная сигнатура видимого
        состояния: позиция, кадр анимации, поворот, подсветка наведения. Если
        сигнатура не изменилась, объект не перерисовывается. Исчезнувшие
        объекты возвращаются в область по своему прошлому прямоугольнику.
        """
        w = self.world
        t = w.t
        rects: list[QRect] = []
        current_rects: dict[tuple[str, int], QRectF] = {}

        def add(rect: QRectF) -> None:
            r = rect.toAlignedRect().intersected(self.rect())
            if not r.isEmpty():
                rects.append(r)

        def union_boxes(boxes: list[QRectF]) -> QRectF:
            result = QRectF()
            for box in boxes:
                result = result.united(box)
            return result

        def changed(key: tuple[str, int], signature: tuple, boxes: list[QRectF]) -> None:
            current_rects[key] = union_boxes(boxes)
            if self._dirty_signatures.get(key) != signature:
                self._dirty_signatures[key] = signature
                for box in boxes:
                    add(box)

        for cat in w.cats:
            key = ('cat', cat.id)
            if cat.mode == 'watch_tv':
                # Зрителя и его сцену рисует ТВ-кровать; её сигнатура ниже
                # сама попросит перерисовать нужный прямоугольник.
                self._dirty_signatures.pop(key, None)
                continue
            s = cat.scale
            hop = cat.hop_offset
            boxes = []
            hover = self._hover_cat_id == cat.id
            if cat.mode == 'dragging':
                boxes.append(QRectF(cat.x - 210, cat.y - 360, 420, 390))
                sig = ('drag', round(cat.drag_anchor_x, 2), round(cat.drag_anchor_y, 2),
                       round(cat.drag_angle, 4), round(cat.drag_phase, 4), cat.facing,
                       round(cat.scale, 3), hover, bool(getattr(cat, 'blanket', False)))
            else:
                if cat.mode == 'belly':
                    # Широкий лежачий спрайт: ушки уходят почти на 155 px в сторону головы.
                    boxes.append(QRectF(cat.x - 170, cat.y - 220 + min(0.0, hop), 340, 270))
                elif cat.mode == 'sleep':
                    # Сонный спрайт компактнее; запас нужен под буквы Zzz и тень.
                    boxes.append(QRectF(cat.x - 100, cat.y - 195 + min(0.0, hop), 200, 235))
                else:
                    # Обычные позы укладываются в 250×240; раньше любой котик тянул за
                    # собой прямоугольник 340×270 и перерисовывал лишние 40% площади.
                    boxes.append(QRectF(cat.x - 125, cat.y - 195 + min(0.0, hop), 250, 240))
                # Во сне плавно плывут буквы Zzz; перерисовываем их 8 раз в секунду,
                # а не 30, покачивание спинки всё равно идёт по кадрам спрайта.
                zzz_bucket = int(t * 8) if cat.mode == 'sleep' else 0
                sig = (cat.mode, round(cat.x, 2), round(cat.y, 2), round(cat.hop_offset, 2),
                       cat.facing, round(cat.scale, 3), self.sprites.frame_name(cat, t),
                       zzz_bucket, hover,
                       bool(getattr(cat, 'blanket', False)),
                       cat.carrying_icon if cat.mode in ('drag_icon', 'return_icon') else None)
            if cat.carrying_icon is not None and 0 <= cat.carrying_icon < len(w.icon_anchors):
                # Верёвка тянется от лап котика к ярлыку — перерисовываем всю связку.
                ix, iy = w.icon_anchors[cat.carrying_icon]
                x0 = min(cat.x, ix) - 100.0
                x1 = max(cat.x, ix) + 100.0
                y0 = min(cat.y - 190.0, iy - 54.0)
                y1 = max(cat.y + 46.0, iy + 54.0)
                boxes.append(QRectF(x0, y0, x1 - x0, y1 - y0))
            changed(key, sig, boxes)

        for bowl in w.bowls:
            # Вода и еда колышутся, плюсик покачивается. Квантуем фазу, чтобы
            # не перерисовывать миску на каждом кадре без видимой разницы.
            sig = (round(bowl.x, 2), round(bowl.y, 2), round(bowl.amount, 3),
                   round(bowl.pop, 2), int(bowl.ripple_phase * 2.0), int(t * 6.0),
                   self._hover_plus_bowl_id == bowl.id, bowl.id == w.hold_bowl_id)
            changed(('bowl', bowl.id), sig, [QRectF(bowl.x - 76, bowl.y - 82, 152, 118)])

        for bed in w.beds:
            # Лежанка мягко «дышит»; 8 обновлений в секунду для этого достаточно.
            sig = (round(bed.x, 2), round(bed.y, 2), int(t * 8.0))
            changed(('bed', bed.id), sig, [QRectF(bed.x - 82, bed.y - 74, 164, 96)])

        for tv in w.tv_beds:
            watcher = self._cat_by_id(tv.watcher_id)
            if watcher is not None and watcher.mode != 'watch_tv':
                watcher = None
            frame = tv_frame_name(watcher, tv, t) if watcher is not None else ''
            hover_tv = watcher is not None and self._hover_cat_id == watcher.id
            sig = (round(tv.x, 2), round(tv.y, 2),
                   tv.watcher_id if watcher is not None else None, frame, hover_tv,
                   bool(getattr(watcher, "blanket", False)))
            changed(('tv', tv.id), sig, [QRectF(tv.x - 140, tv.y - 190, 280, 220)])

        # Объект исчез (миску убрали, котик ушёл гулять): возвращаем его прошлый
        # прямоугольник, иначе на прозрачном оверлее останется «призрак».
        for key, old_rect in self._dirty_rects.items():
            if key not in current_rects:
                add(old_rect)
        self._dirty_rects = current_rects

        # Короткоживущие и активные слои перерисовываем как раньше.
        for part in w.particles:
            add(particle_bounds(part))
        card = w.card
        if card is not None and card.phase not in ('fetch', 'straining'):
            add(card.rect().adjusted(-48, -48, 48, 48))
        if w.toast_text and w.t < w.toast_until:
            add(QRectF(0, 0, self.width(), 156))
        if w.fishing:
            c = w.cursor
            f = w.fish_pos
            a = w.fish_anchor
            min_x = min(c.x(), f.x(), a.x()) - 72
            max_x = max(c.x(), f.x(), a.x()) + 72
            min_y = min(c.y(), f.y(), a.y()) - 72
            max_y = max(c.y(), f.y(), a.y()) + 72
            add(QRectF(min_x, min_y, max_x - min_x, max_y - min_y))
        if self.placement is not None:
            p = self._pointer
            # Призрак ТВ-кровати/лежанки выше курсора, а плашка подсказки у края экрана
            # прижимается к другой стороне — перерисовываем обе области целиком.
            add(QRectF(p.x() - 120, p.y() - 175, 240, 210))
            add(self._placement_hint_rect().adjusted(-8, -8, 8, 8))
        if self._blanket_drag:
            p = self._pointer
            add(QRectF(p.x() - 64, p.y() - 64, 128, 128))
        if self.placement is None and self._tv_hint_text():
            add(self._tv_hint_rect().adjusted(-8, -8, 8, 8))
        reg = QRegion()
        for r in rects:
            reg = reg.united(r)
        return reg

    def _update_dirty(self) -> None:
        cur = self._dirty_region()
        combined = cur.united(self._prev_dirty)
        if not combined.isEmpty():
            self.update(combined)
        self._prev_dirty = cur

    # ------------------------------------------------------------------ Win32 click-through
    def _should_pass_through(self) -> bool:
        # Результаты уже посчитаны в _update_hover — не повторяем тяжёлые hit-тесты
        # (раньше каждый тик заново искал котиков, миски, ТВ и воров).
        if self.placement is not None:
            return False
        if self._blanket_drag:
            return False
        if self._press_candidate is not None or self._drag_kind is not None:
            return False
        if (self._hover_close or self._hover_cat_id is not None or self._hover_bowl_id is not None
                or self._hover_plus_bowl_id is not None or self._hover_tv_id is not None
                or self._hover_bed_id is not None or self._hover_thief):
            return False
        card = self.world.card
        if card is not None and card_contains(card, self._pointer):
            return False
        return True

    def _linux_input_rects(self) -> list[tuple[int, int, int, int]]:
        """Области оверлея, которые должны ловить мышь на Linux/X11.

        На XWayland глобальная позиция курсора может не обновляться, пока курсор
        не над X-окном. Поэтому нельзя ждать наведения, чтобы включить клики:
        форма ввода всегда содержит котиков, миски, лежанки, ТВ-кровати и открытку.
        Остальная площадь окна остаётся прозрачной для мыши.
        """
        rects: list[tuple[int, int, int, int]] = []
        w, h = self.width(), self.height()

        def add(left: float, top: float, right: float, bottom: float) -> None:
            x0 = max(0, math.floor(left))
            y0 = max(0, math.floor(top))
            x1 = min(w, math.ceil(right))
            y1 = min(h, math.ceil(bottom))
            if x1 > x0 and y1 > y0:
                rects.append((x0, y0, x1 - x0, y1 - y0))

        world = self.world
        for cat in world.cats:
            if cat.mode == 'away':
                continue
            cx, cy, rx, ry = cat_hit_shape(cat, world.tv_beds)
            add(cx - rx, cy - ry, cx + rx, cy + ry)
        for bowl in world.bowls:
            # Миска вместе с кнопкой «+» и плашкой цены.
            add(bowl.x - 55, bowl.y - 78, bowl.x + 65, bowl.y + 20)
        for bed in world.beds:
            add(bed.x - 72, bed.y - 76, bed.x + 72, bed.y + 16)
        for tv in world.tv_beds:
            add(tv.x - 150, tv.y - 200, tv.x + 150, tv.y + 24)
        card = world.card
        if card is not None and card.phase not in ('fetch', 'straining', 'returning'):
            add(card.x - 6, card.y - 6, card.x + card.w + 6, card.y + card.h + 6)
        return rects

    def _set_click_through(self, through: bool) -> None:
        through = bool(through)
        # На Linux/X11 форма зависит от положения котиков, а не только от наведения:
        # её нужно пересчитывать каждый кадр, поэтому старый ранний выход не годится.
        if self._click_through == through and self._x11 is None:
            return
        self._click_through = through
        if not self._hwnd:
            return
        if sys.platform == 'win32':
            try:
                style = int(_user32.GetWindowLongPtrW(self._hwnd, GWL_EXSTYLE))
                if through:
                    style |= WS_EX_TRANSPARENT
                else:
                    style &= ~WS_EX_TRANSPARENT
                style |= WS_EX_NOACTIVATE
                _user32.SetWindowLongPtrW(self._hwnd, GWL_EXSTYLE, style)
                # Смена WS_EX_TRANSPARENT должна сразу примениться к hit-testing: без
                # обновления рамки окно иногда продолжало пропускать клики сквозь себя.
                _user32.SetWindowPos(self._hwnd, None, 0, 0, 0, 0,
                                     0x0002 | 0x0001 | 0x0004 | 0x0010 | 0x0020)
            except Exception:
                pass
        elif self._x11 is not None:
            # Во время перетаскивания/установки предмета нужна вся площадь экрана,
            # иначе — только сами интерактивные объекты. Наведение курсора для
            # доставки клика больше не требуется.
            # На XWayland позиция курсора обновляется, только пока под ним есть
            # X-окно. Рыбка на удочке следует за курсором, поэтому на время
            # удочки окно должно принимать мышь по всей площади. На обычном X11
            # это не нужно: там курсор и так виден, а пустые места остаются
            # сквозными для кликов.
            fishing_capture = bool(self.world.fishing
                                   and getattr(self._x11, 'is_xwayland', False))
            full = (self.placement is not None or self._press_candidate is not None
                    or self._drag_kind is not None or fishing_capture or self._blanket_drag)
            self._x11.set_input(full, () if full else self._linux_input_rects())

    # ------------------------------------------------------------------ режимы
    def start_placement(self, kind: str) -> None:
        if kind not in ('food', 'water', 'treats', 'bed', 'tv', 'blanket'):
            return
        self._finish_pointer_action(cancelled=True)
        if self.world.fishing:
            self.world.set_fishing(False)
        self.placement = kind
        self._hover_cat_id = None
        self._hover_bowl_id = None
        self._hover_plus_bowl_id = None
        self._hover_tv_id = None
        self._hover_close = False
        self._set_cursor('cross')
        self._click_through = None
        self._set_click_through(False)
        self._reset_dirty_tracking()
        self._applied_interval = 15
        self._timer.setInterval(15)
        self.update()
        self.mode_changed.emit(kind)

    def toggle_fishing(self) -> bool:
        self.placement = None
        active = not bool(self.world.fishing)
        self.world.set_fishing(active)
        self._applied_interval = 20 if active else 30
        self._timer.setInterval(self._applied_interval)
        self.mode_changed.emit('rod' if active else None)
        return active

    def cancel_tool(self) -> None:
        changed = False
        if self.placement is not None:
            self.placement = None
            changed = True
        if self.world.fishing:
            self.world.set_fishing(False)
            changed = True
        if changed:
            self.mode_changed.emit(None)
            self._click_through = None
            self._reset_dirty_tracking()
            self.update()

    def cancel_placement_only(self) -> None:
        if self.placement is not None:
            self.placement = None
            self.mode_changed.emit('rod' if self.world.fishing else None)
            self._click_through = None
            self._reset_dirty_tracking()
            self.update()

    def set_blanket_drag(self, active: bool) -> None:
        """Показать/скрыть пледик, который тянут с панели на котика."""
        active = bool(active)
        if self._blanket_drag == active:
            return
        self._blanket_drag = active
        self._pointer = QPointF(self.mapFromGlobal(QCursor.pos()))
        self._click_through = None
        self._last_frame = None
        self._reset_dirty_tracking()
        self.update()

    def toggle_blanket_at(self, pos: QPointF, *, announce_miss: bool = False) -> str | None:
        """Накинуть или снять пледик на котике под точкой. Возвращает результат World."""
        w = self.world
        cat = w.cat_at(pos)
        if cat is None:
            if announce_miss:
                w.show_toast('Брось пледик на котика — он сразу укутается ♥', 2.6)
            return None
        result = w.toggle_blanket(cat)
        if result == 'applied':
            w.show_toast(f'Пледик накинут за {BLANKET_COST} малышариков. Теперь малышу тепло ♥', 3.2)
        elif result == 'removed':
            w.show_toast('Пледик снят ♥', 2.4)
        elif result == 'poor':
            w.show_toast(
                f'Пледик стоит {BLANKET_COST} малышариков — пока не хватает. '
                'Рыбачь удочкой: 2 малышарика в секунду за каждого котика ♥', 4.2)
        elif result == 'busy':
            w.show_toast('Такого котика сейчас нет дома — попробуй другого ♥', 2.4)
        self._reset_dirty_tracking()
        self.update()
        return result

    def drop_blanket(self, pos: QPointF) -> bool:
        """Отпустить пледик, который тащили с панели, в точке pos."""
        self.set_blanket_drag(False)
        result = self.toggle_blanket_at(pos, announce_miss=True)
        return result in ('applied', 'removed')

    def _poll_escape(self) -> None:
        if not (self.placement or self.world.fishing):
            self._esc_down = False
            return
        if sys.platform == 'win32':
            if _user32 is None:
                return
            down = bool(_user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)
        elif self._x11 is not None:
            down = self._x11.escape_down()
        else:
            self._esc_down = False
            return
        if down and not self._esc_down:
            self.cancel_tool()
        self._esc_down = down

    def _set_cursor(self, kind: str) -> None:
        if self._cursor_kind == kind:
            return
        self._cursor_kind = kind
        shapes = {
            'arrow': Qt.CursorShape.ArrowCursor,
            'hand': Qt.CursorShape.PointingHandCursor,
            'cross': Qt.CursorShape.CrossCursor,
            'grabbing': Qt.CursorShape.ClosedHandCursor,
        }
        self.setCursor(shapes.get(kind, Qt.CursorShape.ArrowCursor))

    # ------------------------------------------------------------------ наведение
    def _bowl_plus_at(self, p: QPointF):
        if self.world.hold_bowl_id is not None:
            return None
        for bowl in reversed(self.world.bowls):
            if bowl_plus_hit(bowl, p):
                return bowl
        return None

    def _update_hover(self, p: QPointF) -> None:
        card = self.world.card
        self._hover_bed_id = None
        self._hover_thief = False
        if self._blanket_drag:
            # Во время перетаскивания пледика подсвечиваем только призрак под курсором.
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._hover_close = False
            self._set_cursor('cross')
            return
        if self._drag_kind is not None:
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._hover_close = False
            if card is not None:
                card.hover_close = False
            self._set_cursor('grabbing')
            return
        if self._press_candidate is not None:
            # Пока держим ЛКМ, не переключаем курсор на стрелку — вот-вот начнётся drag.
            if card is not None:
                card.hover_close = False
            self._hover_close = False
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        if self.placement is not None:
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._hover_close = False
            if card is not None:
                card.hover_close = False
            self._set_cursor('cross')
            return
        close = bool(card is not None and close_button_hit(card, p))
        if card is not None:
            card.hover_close = close
        self._hover_close = close
        if close:
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        if card is not None and card_contains(card, p):
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_plus_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('arrow')
            return
        plus_bowl = self._bowl_plus_at(p)
        if plus_bowl is not None:
            self._hover_plus_bowl_id = plus_bowl.id
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        self._hover_plus_bowl_id = None
        grip_bed = self.world.tv_grip_at(p)
        if grip_bed is not None and self.world.tv_watcher_inside(grip_bed):
            # Занятую кровать берём за телевизор — котик остаётся в кровати.
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_tv_id = grip_bed.id
            self._set_cursor('hand')
            return
        thief = self.world.icon_thief_at(p)
        if thief is not None:
            self._hover_thief = True
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        cat = self.world.cat_at(p)
        self._hover_cat_id = cat.id if cat is not None else None
        if cat is not None:
            self._hover_bowl_id = None
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        bowl = self.world.bowl_at(p)
        if bowl is not None:
            self._hover_bowl_id = bowl.id
            self._hover_tv_id = None
            self._set_cursor('hand')
            return
        self._hover_bowl_id = None
        if grip_bed is not None:
            self._hover_tv_id = grip_bed.id
            self._set_cursor('hand')
            return
        self._hover_tv_id = None
        bed = self.world.bed_at(p)
        if bed is not None:
            self._hover_bed_id = bed.id
            self._set_cursor('hand')
            return
        self._set_cursor('arrow')

    # ------------------------------------------------------------------ удержание и перетаскивание
    def _begin_press_candidate(self, kind: str, item_id: int, pos: QPointF) -> None:
        self._press_candidate = {'kind': kind, 'id': item_id, 'x': float(pos.x()), 'y': float(pos.y()),
                                 'at': time.perf_counter()}
        self._drag_kind = None
        self._drag_id = None

    def _maybe_begin_drag(self) -> None:
        cand = self._press_candidate
        if cand is None or self._drag_kind is not None:
            return
        moved = math.hypot(self._pointer.x() - cand['x'], self._pointer.y() - cand['y'])
        held = time.perf_counter() - cand['at']
        if moved < DRAG_START_DISTANCE and held < DRAG_HOLD_SECONDS:
            return
        kind = cand['kind']
        item_id = cand['id']
        if kind == 'cat':
            cat = self._cat_by_id(item_id)
            if cat is None or cat.mode == 'leave' or not self.world.begin_cat_drag(cat, self._pointer):
                self._press_candidate = None
                return
            self._drag_kind = 'cat'
            self._drag_id = cat.id
        elif kind == 'tvbed':
            bed = next((b for b in self.world.tv_beds if b.id == item_id), None)
            if bed is None or not self.world.begin_tv_bed_drag(bed, self._pointer):
                self._press_candidate = None
                return
            self._drag_kind = 'tvbed'
            self._drag_id = item_id
        elif kind == 'bed':
            bed = next((b for b in self.world.beds if b.id == item_id), None)
            if bed is None or not self.world.begin_bed_drag(bed, self._pointer):
                self._press_candidate = None
                return
            self._drag_kind = 'bed'
            self._drag_id = item_id
        else:
            bowl = next((b for b in self.world.bowls if b.id == item_id), None)
            if bowl is None or not self.world.begin_bowl_drag(bowl, self._pointer):
                self._press_candidate = None
                return
            self._drag_kind = 'bowl'
            self._drag_id = item_id
        self._press_candidate = None
        self._hover_cat_id = None
        self._hover_bowl_id = None
        self._hover_plus_bowl_id = None
        self._hover_tv_id = None
        self._set_cursor('grabbing')
        self.update()

    def _finish_pointer_action(self, cancelled: bool = False) -> None:
        drag_kind = self._drag_kind
        cand = self._press_candidate
        self._drag_kind = None
        self._drag_id = None
        self._press_candidate = None
        if drag_kind is not None:
            # Отпускание всегда в точке последнего события мыши, а не прошлого кадра.
            self.world.cursor = QPointF(self._pointer)
        if drag_kind == 'cat':
            self.world.end_cat_drag()
        elif drag_kind == 'bowl':
            self.world.end_bowl_drag()
        elif drag_kind == 'bed':
            self.world.end_bed_drag()
        elif drag_kind == 'tvbed':
            self.world.end_tv_bed_drag()
        elif cand is not None and not cancelled and cand['kind'] == 'cat':
            # Короткий клик без удержания — старое доброе поглаживание/пробуждение.
            cat = self._cat_by_id(cand['id'])
            if cat is not None and cat.mode not in ('dragging', 'leave', 'away'):
                self.world.poke_cat(cat, self._pointer)
        self._hover_plus_bowl_id = None
        self._hover_tv_id = None
        self._update_hover(self._pointer)
        self.update()


    # ------------------------------------------------------------------ мышь
    def mousePressEvent(self, event) -> None:
        pos = event.position()
        self._pointer = QPointF(pos)
        if event.button() == Qt.MouseButton.RightButton:
            if self.placement is not None:
                self.cancel_placement_only()
                event.accept()
                return
            if self._press_candidate is not None or self._drag_kind is not None:
                self._finish_pointer_action(cancelled=True)
            card = self.world.card
            if card is not None and card_contains(card, pos):
                event.ignore()
                return
            # Если на лежанке спит котик, нижняя часть коврика — это сама лежанка:
            # ПКМ по ней убирает лежанку и мягко будит соню. По голове — как раньше,
            # отпускает только этого котика.
            sleeper_bed = self.world.bed_at(pos)
            if sleeper_bed is not None and self.world.bed_has_sleeper(sleeper_bed):
                self.world.remove_bed(sleeper_bed)
                self.world.show_toast('Лежанка убрана, соня проснулся ♥', 2.2)
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            # ПКМ по конкретному котику — отпустить гулять только его.
            cat = self.world.cat_at(pos)
            if cat is not None and cat.mode not in ('leave', 'away'):
                self.world.release_cats(cat.id)
                self._hover_cat_id = None
                self._hover_bowl_id = None
                self._hover_plus_bowl_id = None
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            # ПКМ по предмету — убрать его. Миска и лежанка бесплатные, а за
            # ТВ-кровать при удалении возвращаются потраченные малышарики.
            bowl = self.world.bowl_at(pos)
            if bowl is not None and bowl.id != self.world.hold_bowl_id:
                if self.world.remove_bowl(bowl):
                    self.world.show_toast('Миска убрана ♥', 1.9)
                    self._update_hover(pos)
                    self.update()
                    event.accept()
                    return
            tv_bed = self.world.tv_grip_at(pos)
            if tv_bed is not None:
                refund = self.world.remove_tv_bed(tv_bed)
                self.world.show_toast(
                    f'ТВ-кровать убрана, +{refund} малышариков ♥' if refund else 'ТВ-кровать убрана ♥', 2.5)
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            bed = self.world.bed_at(pos)
            if bed is not None:
                self.world.remove_bed(bed)
                self.world.show_toast('Лежанка убрана ♥', 1.9)
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            event.ignore()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        if self._drag_kind is not None:
            event.accept()
            return
        self._press_candidate = None

        # 1) расстановка миски, лежанки или ТВ-кровати
        if self.placement is not None:
            kind = self.placement
            if kind == 'blanket':
                result = self.toggle_blanket_at(pos)
                if result in ('applied', 'removed'):
                    self.placement = None
                    self.mode_changed.emit(None)
                    self._last_frame = None
                    self._click_through = None
                    self._update_hover(pos)
                    self.update()
                    event.accept()
                    return
                if result is None:
                    self.world.show_toast(
                        'Пледик надевается на котика — кликни по пушистику. Esc — отмена.', 3.0)
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            if kind == 'bed':
                chosen_cat = self.world.cat_at(pos)
                if chosen_cat is not None:
                    bed = self.world.place_bed(chosen_cat.x, chosen_cat.y, owner_id=chosen_cat.id)
                    self.world.show_toast(f"Лежанка для {chosen_cat.name} готова! Потяни её — можно двигать, ПКМ — убрать ♥", 4.2)
                else:
                    bed = self.world.place_bed(pos.x(), pos.y())
                    self.world.show_toast("Общая лежанка готова! Потяни её — можно двигать, ПКМ — убрать ♥", 4.2)
                self.placement = None
                self.mode_changed.emit(None)
                self._last_frame = None
                self._click_through = None
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            if kind == 'tv':
                # Кроватку ставим только под котика: на пустом месте клик лишь подскажет, куда нажать.
                chosen_cat = self.world.cat_at(pos)
                if chosen_cat is None:
                    self.world.show_toast(
                        'Кроватка ставится только под котика — кликни по пушистику. Esc — отмена.',
                        3.2)
                    self._update_hover(pos)
                    self.update()
                    event.accept()
                    return
                bed = self.world.place_tv_bed(chosen_cat.x, chosen_cat.y, watcher_id=chosen_cat.id)
                if bed is None:
                    # Не хватило малышариков — подсказка уже показана.
                    self._update_hover(pos)
                    self.update()
                    event.accept()
                    return
                self.placement = None
                self.mode_changed.emit(None)
                self._last_frame = None
                self._click_through = None
                self._update_hover(pos)
                self.update()
                event.accept()
                return
            bowl = self.world.place_bowl(kind, pos.x(), pos.y())
            self.placement = None
            self.mode_changed.emit(None)
            self._last_frame = None
            self._click_through = None
            if kind == 'food':
                self.world.show_toast("Ням-ням! Котики уже бегут к корму. ПКМ по миске — убрать.", 3.7)
            elif kind == 'water':
                self.world.show_toast("Водичка налита — мяу-мяу! ПКМ по миске — убрать.", 3.7)
            else:
                self.world.show_toast("Вкусняшки рассыпаны! Ням-ням… ПКМ по миске — убрать. ♥", 3.7)
            self.placed_bowl.emit(bowl)
            self._update_hover(pos)
            self.update()
            event.accept()
            return

        # 2) крестик на открытке
        card = self.world.card
        if card is not None and close_button_hit(card, pos):
            self.world.close_card()
            self._hover_close = False
            card.hover_close = False
            self._set_cursor('arrow')
            self.update()
            event.accept()
            return
        if card is not None and card_contains(card, pos):
            # клик по самой открытке — щедрое облачко сердечек
            self.world.touch_card()
            self.world._burst_hearts(pos.x(), pos.y(), 10)
            self.world._burst_hearts(card.x + card.w * 0.5, card.y + 56.0, 4)
            event.accept()
            return

        # 2b) клик по украденному ярлыку или по верёвке: вежливо просим котика вернуть его.
        thief = self.world.icon_thief_at(pos)
        if thief is not None:
            self.world.request_icon_return(thief)
            self._update_hover(pos)
            self.update()
            event.accept()
            return

        # 3) плюсик рядом с миской — единственное место, где можно пополнить миску
        plus_bowl = self._bowl_plus_at(pos)
        if plus_bowl is not None:
            self.world.try_refill_bowl(plus_bowl)
            self._hover_plus_bowl_id = plus_bowl.id
            self._update_hover(pos)
            self.update()
            event.accept()
            return

        # 4) занятую ТВ-кровать берём за телевизор (правую часть сценки): так её можно
        #    перетащить в любое место или на другого котика, не вытаскивая зрителя.
        grip_bed = self.world.tv_grip_at(pos)
        if grip_bed is not None and self.world.tv_watcher_inside(grip_bed):
            self._begin_press_candidate('tvbed', grip_bed.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return

        # 4b) лежанка под спящим котиком: её нижняя часть — ручка для перетаскивания.
        #     Клик по голове выше коврика по-прежнему гладит/будит самого котика.
        sleeper_bed = self.world.bed_at(pos)
        if sleeper_bed is not None and self.world.bed_has_sleeper(sleeper_bed):
            self._begin_press_candidate('bed', sleeper_bed.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return

        # 5) котик, миска или пустая ТВ-кровать: короткий клик — погладить,
        #    удержание — поднять/перетащить. Клик по телу миски её НЕ пополняет.
        cat = self.world.cat_at(pos)
        if cat is not None and cat.mode not in ('leave', 'away'):
            self._begin_press_candidate('cat', cat.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return
        bowl = self.world.bowl_at(pos)
        if bowl is not None and bowl.id != self.world.hold_bowl_id:
            self._begin_press_candidate('bowl', bowl.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return
        if grip_bed is not None:
            self._begin_press_candidate('tvbed', grip_bed.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return
        bed = self.world.bed_at(pos)
        if bed is not None:
            self._begin_press_candidate('bed', bed.id, pos)
            self._set_cursor('hand')
            self.update()
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        self._pointer = event.position()
        if self._press_candidate is not None or self._drag_kind is not None:
            self._maybe_begin_drag()
            event.accept()
            return
        event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and (
                self._press_candidate is not None or self._drag_kind is not None):
            self._pointer = event.position()
            self._finish_pointer_action()
            event.accept()
            return
        event.ignore()

    def mouseDoubleClickEvent(self, event) -> None:
        self.mousePressEvent(event)

    # ------------------------------------------------------------------ рисование
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setClipRegion(event.region())
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        w = self.world
        t = w.t
        clip = event.region()
        known = self._dirty_rects

        def visible(key: tuple[str, int], fallback: QRectF) -> bool:
            """Пересекается ли объект с областью, которую Qt сейчас просит перерисовать."""
            if not known:
                return True
            rect = known.get(key)
            if rect is None:
                return clip.intersects(fallback.toAlignedRect())
            return clip.intersects(rect.toAlignedRect())

        # 0. Лежанки и ТВ-кровати — под котиками
        for bed in w.beds:
            if visible(('bed', bed.id), QRectF(bed.x - 82, bed.y - 74, 164, 96)):
                paint_bed(p, bed, t)
        for tv in w.tv_beds:
            if not visible(('tv', tv.id), QRectF(tv.x - 140, tv.y - 190, 280, 220)):
                continue
            watcher = self._cat_by_id(tv.watcher_id)
            if watcher is not None and watcher.mode != 'watch_tv':
                watcher = None
            self._paint_tv_scene(p, tv, watcher, t)

        # 1. Миски на «полу» — новые кадры еды рисуются без миски, поэтому она всегда видна.
        for bowl in w.bowls:
            if visible(('bowl', bowl.id), QRectF(bowl.x - 76, bowl.y - 82, 152, 118)):
                paint_bowl(p, bowl, t)

        # 2. Котики (сортируем по глубине, чтобы нижние были впереди)
        for cat in sorted(w.cats, key=lambda c: c.y):
            if cat.mode == 'watch_tv':
                continue  # этот котик уже нарисован в сцене ТВ-кровати
            if not visible(('cat', cat.id), QRectF(cat.x - 170, cat.y - 220, 340, 270)):
                continue
            draw_pixel_cat(p, cat, t)
            if cat.mode == 'sleep':
                paint_pixel_zzz(p, cat, t)

        # 2a. Верёвочки, за которые котики тянут ярлыки с рабочего стола.
        for cat in sorted(w.cats, key=lambda c: c.y):
            if (cat.carrying_icon is not None and cat.mode in ('drag_icon', 'return_icon')
                    and visible(('cat', cat.id), QRectF(cat.x - 170, cat.y - 220, 340, 270))):
                self._paint_icon_rope(p, cat, t)

        # 2b. Плюсики рядом с мисками — поверх котиков, чтобы их было легко нажать.
        for bowl in w.bowls:
            if bowl.id == w.hold_bowl_id:
                continue
            if not visible(('bowl', bowl.id), QRectF(bowl.x - 76, bowl.y - 82, 152, 118)):
                continue
            paint_bowl_plus(p, bowl, t, hover=(self._hover_plus_bowl_id == bowl.id),
                            cost=w.refill_cost(bowl))

        # 3. Верёвочка от видимого кончика на спрайте до ближнего края фото, затем сама открытка.
        if w.card is not None and w.card.phase in ('pulling', 'returning'):
            carrier = self._cat_by_id(w.card.carrier_id)
            tip = pixel_cat_rope_tip(carrier, t) if carrier is not None else None
            if tip is not None:
                self._paint_pull_rope(p, w.card, tip)
        if w.card is not None:
            cover = self.photo_cover
            if self.photo_covers:
                # Цитата и фото теперь связаны через момент, а не просто по номеру подряд.
                cover = self.photo_covers[moment_index_for_quote(
                    int(getattr(w.card, 'quote_idx', 0))) % len(self.photo_covers)]
            paint_card(p, w.card, cover, t)

        # 5. Искры, сердечки и облачка. В режиме экономии остаются только реплики котиков.
        paint_particles(p, w, only_speech=bool(getattr(w, 'power_saving', False)))

        # 6. Подсказка-тост
        paint_toast(p, w)

        # 7. Удочка с рыбкой — поверх всего, ведь она следует за курсором
        if w.fishing:
            paint_fishing(p, w)

        # 8. Призрак миски в режиме расстановки
        if self.placement is not None:
            self._paint_placement(p)
        elif self._blanket_drag:
            self._paint_blanket_ghost(p, self._pointer)

        # 9. Имя котика под курсором
        if self.placement is None and self._hover_cat_id is not None:
            self._paint_name_tag(p)

        # 10. Подсказка для ТВ-кровати: перетаскивание и выбор зрителя.
        if self.placement is None:
            self._paint_tv_hint(p)

        p.end()

    def _cat_by_id(self, cid: int | None):
        if cid is None:
            return None
        for c in self.world.cats:
            if c.id == cid:
                return c
        return None

    def _paint_tv_scene(self, p: QPainter, tv, watcher, t: float) -> None:
        try:
            from .tv_art import paint_tv_bed
        except Exception:
            return
        paint_tv_bed(p, tv, watcher, t)

    def _paint_pull_rope(self, p: QPainter, card, tip) -> None:
        # Продлеваем верёвочку от видимого кончика спрайта к ближнему краю фото.
        edge_x = card.x if card.side > 0 else card.x + card.w
        edge_y = min(max(tip[1], card.y + 10.0), card.y + card.h - 10.0)
        path = QPainterPath()
        path.moveTo(QPointF(tip[0], tip[1]))
        path.lineTo(QPointF(edge_x, edge_y))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(QColor('#3d261c'), 5.0))
        p.drawPath(path)
        p.setPen(_pen(QColor('#c58b5a'), 2.8))
        p.drawPath(path)
        p.setPen(_pen(QColor('#e2b789'), 0.9))
        p.drawPath(path)

    def _paint_icon_rope(self, p: QPainter, cat, t: float) -> None:
        idx = cat.carrying_icon
        if idx is None or not (0 <= idx < len(self.world.icon_anchors)):
            return
        tip = pixel_cat_rope_tip(cat, t)
        if tip is None:
            return
        ix, iy = self.world.icon_anchors[idx]
        side = 1.0 if tip[0] >= ix else -1.0
        edge = QPointF(ix + side * 25.0, min(max(tip[1], iy - 24.0), iy + 24.0))
        path = QPainterPath()
        path.moveTo(QPointF(tip[0], tip[1]))
        path.lineTo(edge)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(QColor('#3d261c'), 4.6))
        p.drawPath(path)
        p.setPen(_pen(QColor('#c58b5a'), 2.6))
        p.drawPath(path)
        p.setPen(_pen(QColor('#e2b789'), 0.85))
        p.drawPath(path)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#c58b5a'))
        p.drawEllipse(edge, 3.4, 3.4)

    def _placement_hint_text(self) -> str:
        if self.placement == 'blanket':
            return (f'Кликни по котику — пледик за {BLANKET_COST} малышариков или снять бесплатно  ·  Esc — отмена')
        if self.placement == 'bed':
            return "Кликни по котику — его лежанка · по свободному месту — общая  ·  Esc — отмена"
        if self.placement == 'tv':
            return (f"Кликни по котику — кроватка встанет под него · {TV_BED_COST} малышариков · Esc — отмена")

        return {'food': "Клик — поставить миску с кормом  ·  Esc — отмена",
                'water': "Клик — налить водички  ·  Esc — отмена",
                'treats': "Клик — насыпать вкусняшек  ·  Esc — отмена"}.get(
                    self.placement, "Клик — поставить  ·  Esc — отмена")

    def _placement_hint_rect(self) -> QRectF:
        """Геометрия плашки-подсказки — общая для отрисовки и dirty-региона."""
        pos = self._pointer
        f = font(13.5, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        bw = fm.horizontalAdvance(self._placement_hint_text()) + 42.0
        bh = 33.0
        bx = min(max(12.0, pos.x() + 26.0), self.world.W - bw - 12.0)
        by = pos.y() - 66.0
        if by < 12.0:
            by = pos.y() + 34.0
        return QRectF(bx, by, bw, bh)

    def _tv_hint_text(self) -> str:
        if self.placement is not None:
            return ''
        if self.world.hold_tv_id is not None:
            return 'Отпусти на котике — он запрыгнет смотреть ТВ · в любом месте — просто переставить'
        bed = next((b for b in self.world.tv_beds if b.id == self._hover_tv_id), None)
        if bed is None:
            return ''
        if self.world.tv_watcher_inside(bed):
            return 'Тяни за телевизор — кроватку можно переставить куда угодно · на котика — другого зрителя'
        return 'Потяни кроватку на котика — он пойдёт смотреть ТВ · или переставь в любое место'

    def _tv_hint_rect(self) -> QRectF:
        text = self._tv_hint_text()
        if not text:
            return QRectF()
        f = font(12.6, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        bw = fm.horizontalAdvance(text) + 56.0
        bh = 32.0
        if self.world.hold_tv_id is not None:
            bx = min(max(12.0, self._pointer.x() + 18.0), self.world.W - bw - 12.0)
            by = self._pointer.y() - 58.0
        else:
            bed = next((b for b in self.world.tv_beds if b.id == self._hover_tv_id), None)
            if bed is None:
                return QRectF()
            bx = min(max(12.0, bed.x - bw / 2.0), self.world.W - bw - 12.0)
            by = bed.y - 152.0 - bh - 6.0
        if by < 8.0:
            by = 8.0
        return QRectF(bx, by, bw, bh)

    def _paint_tv_hint(self, p: QPainter) -> None:
        text = self._tv_hint_text()
        if not text:
            return
        rect = self._tv_hint_rect()
        if rect.isEmpty():
            return
        f = font(12.6, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        draw_soft_shadow(p, rect, 15, spread=5, strength=35, y_offset=3)
        p.setBrush(QColor(255, 252, 246, 246))
        p.setPen(_pen(QColor('#e5c1cf'), 1.7))
        p.drawRoundedRect(rect, 15, 15)
        paint_ui_icon(p, 'tv', rect.x() + 21.0, rect.center().y(), 19.0, accent='#8fa8e7')
        p.setFont(f)
        p.setPen(QColor('#5c3d52'))
        p.drawText(QPointF(rect.x() + 37.0, rect.y() + rect.height() / 2.0 + fm.ascent() * 0.36), text)

    def _paint_blanket_ghost(self, p: QPainter, pos: QPointF) -> None:
        """Призрак пледика: его тянут с панели или уже выбрали инструмент."""
        p.save()
        p.setOpacity(0.94)
        paint_ui_icon(p, 'blanket', pos.x(), pos.y() - 4.0, 46.0, accent='#d98d9a', active=True)
        p.restore()

    def _paint_placement(self, p: QPainter) -> None:
        w = self.world
        pos = self._pointer
        if self.placement == 'blanket':
            self._paint_blanket_ghost(p, pos)
        elif self.placement == 'bed':
            under_cat = w.cat_at(pos)
            bx0, by0 = (under_cat.x, under_cat.y) if under_cat is not None else (pos.x(), pos.y())
            ghost = SimpleNamespace(x=bx0, y=by0, id=99999, born=w.t)
            p.save()
            p.setOpacity(0.78)
            paint_bed(p, ghost, w.t)
            p.restore()
        elif self.placement == 'tv':
            under_cat = w.cat_at(pos)
            gx, gy = (under_cat.x, under_cat.y) if under_cat is not None else (pos.x(), pos.y())
            ghost = SimpleNamespace(x=gx, y=gy, id=99999, born=w.t)
            p.save()
            p.setOpacity(0.78)
            self._paint_tv_scene(p, ghost, None, w.t)
            p.restore()
        else:
            ghost_kind = 'treat' if self.placement == 'treats' else self.placement
            ghost = SimpleNamespace(kind=ghost_kind, x=pos.x(), y=pos.y(), amount=0.95, pop=0.0,
                                    ripple_phase=w.t * 3.0 + 1.2, id=99999, born=w.t, last_used=w.t)
            p.save()
            p.setOpacity(0.76)
            paint_bowl(p, ghost, w.t)
            p.restore()
        # Общая геометрия подсказки: тот же прямоугольник попадает в dirty-регион.
        text = self._placement_hint_text()
        f = font(13.5, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        hint_rect = self._placement_hint_rect()
        bx, by, bw, bh = hint_rect.x(), hint_rect.y(), hint_rect.width(), hint_rect.height()
        draw_soft_shadow(p, QRectF(bx, by, bw, bh), 15, spread=5, strength=38, y_offset=3)
        p.setBrush(QColor(255, 252, 246, 244))
        p.setPen(_pen(QColor('#e5c1cf'), 1.8))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 15, 15)
        placement_accent = {'food': '#ff93ad', 'water': '#76bfe8', 'treats': '#e2a43f',
                            'bed': '#e78fa9', 'tv': '#8fa8e7', 'blanket': '#d98d9a'}.get(
                                self.placement, '#ff93ad')
        paint_ui_icon(p, self.placement, bx + 20.0, by + bh / 2.0, 21.0, accent=placement_accent)
        p.setFont(f)
        p.setPen(QColor('#5c3d52'))
        p.drawText(QPointF(bx + 36.0, by + bh / 2.0 + fm.ascent() * 0.36), text)
        # прицел-лапка на самом курсоре
        draw_sparkle(p, QPointF(pos.x() - 3.0, pos.y() - 3.0), 12.0, '#fff2b8', rotation=15)

    def _paint_name_tag(self, p: QPainter) -> None:
        cat = self._cat_by_id(self._hover_cat_id)
        if cat is None:
            return
        status = ' · спит' if cat.mode == 'sleep' else ''
        text = cat.name + status
        f = font(13.5, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        tw = fm.horizontalAdvance(text)
        bw = max(56.0, tw + 24.0)
        bh = 27.0
        if cat.mode == 'sleep':
            y_top = cat.y - 92.0 * cat.scale - bh - 9.0
        else:
            y_top = cat.y - 156.0 * cat.scale - bh - 4.0
        x_left = min(max(12.0, cat.x - bw / 2.0), self.world.W - bw - 12.0)
        y_top = max(8.0, y_top)
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(66, 40, 60, 26))
        p.drawRoundedRect(QRectF(x_left + 1.5, y_top + 3.0, bw, bh), 13.5, 13.5)
        p.setBrush(QColor(255, 251, 245, 245))
        p.setPen(_pen(QColor('#e4bdcc'), 1.6))
        p.drawRoundedRect(QRectF(x_left, y_top, bw, bh), 13.5, 13.5)
        tail = QPainterPath()
        tail.moveTo(cat.x - 5.0, y_top + bh - 1.0)
        tail.lineTo(cat.x + 1.0, y_top + bh + 7.0)
        tail.lineTo(cat.x + 7.0, y_top + bh - 1.0)
        tail.closeSubpath()
        p.setBrush(QColor(255, 251, 245, 245))
        p.drawPath(tail)
        p.setPen(_pen(QColor('#e4bdcc'), 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(cat.x - 5.0, y_top + bh - 1.5), QPointF(cat.x + 1.0, y_top + bh + 7.0))
        p.drawLine(QPointF(cat.x + 1.0, y_top + bh + 7.0), QPointF(cat.x + 7.0, y_top + bh - 1.5))
        p.setFont(f)
        p.setPen(QColor('#5b3c51'))
        p.drawText(QRectF(x_left, y_top, bw, bh), Qt.AlignmentFlag.AlignCenter, text)
        p.restore()
