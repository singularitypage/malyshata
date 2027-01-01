"""Спрайтовый рендер малышат: кадры из утверждённых листов, без процедурной рисовалки."""
from __future__ import annotations

import math
from collections import OrderedDict

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap

from . import graphics
from .cat_style import STYLES
from .config import asset_path

# Общий холст и опорная точка для всех цветов/кадров. Для сидения и ходьбы это
# середина между лапами на полу, для переката — точка щёчки (кадры 3–6).
SPRITE_W = 280
SPRITE_H = 208
# HD-кадры из наборов Malyshata-Original-HD / Malyshata-Pled сделаны с шагом 4×.
# На экранах с масштабом больше 100% они уменьшаются до физических пикселей
# устройства, поэтому котик остаётся того же размера, но выглядит чётче.
HD_SCALE = 4
PIVOT_X = 112
PIVOT_Y = 184
WALK_FRAME_SECONDS = 0.12
WALK_SPEED = 91.7
BELLY_ROLL_SECONDS = 0.8
BELLY_FRAME_CUTS = (0.12, 0.24, 0.37, 0.50, 0.80)
SLEEP_BREATH_PERIOD = 2.8
FAST_FRAME_SECONDS = 0.06
# Еда: кадр 1 — взгляд на корм, затем цикл 2→3→4→5→4→5; кадр 6 — один раз в конце.
EAT_SCALE = 0.70
EAT_MOUTH_SRC = (48.0, -4.0)  # кадр 3: язык правее опоры лап и на 4 px выше неё
EAT_MOUTH_DX = EAT_MOUTH_SRC[0] * EAT_SCALE
EAT_MOUTH_DY = EAT_MOUTH_SRC[1] * EAT_SCALE
EAT_FRAME_SECONDS = 0.14
EAT_BITE_SECONDS = 0.22
EAT_FINISH_SECONDS = 0.14
EAT_LOOP_FRAMES = (2, 3, 4, 5, 4, 5)
# Перетягивание: 6 кадров по кругу. Кадры 1 и 4 — широкий упор, стоят дольше.
PULL_SCALE = 0.78
PULL_FRAME_SECONDS = (0.18, 0.12, 0.12, 0.18, 0.12, 0.12)
PULL_STEP_SRC = 26.0  # длина короткого шага в исходных пикселях листа
PULL_STEP = PULL_STEP_SRC * PULL_SCALE
# Видимый кончик верёвочки на каждом кадре: (вперёд от опоры, высота над лапами).
PULL_ROPE_TIP_SRC = ((118.0, -58.5), (108.0, -59.0), (117.0, -59.5),
                     (124.0, -58.0), (118.0, -59.5), (123.0, -59.0))
PULL_ROPE_TIPS = tuple((dx * PULL_SCALE, dy * PULL_SCALE) for dx, dy in PULL_ROPE_TIP_SRC)

# Перетаскивание за шкирку: 6 кадров висящего котика на собственном холсте (см. tools/build_kitten_sprites.py).
# Якорь — загривок (верх головы по центру мордочки); положительный drag_angle уводит тельце вправо.
DRAG_FRAMES = 6
DRAG_W = 320
DRAG_H = 232
DRAG_ANCHOR_X = 168
DRAG_ANCHOR_Y = 64
DRAG_FEET_DY = 158.0  # от якоря вниз до самой нижней лапы/низа кадра (для мягкой посадки)
# Новые прогулки: ракурс задаётся cat.walk_dir; пустая строка — старые кадры walk_1..4.
WALK_DIRS = ('front', 'front_side', 'side', 'back')

INK = QColor('#3d261c')
WALK_LIKE = ('walk', 'to_food', 'to_water', 'to_tv', 'leave', 'pull_card', 'chase_cursor',
             'flee', 'fetch_card', 'drag_icon')
FAST_LIKE = ('chase_cursor', 'flee', 'fetch_card')


def pull_frame_index(state_t: float) -> int:
    st = max(0.0, float(state_t)) % sum(PULL_FRAME_SECONDS)
    for i, dur in enumerate(PULL_FRAME_SECONDS):
        if st < dur:
            return i
        st -= dur
    return len(PULL_FRAME_SECONDS) - 1


def drag_frame_index(drag_phase: float) -> int:
    """Номер кадра 0..5 по непрерывной фазе 0..6: целая часть, по кругу."""
    return int(math.floor(float(drag_phase))) % DRAG_FRAMES


def _style_key(cat) -> str:
    return getattr(getattr(cat, 'style', None), 'key', STYLES[0].key)


class PixelCatArt:
    """Лениво читает готовые PNG-кадры из assets/kittens_remaster (и HD-наборов) и кэширует QPixmap.

    Кэш ограничен 128 кадрами игрового размера (около 30 МБ). При масштабе
    экрана больше 100% читаются HD-кадры 4× и уменьшаются под физические пиксели
    устройства; лимит кэша при этом автоматически снижается, чтобы не копить
    сотни мегабайт. Активные кадры текущих поз остаются в кэше.
    """

    def __init__(self, max_entries: int = 128):
        # Ключ включает вариант набора: обычный котик или пледик.
        self._cache: OrderedDict[tuple[str, str, str], QPixmap] = OrderedDict()
        self.max_entries = max_entries
        self.hits = 0
        self.misses = 0
        self._normal_root = asset_path('kittens_remaster')
        self._blanket_root = asset_path('kittens_blanket')
        self._normal_hd_root = asset_path('kittens_hd')
        self._blanket_hd_root = asset_path('kittens_blanket_hd')
        self._display_scale = 1.0

    def set_display_scale(self, scale: float) -> None:
        """Масштаб экрана (1.0, 1.25, 2.0…). При изменении кэш пересобирается."""
        scale = max(1.0, float(scale or 1.0))
        if abs(scale - self._display_scale) < 1e-4:
            return
        self._display_scale = scale
        self._cache.clear()

    @property
    def display_scale(self) -> float:
        return self._display_scale

    def _cache_limit(self) -> int:
        # HD-кадр в 16 раз тяжелее игрового; на 2× экране держим 32 кадра,
        # а не 128, чтобы память оставалась в разумных пределах.
        if self._display_scale <= 1.0:
            return self.max_entries
        return max(24, int(self.max_entries / (self._display_scale ** 2)))

    def _scale_hd(self, pm: QPixmap) -> QPixmap:
        """Уменьшить HD-кадр (4×) под физические пиксели экрана и задать DPR.

        Логический размер остаётся игровым (280×208 и т. п.), поэтому все
        координаты, якоря и точки нажатия менять не нужно.
        """
        logical_w = pm.width() / HD_SCALE
        logical_h = pm.height() / HD_SCALE
        target_w = max(1, int(round(logical_w * self._display_scale)))
        target_h = max(1, int(round(logical_h * self._display_scale)))
        if (target_w, target_h) != (pm.width(), pm.height()):
            pm = pm.scaled(target_w, target_h, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        if logical_w > 0:
            pm.setDevicePixelRatio(target_w / logical_w)
        return pm

    # ---------------------------------------------------------------- выбор кадра
    def _walk_frame(self, cat, fast: bool = False) -> str:
        sec = FAST_FRAME_SECONDS if fast else WALK_FRAME_SECONDS
        idx = int(float(getattr(cat, 'state_t', 0.0)) / sec) % 4
        walk_dir = getattr(cat, 'walk_dir', '') or ''
        if walk_dir in WALK_DIRS:
            return f'walk_{walk_dir}_{idx + 1}'
        return f'walk_{idx + 1}'

    def _drag_frame(self, cat) -> str:
        return f'drag_{drag_frame_index(getattr(cat, "drag_phase", 0.0)) + 1}'

    def _eat_frame(self, cat) -> str:
        # Финальный кадр 6 (облизывает носик) показывается один раз после еды.
        if getattr(cat, 'eat_finishing', False):
            return 'eat_6'
        st = max(0.0, float(getattr(cat, 'state_t', 0.0)))
        if st < EAT_FRAME_SECONDS:
            return 'eat_1'
        st -= EAT_FRAME_SECONDS
        total = sum(EAT_BITE_SECONDS if f == 3 else EAT_FRAME_SECONDS for f in EAT_LOOP_FRAMES)
        st %= total
        for frame in EAT_LOOP_FRAMES:
            dur = EAT_BITE_SECONDS if frame == 3 else EAT_FRAME_SECONDS
            if st < dur:
                return f'eat_{frame}'
            st -= dur
        return 'eat_5'

    def _pull_frame(self, cat) -> str:
        return f'pull_{pull_frame_index(getattr(cat, "state_t", 0.0)) + 1}'

    def _belly_frame(self, cat, t: float) -> str:
        st = float(getattr(cat, 'state_t', 0.0))
        # Шестой кадр (зажмуренные глаза) — только когда уже показано пузико и его гладят.
        if st >= BELLY_ROLL_SECONDS and t < float(getattr(cat, 'pet_until', -1.0)):
            return 'belly_6'
        for i, cut in enumerate(BELLY_FRAME_CUTS):
            if st < cut:
                return f'belly_{i + 1}'
        # После 0.8 с — пауза на пятом кадре до конца состояния «пузико».
        return 'belly_5'

    def frame_name(self, cat, t: float) -> str:
        mode = getattr(cat, 'mode', 'sit')
        if mode == 'dragging':
            return self._drag_frame(cat)
        if mode == 'belly':
            return self._belly_frame(cat, t)
        if mode == 'sleep':
            seed = float(getattr(cat, 'seed', 0.0))
            phase = ((t + seed * 0.137) % SLEEP_BREATH_PERIOD) / SLEEP_BREATH_PERIOD * math.tau
            level = int(round(1.0 + math.sin(phase)))  # 0..2, едва заметный подъём спинки
            return 'sleep' if level <= 0 else f'sleep_breath_{level}'
        if mode == 'eat':
            return self._eat_frame(cat)
        if mode in ('pull_card', 'drag_icon', 'return_icon'):
            # Значки котики тоже тянут за верёвочку: те же шесть кадров упора и шага.
            return self._pull_frame(cat)
        if mode == 'chase_toy':
            stage = getattr(cat, 'toy_stage', '')
            if stage in ('crouch', 'jump', 'land'):
                return stage
            return self._walk_frame(cat, fast=True)
        if mode in WALK_LIKE:
            return self._walk_frame(cat, fast=(mode in FAST_LIKE))
        if mode == 'landing':
            return 'land'  # мягкая посадка после переноски: статичный кадр приземления
        if mode == 'sit':
            front = t < float(getattr(cat, 'look_front_until', -1.0))
            base = 'sit_front' if front else 'sit_quarter'
            if t < float(getattr(cat, 'blink_until', -1.0)):
                return base + '_blink'
            return base
        if mode == 'curious':
            return 'sit_profile'
        if mode in ('drink', 'sniff_icon'):
            return 'crouch'
        if mode == 'joy':
            return 'jump'
        if mode == 'wake':
            return 'sit_front'
        return 'sit_quarter'

    # ---------------------------------------------------------------- спрайты
    def _pixmap(self, style_key: str, frame: str, variant: str = 'remaster') -> QPixmap:
        key = (variant, style_key, frame)
        pm = self._cache.get(key)
        if pm is None:
            if variant == 'blanket':
                base_root, hd_root = self._blanket_root, self._blanket_hd_root
            else:
                base_root, hd_root = self._normal_root, self._normal_hd_root
            use_hd = self._display_scale > 1.0 and not graphics.pixel_filter_enabled()
            path = (hd_root if use_hd else base_root) / style_key / f'{frame}.png'
            if use_hd and not path.is_file():
                use_hd = False
                path = base_root / style_key / f'{frame}.png'
            pm = QPixmap(str(path))
            if pm.isNull():
                raise FileNotFoundError(f'Нет спрайта {path}')
            if use_hd:
                pm = self._scale_hd(pm)
            elif graphics.pixel_filter_enabled():
                pm = graphics.pixelate_pixmap(pm)
            self.misses += 1
            self._cache[key] = pm
            limit = self._cache_limit()
            while len(self._cache) > limit:
                self._cache.popitem(last=False)
        else:
            self.hits += 1
            self._cache.move_to_end(key)
        return pm

    def sprite(self, cat, t: float) -> QPixmap:
        frame = self.frame_name(cat, t)
        return self._pixmap(_style_key(cat), frame, self._variant(cat, frame))

    def _variant(self, cat, frame: str) -> str:
        """Один и тот же скин для всех кадров, включая сон и прыжки."""
        if getattr(cat, 'blanket', False):
            return 'blanket'
        return 'remaster'

    def variant_for(self, cat, frame: str) -> str:
        """Публичный вариант для оверлея и тестов: remaster / blanket."""
        return self._variant(cat, frame)

    # ---------------------------------------------------------------- рисуем котика
    def draw(self, p: QPainter, cat, t: float) -> None:
        if getattr(cat, 'mode', '') == 'dragging':
            self._draw_dragging(p, cat)
            return
        paint_pixel_shadow(p, cat)
        pm = self.sprite(cat, t)
        cx = int(round(cat.x))
        top = int(round(cat.y + getattr(cat, 'hop_offset', 0.0))) - PIVOT_Y
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                        not graphics.pixel_filter_enabled())
        if getattr(cat, 'facing', 1) < 0:
            p.translate(cx, 0)
            p.scale(-1.0, 1.0)
            p.drawPixmap(-PIVOT_X, top, pm)
        else:
            p.drawPixmap(cx - PIVOT_X, top, pm)
        p.restore()

    def _draw_dragging(self, p: QPainter, cat) -> None:
        """Котик висит на курсоре: поворот вокруг загривка и плавный кроссфейд кадров."""
        phase = float(getattr(cat, 'drag_phase', 0.0) or 0.0)
        cycle = math.floor(phase)
        frac = phase - cycle
        i = int(cycle) % DRAG_FRAMES
        style = _style_key(cat)
        variant = self._variant(cat, f'drag_{i + 1}')
        first = self._pixmap(style, f'drag_{i + 1}', variant)
        second = self._pixmap(style, f'drag_{(i + 1) % DRAG_FRAMES + 1}', variant) if frac > 1e-6 else None
        ax = float(getattr(cat, 'drag_anchor_x', getattr(cat, 'x', 0.0)))
        ay = float(getattr(cat, 'drag_anchor_y', getattr(cat, 'y', 0.0)))
        # QPainter.rotate(+deg) в экранных координатах (y вниз) вращает по часовой стрелке: тело,
        # висящее ниже якоря, ушло бы влево. Поэтому для drag_angle > 0 (вправо) знак отрицательный.
        angle_deg = -math.degrees(float(getattr(cat, 'drag_angle', 0.0) or 0.0))
        p.save()
        try:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                            not graphics.pixel_filter_enabled())
            p.translate(ax, ay)
            p.rotate(angle_deg)
            if second is None:
                p.drawPixmap(-DRAG_ANCHOR_X, -DRAG_ANCHOR_Y, first)
            else:
                p.setOpacity(1.0 - frac)
                p.drawPixmap(-DRAG_ANCHOR_X, -DRAG_ANCHOR_Y, first)
                p.setOpacity(frac)
                p.drawPixmap(-DRAG_ANCHOR_X, -DRAG_ANCHOR_Y, second)
        finally:
            p.restore()


_ART = PixelCatArt()


def set_pixel_filter(enabled: bool) -> None:
    """Включить/выключить пиксельный фильтр спрайтов; кэш пересоберётся сам."""
    graphics.set_pixel_filter(enabled)
    _ART._cache.clear()


def set_display_scale(scale: float) -> None:
    """Сообщить рендеру масштаб экрана: на HiDPI включатся HD-кадры 4×."""
    _ART.set_display_scale(scale)


def display_scale() -> float:
    return _ART.display_scale


def draw_pixel_cat(p: QPainter, cat, t: float) -> None:
    _ART.draw(p, cat, t)


def pixel_cat_pixmap(cat, t: float) -> QPixmap:
    return _ART.sprite(cat, t)


def paint_pixel_shadow(p: QPainter, cat) -> None:
    """Ступенчатая пиксельная тень под новым спрайтом."""
    mode = getattr(cat, 'mode', '')
    if mode == 'dragging':
        return  # висящего на курсоре котика не «прибиваем» тенью к старой точке пола
    cx = int(round(cat.x))
    cy = int(round(cat.y + 3))
    lift = max(0.0, -float(getattr(cat, 'hop_offset', 0.0)))
    if mode == 'sleep':
        rows = ((-8, 42, 18), (-6, 58, 24), (-4, 70, 32), (-2, 76, 38),
                (0, 70, 42), (2, 56, 32), (4, 36, 24))
    elif mode == 'belly':
        rows = ((-8, 58, 18), (-6, 80, 26), (-4, 98, 34), (-2, 110, 38),
                (0, 108, 42), (2, 86, 32), (4, 56, 24))
    else:
        rows = ((-6, 20, 20), (-4, 30, 30), (-2, 36, 40), (0, 36, 52),
                (2, 28, 36), (4, 18, 22))
    shrink = max(0.35, 1.0 - lift / 60.0)
    # У переката центр тяжести пузика сдвинут вправо от опорной щёчки (или влево при развороте).
    shadow_cx = cx + (53 if getattr(cat, 'facing', 1) >= 0 else -53) if mode == 'belly' else cx
    p.save(); p.setPen(Qt.PenStyle.NoPen)
    for dy, half_w, alpha in rows:
        w = max(4, int(half_w * shrink))
        p.setBrush(QColor(62, 43, 32, alpha))
        p.drawRect(shadow_cx - w, cy + dy, w * 2, 2)
    p.restore()


# 5×5 пиксельные буквы Z для сна
_Z_GLYPH = ((1, 1, 1, 1, 1), (0, 0, 0, 1, 0), (0, 0, 1, 0, 0), (0, 1, 0, 0, 0), (1, 1, 1, 1, 1))


def paint_pixel_zzz(p: QPainter, cat, t: float) -> None:
    if getattr(cat, 'mode', '') != 'sleep':
        return
    seed = float(getattr(cat, 'seed', 0.0))
    p.save(); p.setPen(Qt.PenStyle.NoPen)
    for i in range(3):
        ph = (t * 0.50 + i / 3.0 + seed * 0.07) % 1.0
        alpha = int(228 * min(1.0, (1.0 - ph) * 2.2) * min(1.0, ph * 5.0))
        if alpha <= 0: continue
        block = 2 if i == 0 else (3 if i == 1 else 2)
        fx = cat.x + 45.0 + math.sin(ph * 5.2 + i * 1.7 + seed) * 8.0 + (10.0 + 10.0 * i) * ph
        fy = cat.y - 88.0 - ph * 44.0 - i * 3.0
        p.setBrush(QColor(INK.red(), INK.green(), INK.blue(), alpha))
        gx = int(round(fx / 2.0)) * 2; gy = int(round(fy / 2.0)) * 2
        for ry, row in enumerate(_Z_GLYPH):
            for rx, on in enumerate(row):
                if on: p.drawRect(gx + rx * block, gy + ry * block, block, block)
    p.restore()


def paint_pixel_heart(p: QPainter, cx: float, cy: float, size: float = 8.0, color: QColor | str = '#ff9fbb') -> None:
    pat = ((0, 1, 1, 0, 1, 1, 0), (1, 1, 1, 1, 1, 1, 1), (1, 1, 1, 1, 1, 1, 1),
           (0, 1, 1, 1, 1, 1, 0), (0, 0, 1, 1, 1, 0, 0), (0, 0, 0, 1, 0, 0, 0))
    u = max(1.0, float(size) / 7.0)
    p.save(); p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(color))
    x0 = cx - 3.5 * u; y0 = cy - 3.0 * u
    for ry, row in enumerate(pat):
        for rx, on in enumerate(row):
            if on: p.drawRect(int(round(x0 + rx * u)), int(round(y0 + ry * u)), int(round(u)), int(round(u)))
    p.restore()


def pixel_cat_rope_tip(cat, t: float) -> tuple[float, float] | None:
    """Мировая точка видимого кончика верёвочки текущего кадра (для продления до фото)."""
    if getattr(cat, 'mode', '') not in ('pull_card', 'drag_icon', 'return_icon'):
        return None
    dx, dy = PULL_ROPE_TIPS[pull_frame_index(getattr(cat, 'state_t', 0.0))]
    facing = 1 if getattr(cat, 'facing', 1) >= 0 else -1
    return (float(cat.x) + facing * dx,
            float(cat.y) + float(getattr(cat, 'hop_offset', 0.0)) + dy)


__all__ = ['PixelCatArt', 'draw_pixel_cat', 'pixel_cat_pixmap', 'paint_pixel_shadow',
           'paint_pixel_zzz', 'paint_pixel_heart', 'SPRITE_W', 'SPRITE_H', 'PIVOT_X', 'PIVOT_Y',
           'DRAG_FRAMES', 'DRAG_W', 'DRAG_H', 'DRAG_ANCHOR_X', 'DRAG_ANCHOR_Y', 'DRAG_FEET_DY',
           'WALK_DIRS', 'WALK_LIKE', 'FAST_LIKE', 'drag_frame_index',
           'WALK_FRAME_SECONDS', 'WALK_SPEED', 'BELLY_ROLL_SECONDS', 'EAT_SCALE', 'EAT_MOUTH_SRC',
           'EAT_MOUTH_DX', 'EAT_MOUTH_DY', 'EAT_FRAME_SECONDS', 'EAT_BITE_SECONDS',
           'EAT_FINISH_SECONDS', 'EAT_LOOP_FRAMES', 'PULL_SCALE', 'PULL_FRAME_SECONDS',
           'PULL_STEP_SRC', 'PULL_STEP', 'PULL_ROPE_TIP_SRC', 'PULL_ROPE_TIPS',
           'pull_frame_index', 'pixel_cat_rope_tip', 'INK', 'set_pixel_filter',
           'set_display_scale', 'display_scale', 'HD_SCALE']
