from __future__ import annotations

import ctypes
import math
import sys
import time
import traceback
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap, QRegion)
from PySide6.QtWidgets import QWidget

from .bed_art import paint_bed
from .bowl_art import paint_bowl, paint_bowl_hint
from .card_art import card_contains, close_button_hit, paint_card
from .pixel_art import _ART as PIXEL_ART, draw_pixel_cat, paint_pixel_zzz
from .effects_art import particle_bounds, paint_particles, paint_toast
from .fishing_art import paint_fishing
from .theme import INK, draw_heart, draw_soft_shadow, draw_sparkle, font, handwritten
from .ui_icons import paint_ui_icon


def _pen(color, width: float):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


if sys.platform == 'win32':
    _user32 = ctypes.windll.user32
    _LONG_PTR = ctypes.c_ssize_t
    _user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _user32.GetWindowLongPtrW.restype = _LONG_PTR
    _user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, _LONG_PTR]
    _user32.SetWindowLongPtrW.restype = _LONG_PTR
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
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.world = world
        if isinstance(photo_cover, (list, tuple)):
            self.photo_covers = list(photo_cover)
            self.photo_cover = next((p for p in self.photo_covers if p is not None and not p.isNull()), None)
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
        self._esc_down = False
        self._last_frame = None
        self.sprites = PIXEL_ART
        self._frame_ms: float = 16.7
        self._prev_dirty = QRegion()
        self._interval_ms: int = 33
        self._applied_interval: int = 15

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(15)
        self._timer.timeout.connect(self._tick)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    # ------------------------------------------------------------------ показ/скрытие и таймер
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._hwnd = int(self.winId())
        self._click_through = None
        self._set_click_through(self._should_pass_through())
        self._last_frame = None
        self._prev_dirty = QRegion()
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def hideEvent(self, event) -> None:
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
        if self.placement is not None:
            ms = 15
        elif w.fishing:
            ms = 20
        elif w.t - w.last_cursor_move < 0.55 and w.cursor_speed > 70.0:
            ms = 20
        elif (w.card is not None and (w.card.phase in ('fetch', 'pulling', 'closing') or
              (w.card.phase == 'settled' and w.t - w.card.settle_t < 1.2))):
            ms = 20
        else:
            active = False
            for c in w.cats:
                if c.mode in ('wake', 'flee', 'chase_cursor', 'chase_toy', 'fetch_card', 'pull_card',
                              'to_food', 'to_water', 'eat', 'drink'):
                    active = True
                    break
                if w.t < getattr(c, 'pet_until', -1.0) or w.t < getattr(c, 'groom_until', -1.0):
                    active = True
                    break
            if active or w.particles or (w.toast_text and w.t < w.toast_until):
                ms = 22
            else:
                ms = 33
        if ms != self._applied_interval:
            self._applied_interval = ms
            self._timer.setInterval(ms)

    def _dirty_region(self) -> QRegion:
        """Возвращает область, где в этом кадре что-то нарисовано (для частичной перерисовки)."""
        w = self.world
        rects: list[QRect] = []

        def add(rect: QRectF) -> None:
            r = rect.toAlignedRect().intersected(self.rect())
            if not r.isEmpty():
                rects.append(r)

        for cat in w.cats:
            s = cat.scale
            hop = cat.hop_offset
            add(QRectF(cat.x - 124, cat.y - 192 + min(0.0, hop), 248, 244))
        for bowl in w.bowls:
            add(QRectF(bowl.x - 70, bowl.y - 76, 140, 106))
        for bed in w.beds:
            add(QRectF(bed.x - 82, bed.y - 74, 164, 96))
        for part in w.particles:
            add(particle_bounds(part))
        card = w.card
        if card is not None and card.phase != 'fetch':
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
            add(QRectF(p.x() - 365, p.y() - 115, 770, 190))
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
        if self.placement is not None:
            return False
        p = self._pointer
        card = self.world.card
        if card is not None and card_contains(card, p):
            return False
        if self.world.cat_at(p) is not None:
            return False
        if self.world.bowl_at(p) is not None:
            return False
        return True

    def _set_click_through(self, through: bool) -> None:
        through = bool(through)
        if self._click_through == through:
            return
        self._click_through = through
        if sys.platform != 'win32' or not self._hwnd:
            return
        try:
            style = int(_user32.GetWindowLongPtrW(self._hwnd, GWL_EXSTYLE))
            if through:
                style |= WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT
            style |= WS_EX_NOACTIVATE
            _user32.SetWindowLongPtrW(self._hwnd, GWL_EXSTYLE, style)
        except Exception:
            pass

    # ------------------------------------------------------------------ режимы
    def start_placement(self, kind: str) -> None:
        if kind not in ('food', 'water', 'treats', 'bed'):
            return
        if self.world.fishing:
            self.world.set_fishing(False)
        self.placement = kind
        self._hover_cat_id = None
        self._hover_bowl_id = None
        self._hover_close = False
        self._set_cursor('cross')
        self._click_through = None
        self._set_click_through(False)
        self._prev_dirty = QRegion()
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
            self._prev_dirty = QRegion()
            self.update()

    def cancel_placement_only(self) -> None:
        if self.placement is not None:
            self.placement = None
            self.mode_changed.emit('rod' if self.world.fishing else None)
            self._click_through = None
            self._prev_dirty = QRegion()
            self.update()

    def _poll_escape(self) -> None:
        if sys.platform != 'win32' or not (self.placement or self.world.fishing):
            self._esc_down = False
            return
        if _user32 is None:
            return
        down = bool(_user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)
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
        }
        self.setCursor(shapes.get(kind, Qt.CursorShape.ArrowCursor))

    # ------------------------------------------------------------------ наведение
    def _update_hover(self, p: QPointF) -> None:
        card = self.world.card
        if self.placement is not None:
            self._hover_cat_id = None
            self._hover_bowl_id = None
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
            self._set_cursor('hand')
            return
        if card is not None and card_contains(card, p):
            self._hover_cat_id = None
            self._hover_bowl_id = None
            self._set_cursor('arrow')
            return
        cat = self.world.cat_at(p)
        self._hover_cat_id = cat.id if cat is not None else None
        if cat is not None:
            self._hover_bowl_id = None
            self._set_cursor('hand')
            return
        bowl = self.world.bowl_at(p)
        self._hover_bowl_id = bowl.id if bowl is not None else None
        self._set_cursor('hand' if bowl is not None else 'arrow')

    # ------------------------------------------------------------------ мышь
    def mousePressEvent(self, event) -> None:
        pos = event.position()
        if event.button() == Qt.MouseButton.RightButton:
            if self.placement is not None:
                self.cancel_placement_only()
                event.accept()
            else:
                event.ignore()
            return
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return

        # 1) расстановка миски или лежанки
        if self.placement is not None:
            kind = self.placement
            if kind == 'bed':
                chosen_cat = self.world.cat_at(pos)
                if chosen_cat is not None:
                    bed = self.world.place_bed(chosen_cat.x, chosen_cat.y, owner_id=chosen_cat.id)
                    self.world.show_toast(f"Лежанка для {chosen_cat.name} готова! Пусть отдыхает, где захочет ♥", 3.6)
                else:
                    bed = self.world.place_bed(pos.x(), pos.y())
                    self.world.show_toast("Общая лежанка готова! Кто захочет — придёт отдыхать ♥", 3.1)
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
                self.world.show_toast("Ням-ням! Котики уже бегут к корму.", 3.3)
            elif kind == 'water':
                self.world.show_toast("Водичка налита — мяу-мяу!", 3.1)
            else:
                self.world.show_toast("Вкусняшки рассыпаны! Ням-ням… ♥", 3.1)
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
            # клик по самой открытке — просто облачко сердечек
            self.world._burst_hearts(pos.x(), pos.y(), 3)
            event.accept()
            return

        # 3) котик: сонного будим, проснувшегося гладим
        cat = self.world.cat_at(pos)
        if cat is not None:
            self.world.poke_cat(cat, pos)
            self._update_hover(pos)
            self.update()
            event.accept()
            return

        # 4) миска: досыпать
        bowl = self.world.bowl_at(pos)
        if bowl is not None:
            self.world.refill_bowl(bowl)
            if bowl.kind == 'food':
                self.world.show_toast("Досыпала корма — приятного аппетита!", 2.6)
            elif bowl.kind == 'water':
                self.world.show_toast("Водички долила — мяу!", 2.6)
            else:
                self.world.show_toast("Ещё вкусняшек! Хрум-хрум ♥", 2.6)
            self._update_hover(pos)
            self.update()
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

        # 0. Лежанки — под котиками
        for bed in w.beds:
            paint_bed(p, bed, t)

        # 1. Миски на «полу»
        for bowl in w.bowls:
            paint_bowl(p, bowl, t)
            if self._hover_bowl_id == bowl.id and self.placement is None:
                paint_bowl_hint(p, bowl, t)

        # 2. Котики (сортируем по глубине, чтобы нижние были впереди)
        for cat in sorted(w.cats, key=lambda c: c.y):
            draw_pixel_cat(p, cat, t)
            if cat.mode == 'sleep':
                paint_pixel_zzz(p, cat, t)

        # 3. Верёвочка, за которую котик тянет открытку
        if w.card is not None and w.card.phase == 'pulling':
            self._paint_card_rope(p, w.card)

        # 4. Открытка (у каждого момента — своя фотография)
        if w.card is not None:
            cover = self.photo_cover
            if self.photo_covers:
                cover = self.photo_covers[int(getattr(w.card, 'quote_idx', 0)) % len(self.photo_covers)]
            paint_card(p, w.card, cover, t)

        # 5. Искры, сердечки и облачка
        paint_particles(p, w)

        # 6. Подсказка-тост
        paint_toast(p, w)

        # 7. Удочка с рыбкой — поверх всего, ведь она следует за курсором
        if w.fishing:
            paint_fishing(p, w)

        # 8. Призрак миски в режиме расстановки
        if self.placement is not None:
            self._paint_placement(p)

        # 9. Имя котика под курсором
        if self.placement is None and self._hover_cat_id is not None:
            self._paint_name_tag(p)

        p.end()

    def _cat_by_id(self, cid: int | None):
        if cid is None:
            return None
        for c in self.world.cats:
            if c.id == cid:
                return c
        return None

    def _paint_card_rope(self, p: QPainter, card) -> None:
        cat = self._cat_by_id(card.carrier_id)
        if cat is None:
            return
        if card.side > 0:
            start = QPointF(card.x + max(6.0, 10.0 * card.w / 420.0), card.y + card.h * 0.61)
        else:
            start = QPointF(card.x + card.w - max(6.0, 10.0 * card.w / 420.0), card.y + card.h * 0.61)
        # Поводок от открытки — прямо в зубки: конец верёвочки в точке рта
        # (у поднятой вперёд головы в позе pull_card).
        end = QPointF(cat.x + cat.facing * 31.0 * cat.scale, cat.y - 88.0 * cat.scale + cat.hop_offset * 0.25)
        path = QPainterPath()
        path.moveTo(start)
        ctrl = QPointF((start.x() + end.x()) / 2.0, (start.y() + end.y()) / 2.0 + 18.0 + math.sin(self.world.t * 7.0) * 2.0)
        path.quadTo(ctrl, end)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_pen(INK, 5.4))
        p.drawPath(path)
        p.setPen(_pen(QColor('#f5c985'), 2.8))
        p.drawPath(path)
        # бантик-сердечко на краю открытки
        draw_heart(p, QPointF(start.x(), start.y() + 2.0), 16.0, '#ff97b1', INK, 2.0, rotation=card.side * 8.0)
        # Маленький узелок-петелька у самых зубок, чтобы было видно, что котик держит поводок.
        p.setBrush(QColor('#ffd179'))
        p.setPen(_pen(INK, 1.8))
        p.drawEllipse(QRectF(end.x() - 3.4, end.y() - 3.0, 6.8, 6.8))

    def _paint_placement(self, p: QPainter) -> None:
        w = self.world
        pos = self._pointer
        if self.placement == 'bed':
            under_cat = w.cat_at(pos)
            bx0, by0 = (under_cat.x, under_cat.y) if under_cat is not None else (pos.x(), pos.y())
            ghost = SimpleNamespace(x=bx0, y=by0, id=99999, born=w.t)
            p.save()
            p.setOpacity(0.78)
            paint_bed(p, ghost, w.t)
            p.restore()
            text = "Кликни по котику — его лежанка · по свободному месту — общая  ·  Esc — отмена"
        else:
            ghost_kind = 'treat' if self.placement == 'treats' else self.placement
            ghost = SimpleNamespace(kind=ghost_kind, x=pos.x(), y=pos.y(), amount=0.95, pop=0.0,
                                    ripple_phase=w.t * 3.0 + 1.2, id=99999, born=w.t, last_used=w.t)
            p.save()
            p.setOpacity(0.76)
            paint_bowl(p, ghost, w.t)
            p.restore()
            # пунктирная подсказка-плашка возле курсора
            text = {'food': "Клик — поставить миску с кормом  ·  Esc — отмена",
                    'water': "Клик — налить водички  ·  Esc — отмена",
                    'treats': "Клик — насыпать вкусняшек  ·  Esc — отмена"}.get(self.placement, "Клик — поставить  ·  Esc — отмена")
        f = font(13.5, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        tw = fm.horizontalAdvance(text)
        bw = tw + 42.0
        bh = 33.0
        bx = min(max(12.0, pos.x() + 26.0), w.W - bw - 12.0)
        by = pos.y() - 66.0
        if by < 12.0:
            by = pos.y() + 34.0
        draw_soft_shadow(p, QRectF(bx, by, bw, bh), 15, spread=5, strength=38, y_offset=3)
        p.setBrush(QColor(255, 252, 246, 244))
        p.setPen(_pen(QColor('#e5c1cf'), 1.8))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 15, 15)
        placement_accent = {'food': '#ff93ad', 'water': '#76bfe8', 'treats': '#e2a43f', 'bed': '#e78fa9'}.get(self.placement, '#ff93ad')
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
