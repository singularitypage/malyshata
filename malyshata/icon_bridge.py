"""Мост между симуляцией котиков и настоящими значками рабочего стола."""
from __future__ import annotations

import os

from .desktop_icons import (fallback_icon_anchors, query_desktop_icons, set_desktop_icon_position,
                            set_desktop_icon_snap)


class DesktopIconBridge:
    def __init__(self, width: float, height: float, origin_x: int, origin_y: int, dpr: float):
        self.W = float(width)
        self.H = float(height)
        self.origin_x = float(origin_x)
        self.origin_y = float(origin_y)
        self.dpr = float(dpr or 1.0)
        self.world = None
        self.infos = []          # для каждого индекса мира: DesktopIconInfo или None
        self.names: list[str] = []
        self.anchors: list[tuple[float, float]] = []
        self.initial_anchors: list[tuple[float, float]] = []
        self._changed: set[int] = set()
        self._snap_restore_needed = False
        self._load()

    def _load(self) -> None:
        real = query_desktop_icons()
        self.all_initial = list(real)
        picked: list[tuple[object, float, float]] = []
        for info in real:
            lx = info.screen_x / self.dpr - self.origin_x
            ly = info.screen_y / self.dpr - self.origin_y
            if not (56 <= lx <= self.W - 56 and 90 <= ly <= self.H - 116):
                continue
            if any(abs(lx - q[1]) + abs(ly - q[2]) <= 24 for q in picked):
                continue
            picked.append((info, lx, ly))
        for info, lx, ly in picked:
            self.infos.append(info)
            self.names.append(info.name or f'Значок {info.index + 1}')
            self.anchors.append((float(lx), float(ly)))
        # Запасные «ненастоящие» значки нужны только Windows: там котики могут
        # двигать реальные ярлыки. В Linux значки рабочего стола недоступны.
        if os.name == 'nt' and len(self.anchors) < 4:
            for fx, fy in fallback_icon_anchors(self.W, self.H):
                if 56 <= fx <= self.W - 56 and 90 <= fy <= self.H - 116:
                    self.anchors.append((float(fx), float(fy)))
                    self.names.append('')
                    self.infos.append(None)
        self.initial_anchors = list(self.anchors)

    def attach_world(self, world) -> None:
        self.world = world
        world.on_icon_moved = self._on_world_icon_moved
        world.on_icon_drag_state = self._on_world_icon_drag_state

    def _on_world_icon_drag_state(self, active: bool) -> None:
        """Пока котик тащит ярлык, временно снимаем привязку к сетке.

        Иначе LVM_SETITEMPOSITION округляет позицию до клетки и значок прыгает
        блоками. Как только перенос закончен, возвращаем настройку рабочего стола.
        """
        if active:
            if not self._snap_restore_needed:
                try:
                    if set_desktop_icon_snap(False):
                        self._snap_restore_needed = True
                except Exception:
                    self._snap_restore_needed = False
        elif self._snap_restore_needed:
            try:
                set_desktop_icon_snap(True)
            except Exception:
                pass
            finally:
                self._snap_restore_needed = False

    def _restore_snap(self) -> None:
        if self._snap_restore_needed:
            try:
                set_desktop_icon_snap(True)
            except Exception:
                pass
            self._snap_restore_needed = False

    def _raw_origin(self, wi: int) -> tuple[float, float]:
        info = self.infos[wi]
        ox = info.screen_x - info.raw_x - info.width / 2.0
        oy = info.screen_y - info.raw_y - info.height / 2.0
        return float(ox), float(oy)

    def _world_to_raw(self, wi: int, wx: float, wy: float) -> tuple[int, int]:
        info = self.infos[wi]
        ox, oy = self._raw_origin(wi)
        rx = (wx + self.origin_x) * self.dpr - ox - info.width / 2.0
        ry = (wy + self.origin_y) * self.dpr - oy - info.height / 2.0
        return int(round(rx)), int(round(ry))

    def _raw_to_world(self, wi: int, rawx: int, rawy: int) -> tuple[float, float]:
        info = self.infos[wi]
        ox, oy = self._raw_origin(wi)
        return ((ox + rawx + info.width / 2.0) / self.dpr - self.origin_x,
                (oy + rawy + info.height / 2.0) / self.dpr - self.origin_y)

    def _on_world_icon_moved(self, wi: int, wx: float, wy: float) -> None:
        if wi < 0 or wi >= len(self.infos) or self.infos[wi] is None:
            return
        info = self.infos[wi]
        rawx, rawy = self._world_to_raw(wi, wx, wy)
        actual = set_desktop_icon_position(info.index, rawx, rawy)
        if actual is None:
            return
        self._changed.add(wi)
        awx, awy = self._raw_to_world(wi, actual[0], actual[1])
        if self.world is not None:
            self.world.sync_icon_anchor(wi, awx, awy)

    @property
    def moved_count(self) -> int:
        return len(self._changed)

    def restore_all(self) -> int:
        """Вернуть на исходные места все значки, которые трогали котики."""
        restored = 0
        current = query_desktop_icons()
        by_index = {i.index: i for i in current}
        by_name = {}
        for cur in current:
            by_name.setdefault(cur.name, []).append(cur)
        # Возвращаем ВСЕ значки к снимку на момент запуска: при перемещении одного
        # Windows может автоматически сдвинуть соседа по сетке.
        for orig in self.all_initial:
            cur = by_index.get(orig.index)
            if cur is None or cur.name != orig.name:
                same = [i for i in by_name.get(orig.name, [])]
                cur = same[0] if same else None
            if cur is None:
                continue
            if cur.raw_x == orig.raw_x and cur.raw_y == orig.raw_y:
                continue
            actual = set_desktop_icon_position(cur.index, orig.raw_x, orig.raw_y)
            if actual is not None:
                restored += 1
        self._changed.clear()
        if self.world is not None:
            self.world.reset_icon_activity(self.initial_anchors)
        self._restore_snap()
        return restored
