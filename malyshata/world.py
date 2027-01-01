"""Мир малышат: конечный автомат поведения, миски, рыбка, открытки и частицы."""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

from PySide6.QtCore import QPointF, QRectF

from .cat_style import CatStyle, MAX_CATS, STYLES, style_for_key, style_for_slot
from .pixel_art import (EAT_FINISH_SECONDS, EAT_MOUTH_DX, EAT_MOUTH_DY, PULL_FRAME_SECONDS,
                        PULL_STEP, WALK_SPEED as KITTEN_WALK_SPEED, pull_frame_index)


from .developer import DEV_CATS_HARD_LIMIT
from .moments import MOMENTS, ROMANTIC_QUOTES
from .speech import (CALL_LINES, CURIOUS_LINES, FEED_REQUEST_LINES, FINISH_LINES, JOY_LINES,
                     OBSERVE_LINES, PET_SOUNDS, PULL_LINES, SASHA_PRAISE, SWEET_LINES, TANYA_PRAISE,
                     TENDER_LINES, WATER_REQUEST_LINES)


def moscow_hour() -> int:
    """Текущий час по Москве (UTC+3, без перевода часов)."""
    return int(time.gmtime(time.time() + 3 * 3600).tm_hour)


def moscow_minutes() -> int:
    """Текущие минуты от полуночи по Москве (UTC+3, без перевода часов)."""
    tm = time.gmtime(time.time() + 3 * 3600)
    return int(tm.tm_hour) * 60 + int(tm.tm_min)

CARD_W = 420.0
CARD_H = 552.0
PULL_GAP = 100.0
PULL_STRAIN_SECONDS = 0.7
CARD_ACTIVE_PHASES = ('fetch', 'straining', 'pulling', 'returning')
# Если по открытке столько секунд не кликали, котик уносит её обратно.
CARD_IDLE_RETURN_SECONDS = 30.0
# Верх корма/печенья в центре существующей миски относительно bowl.y.
BOWL_FOOD_TOP = -34.0
TOY_CROUCH_SECONDS = 0.15
TOY_JUMP_SECONDS = 0.30
TOY_LAND_SECONDS = 0.22

# Экономика малышат: цены на досыпку миски и ТВ-кровать.
REFILL_COSTS = {'food': 10, 'treat': 20, 'water': 5}
TV_BED_COST = 150
BLANKET_COST = 5
COINS_PER_FISHING_CAT_SECOND = 1


def _coins_word(n: int) -> str:
    """Правильная форма слова «малышарик» для числа."""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return 'малышарик'
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return 'малышарика'
    return 'малышариков'
# Физика подвешивания: тело — пружинный маятник с затуханием.
DRAG_MAX_ANGLE = 0.42
DRAG_REF_VX = 900.0
DRAG_OMEGA = 5.4
DRAG_ZETA = 0.22
DRAG_LANDING_SECONDS = 0.28
LEAVE_EDGE = 170.0
# После того как зрителя вытащили из ТВ-кровати, другой котик может прийти почти сразу.
TV_REASSIGN_AFTER_PULL = 1.5
# Воровство значков за верёвку: котик отходит от ярлыка на это расстояние и тянет его задом наперёд.
ICON_THIEF_STANDOFF = 135.0
ICON_THIEF_DRAG_SPEED = 44.0
ICON_THIEF_RETURN_SPEED = 66.0

def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def _dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def _blink_gap(seed: float, count: int) -> float:
    """Нерегулярная пауза между морганиями в диапазоне 3–6 секунд."""
    h = math.sin(seed * 12.9898 + (count + 1) * 78.233) * 43758.5453
    return 3.0 + 3.0 * (h - math.floor(h))


@dataclass
class Cat:
    id: int
    style: CatStyle
    seed: float
    x: float
    y: float
    scale: float = 1.0
    facing: int = 1
    mode: str = "sit"
    state_t: float = 0.0
    state_dur: float = 0.0
    phase: float = 0.0
    target_x: float = 0.0
    target_y: float = 0.0
    hop_offset: float = 0.0
    next_think: float = 0.0
    sleep_until: float = 0.0
    sleep_on_icon: bool = False
    sleep_key: tuple[int, int] | None = None
    sleep_bed_id: int | None = None
    next_belly_at: float = 0.0
    pet_until: float = -1.0
    sparkle_until: float = -1.0
    groom_until: float = -1.0
    bowl_id: int | None = None
    bowl_side: int = 0
    eat_finishing: bool = False
    pull_frame: int = 0
    pull_wait_finish: bool = False
    chase_offset: tuple[float, float] = (0.0, 0.0)
    chase_kind: str = "play"
    pending: str = ""
    flee_from: tuple[float, float] = (0.0, 0.0)
    pounce_start: float = -99.0
    pounce_until: float = -99.0
    toy_cd: float = -99.0
    next_dust: float = 0.0
    next_joy_heart: float = 0.0
    step_phase: int = -1
    walk_speed: float = 66.0
    alert_until: float = 0.0
    last_say: float = -99.0
    last_pet: float = -99.0
    look_front_until: float = -1.0
    blink_until: float = -1.0
    next_blink_at: float = 0.0
    blink_count: int = 0
    toy_stage: str = ''
    toy_stage_start: float = -99.0
    curious_icon: int | None = None
    carrying_icon: int | None = None
    # Индивидуальный характер (0…1): энергия, любопытство, общительность,
    # игривость и ленивость. Он слегка меняет веса решений, поэтому котики
    # с одинаковыми настройками ведут себя по-разному.
    trait_energy: float = 0.5
    trait_curiosity: float = 0.5
    trait_sociability: float = 0.5
    trait_playfulness: float = 0.5
    trait_laziness: float = 0.5
    recent_activities: list[str] = field(default_factory=list)
    # Верёвочное воровство значков: последний украденный ярлык, текущий возврат и
    # стартовые точки, от которых считается сдвиг значка вместе с котиком.
    stolen_icon: int | None = None
    returning_icon: int | None = None
    icon_drag_from: tuple[float, float] | None = None
    icon_cat_from: tuple[float, float] | None = None
    # Новые состояния: направление ходьбы (''/front/front_side/side/back),
    # физика подвешивания и привязка к ТВ-кровати.
    walk_dir: str = ''
    drag_anchor_x: float = 0.0
    drag_anchor_y: float = 0.0
    drag_angle: float = 0.0
    drag_ang_vel: float = 0.0
    drag_phase: float = 0.0
    leave_dir: int = 0
    tv_bed_id: int | None = None
    # Куда положим котика после мягкой посадки: на лежанку или к ТВ.
    drop_bed_id: int | None = None
    drop_tv_id: int | None = None
    # Пледик меняет только внешний вид и сохраняется при смене занятия.
    blanket: bool = False
    # Котик выходит из-за бокового края или возвращается после уноса открытки.
    # Пока флаг стоит, его нельзя прижимать к границам кадра.
    entering: bool = False
    card_return_x: float = 0.0
    card_return_y: float = 0.0
    # Просьба к Тане покормить или попоить: kind (food/water) и время, пока она в силе.
    care_request: str = ''
    care_request_until: float = 0.0

    @property
    def name(self) -> str:
        return self.style.name


@dataclass
class Bowl:
    id: int
    kind: str  # food | water
    x: float
    y: float
    amount: float = 1.0
    born: float = 0.0
    last_used: float = 0.0
    empty_at: float | None = None
    pop: float = 1.0
    ripple_phase: float = 0.0


@dataclass
class Bed:
    id: int
    x: float
    y: float
    owner_id: int | None = None
    born: float = 0.0


@dataclass
class TvBed:
    """Телевизор с уютной кроватью: котик лежит в ней и смотрит ретро-ТВ."""
    id: int
    x: float
    y: float
    watcher_id: int | None = None
    last_watcher_id: int | None = None
    born: float = 0.0
    next_at: float = 0.0
    price_paid: int = 0  # сколько малышариков заплатили при покупке — вернётся при удалении


@dataclass
class Particle:
    kind: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    life: float = 1.0
    max_life: float = 1.0
    size: float = 12.0
    color: str = "#ff8fa9"
    rot: float = 0.0
    vr: float = 0.0
    gravity: float = 0.0
    text: str = ""


@dataclass
class CardState:
    phase: str  # fetch | straining | pulling | settled | closing | returning
    x: float
    y: float
    w: float
    h: float
    target_x: float
    target_y: float
    quote_idx: int
    side: int  # +1 — приезжает справа, -1 — слева
    carrier_id: int
    state_t: float = 0.0
    settle_t: float = -1.0
    closing_t: float = 0.0
    bounce: float = 0.0
    flip_t: float = 0.0
    hover_close: bool = False
    base_w: float = CARD_W
    base_h: float = CARD_H
    last_touch_t: float = 0.0

    def rect(self) -> QRectF:
        return QRectF(self.x, self.y, self.w, self.h)


def cat_hit_shape(cat: Cat, tv_beds=()) -> tuple[float, float, float, float]:
    """Центр и полуоси эллипса, по которому котик ловит курсор и клики."""
    s = cat.scale
    if cat.mode == 'dragging':
        return cat.drag_anchor_x, cat.drag_anchor_y + 80.0 * s, 98.0 * s, 132.0 * s
    if cat.mode == 'watch_tv':
        bed = next((b for b in tv_beds if b.id == cat.tv_bed_id), None)
        if bed is None:
            return cat.x, cat.y - 70 * s, 78 * s, 78 * s
        # Зритель лежит в левой части сценки; правую занимает телевизор —
        # за него удобно тащить саму кроватку, не задевая котика.
        return bed.x - 34.0 * s, bed.y - 62.0 * s, 58.0 * s, 70.0 * s
    if cat.mode == 'sleep':
        return cat.x, cat.y - 55 * s, 76 * s, 62 * s
    if cat.mode == 'eat':
        return cat.x, cat.y - 62 * s, 80 * s, 68 * s
    if cat.mode == 'drink':
        return cat.x + cat.facing * 18 * s, cat.y - 45 * s, 62 * s, 55 * s
    if cat.mode == 'belly':
        return cat.x + cat.facing * 55.0 * s, cat.y - 52.0 * s, 104.0 * s, 58.0 * s
    if cat.mode in ('sit', 'wake', 'groom', 'curious'):
        return cat.x, cat.y - 70 * s, 70 * s, 80 * s
    return cat.x, cat.y - 70 * s, 58 * s, 82 * s


class World:
    """Вся логика без привязки к окнам. Время — в секундах, координаты — локальные."""

    def __init__(self, *, width: float, height: float, icon_anchors: Iterable[tuple[float, float]] = (),
                 cat_count: int = 3, rng_seed: int | None = None,
                 cursor_chase: bool = True, auto_cards: bool = True,
                 icon_names: Iterable[str] | None = None,
                 icon_curiosity: int = 55, icon_mischief: int = 4,
                 icon_stealing: bool = True, wallet: int = 0,
                 unlimited_cats: bool = False, power_saving: bool = False,
                 night_schedule: bool = True, fishing_spares_sleeping: bool = True,
                 hour_provider: Optional[Callable[[], int]] = None,
                 sleep_start: int = 60, sleep_end: int = 540,
                 clock_provider: Optional[Callable[[], int]] = None):
        self.W = float(width)
        self.H = float(height)
        self.bounds = QRectF(0, 0, self.W, self.H)
        self.rng = random.Random(rng_seed if rng_seed is not None else 20261226)
        self.t = 0.0
        self._next_id = 1
        self.cats: list[Cat] = []
        self.bowls: list[Bowl] = []
        self.beds: list[Bed] = []
        self.tv_beds: list[TvBed] = []
        self.away_cats: list[Cat] = []
        self._bowl_reminders: list[tuple[float, int, int]] = []
        self.wallet = max(0, int(wallet))
        self.power_saving = bool(power_saving)
        self.night_schedule = bool(night_schedule)
        # Удочка может не поднимать сонь: они присоединятся, когда проснутся сами.
        self.fishing_spares_sleeping = bool(fishing_spares_sleeping)
        # Провайдер часа нужен для тестов и расписания сна; без него считается день.
        self.hour_provider = hour_provider
        # Провайдер минут от полуночи (по Москве) — точное расписание сна.
        self.clock_provider = clock_provider
        self.sleep_start = int(sleep_start) % 1440
        self.sleep_end = int(sleep_end) % 1440
        self._phrase_history: dict[int, list[str]] = {}
        self.wallet_callback = None
        self._fish_income = 0.0
        self.dragged_cat_id: int | None = None
        self.hold_bowl_id: int | None = None
        self.bowl_drag_dx = 0.0
        self.bowl_drag_dy = 0.0
        self.hold_tv_id: int | None = None
        self.tv_drag_dx = 0.0
        self.tv_drag_dy = 0.0
        self.hold_bed_id: int | None = None
        self.bed_drag_dx = 0.0
        self.bed_drag_dy = 0.0
        self.particles: list[Particle] = []
        self.card: CardState | None = None
        names = list(icon_names) if icon_names is not None else []
        self.icon_anchors: list[tuple[float, float]] = []
        self.icon_names: list[str] = []
        for j, (x, y) in enumerate(icon_anchors):
            if 56 <= x <= self.W - 56 and 90 <= y <= self.H - 116:
                self.icon_anchors.append((float(x), float(y)))
                self.icon_names.append(str(names[j]) if j < len(names) else '')
        self._initial_icon_anchors = list(self.icon_anchors)
        self.icon_curiosity = int(_clamp(icon_curiosity, 0, 100))
        self.icon_mischief = int(_clamp(icon_mischief, 0, 100))
        self.icon_stealing = bool(icon_stealing)
        self._last_curious_icon = -1
        self.on_icon_moved = None  # app подключает сюда перенос настоящего значка
        # app временно снимает привязку значков к сетке, пока котик тащит ярлык
        self.on_icon_drag_state = None
        self._icon_drag_active = False

        self.cursor = QPointF(self.W * 0.5, self.H * 0.55)
        self.prev_cursor = QPointF(self.cursor)
        self.cursor_speed = 0.0
        self.cursor_vx = 0.0
        self.cursor_vy = 0.0
        self.last_cursor_move = -10.0
        self.cursor_chase = bool(cursor_chase)
        self.auto_cards = bool(auto_cards)
        self.fishing = False
        self.fish_pos = QPointF(self.cursor.x() - 50, self.cursor.y() + 62)
        self.fish_vx = 0.0
        self.fish_vy = 0.0
        self.fish_catches = 0
        self.fish_kick_until = -99.0
        self.fish_anchor = QPointF(self.cursor.x() - 50, self.cursor.y() - 18)
        self.next_card_at = 44.0
        self.next_play_at = 10.0
        self.quote_seen: list[int] = []
        self.toast_text = ""
        self.toast_started = -99.0
        self.toast_until = -99.0
        cat_limit = DEV_CATS_HARD_LIMIT if unlimited_cats else MAX_CATS
        self.initial_population = int(_clamp(int(cat_count), 1, cat_limit))
        self._setup_cats(self.initial_population)
        self.next_curiosity_at = 8.0
        self.next_icon_drag_at = (self.rng.uniform(30.0, 55.0) if self.icon_mischief > 0 and self.icon_stealing else 1e12)
        self.next_praise_at = self.rng.uniform(4.0, 7.5)
        self.next_meow_at = 14.0
        self.next_bed_request_at = 30.0
        self.next_care_request_at = self.rng.uniform(70.0, 100.0)
        self.sound_hook = None

    # ------------------------------------------------------------------ bounds
    @property
    def margin_x(self) -> float:
        return 66.0

    @property
    def min_y(self) -> float:
        return 164.0

    @property
    def max_y(self) -> float:
        return self.H - 132.0

    def _safe_rect(self) -> QRectF:
        return QRectF(self.margin_x, self.min_y, max(10.0, self.W - self.margin_x * 2),
                      max(10.0, self.max_y - self.min_y))

    def _clamp_point(self, x: float, y: float, pad: float = 0.0) -> tuple[float, float]:
        return (_clamp(x, self.margin_x + pad, self.W - self.margin_x - pad),
                _clamp(y, self.min_y + pad, self.max_y - pad))

    def _random_point(self, x_lo: float | None = None, x_hi: float | None = None,
                      y_lo: float | None = None, y_hi: float | None = None) -> tuple[float, float]:
        x = self.rng.uniform(self.margin_x + 16 if x_lo is None else x_lo,
                             self.W - self.margin_x - 16 if x_hi is None else x_hi)
        y = self.rng.uniform(self.min_y + 10 if y_lo is None else y_lo,
                             self.max_y - 8 if y_hi is None else y_hi)
        return x, y

    def _card_rect(self) -> QRectF | None:
        if self.card is None or self.card.phase in ('fetch', 'straining'):
            return None
        return self.card.rect()

    def _inside_card_zone(self, x: float, y: float, pad: float = 30.0) -> bool:
        rect = self._card_rect()
        return bool(rect is not None and rect.adjusted(-pad, -pad, pad, pad).contains(QPointF(x, y)))

    # ------------------------------------------------------------------ setup
    def _new_cat(self, style: CatStyle, x: float, y: float, **kw) -> Cat:
        cat = Cat(id=self._next_id, style=style, seed=self.rng.uniform(0.2, 6.0), x=x, y=y, **kw)
        # Характер выводится из личного seed котика и не тратит общий генератор случайностей:
        # так каждый малыш получается особенным, но воспроизводимым в тестах.
        trng = random.Random(f'{style.key}:{cat.seed:.6f}:{cat.id}')
        cat.trait_energy = trng.uniform(0.15, 1.0)
        cat.trait_curiosity = trng.uniform(0.15, 1.0)
        cat.trait_sociability = trng.uniform(0.15, 1.0)
        cat.trait_playfulness = trng.uniform(0.15, 1.0)
        cat.trait_laziness = trng.uniform(0.15, 1.0)
        cat.next_blink_at = self.t + _blink_gap(cat.seed, 0)
        self._next_id += 1
        self.cats.append(cat)
        return cat

    def total_cat_count(self) -> int:
        """Всего котиков, включая ушедших гулять за краем экрана."""
        return len(self.cats) + len(self.away_cats)

    def _used_style_keys(self) -> set[str]:
        return {c.style.key for c in (*self.cats, *self.away_cats)}

    def _next_unused_style(self) -> CatStyle:
        used = self._used_style_keys()
        for slot in range(len(STYLES)):
            st = style_for_slot(slot)
            if st.key not in used:
                return st
        return style_for_slot(self.total_cat_count())

    def _release_tv(self, cat: Cat, delay: float | None = None) -> None:
        """Освободить ТВ-кровать. delay — пауза до прихода следующего зрителя."""
        if cat.tv_bed_id is not None:
            for bed in self.tv_beds:
                if bed.id == cat.tv_bed_id and bed.watcher_id == cat.id:
                    bed.watcher_id = None
                    bed.last_watcher_id = cat.id
                    wait = self.rng.uniform(7.0, 15.0) if delay is None else max(0.0, float(delay))
                    bed.next_at = max(bed.next_at, self.t + wait)
                    break
            cat.tv_bed_id = None

    def _begin_entering(self, cat: Cat, target_x: float, target_y: float, *, pending: str = '') -> None:
        """Вывести котика из-за бокового края и довести до точки внутри экрана."""
        min_target_y = 90.0 if pending == 'sleep' else self.min_y + 8.0
        target_x = _clamp(target_x, self.margin_x + 24.0, self.W - self.margin_x - 24.0)
        target_y = _clamp(target_y, min_target_y, self.max_y - 8.0)
        from_left = target_x <= self.W / 2.0
        cat.mode = 'walk'
        cat.entering = True
        cat.pending = pending
        cat.target_x, cat.target_y = target_x, target_y
        cat.x = -LEAVE_EDGE if from_left else self.W + LEAVE_EDGE
        cat.y = _clamp(target_y + self.rng.uniform(-24.0, 24.0), min_target_y, self.max_y - 8.0)
        cat.facing = 1 if from_left else -1
        cat.state_t = 0.0
        cat.phase = 0.0
        cat.step_phase = -1
        cat.walk_dir = 'side'
        cat.hop_offset = 0.0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.pull_frame = 0
        cat.pull_wait_finish = False
        cat.next_think = 0.0

    def _setup_cats(self, count: int) -> None:
        # Все малыши приходят с бокового края, а не появляются на столе мгновенно.
        # Первая кошечка по пути ищет лежанку или место рядом с другими — без значков.
        c0 = self._new_cat(style_for_slot(0), self.W * 0.22, self.min_y + 70, mode='walk')
        spot = self._pick_sleep_spot(c0)
        if spot is None:
            spot = (self.W * 0.22, self.min_y + 150.0, False, None)
        sx, sy, _on_icon, bed_id = spot
        c0.sleep_bed_id = bed_id
        self._begin_entering(c0, sx, sy, pending='sleep')
        # Вторая приходит и усаживается смотреть по сторонам.
        if count >= 2:
            cx = _clamp(self.W * 0.56, self.margin_x + 40, self.W - self.margin_x - 40)
            cy = _clamp(self.H * 0.57, self.min_y, self.max_y)
            c1 = self._new_cat(style_for_slot(1), cx, cy, mode='walk', facing=-1)
            self._begin_entering(c1, cx, cy)
        # Остальные входят с края и расходятся по столу.
        for slot in range(2, count):
            if slot == 2:
                sx, sy = _clamp(self.W * 0.36, self.margin_x + 50, self.W - self.margin_x - 50), _clamp(self.H * 0.68, self.min_y, self.max_y)
            else:
                sx, sy = self._random_point()
            cat = self._new_cat(style_for_slot(slot), sx, sy, mode='walk')
            self._begin_entering(cat, sx, sy)

    def set_cat_count(self, count: int, *, allow_more: bool = False) -> None:
        """Изменить поголовье. allow_more=True снимает обычный лимит (по числу окрасов)."""
        limit = DEV_CATS_HARD_LIMIT if allow_more else MAX_CATS
        count = int(_clamp(count, 1, limit))
        while self.total_cat_count() < count:
            style = self._next_unused_style()
            x, y = self._random_point(120, self.W - 120, self.min_y + 60, self.max_y - 20)
            cat = self._new_cat(style, x, y, mode='walk', facing=self.rng.choice((-1, 1)))
            # Новый котик приходит с края, а не возникает посреди стола.
            self._begin_entering(cat, x, y, pending='toy' if self.fishing else '')
        while self.total_cat_count() > count:
            if self.away_cats:
                # Сначала убираем тех, кто и так гуляет за экраном, — видимые котики остаются.
                self.away_cats.pop()
            elif self.cats:
                cat = self.cats[-1]
                if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
                    self._cancel_card()
                if self.dragged_cat_id == cat.id:
                    self.dragged_cat_id = None
                self._release_tv(cat)
                self.cats.pop()
                self._burst_sparkles(cat.x, cat.y - 55, 7)

    # ------------------------------------------------------------------ helpers: toast and particles
    def show_toast(self, text: str, seconds: float = 3.8) -> None:
        self.toast_text = text
        self.toast_started = self.t
        self.toast_until = self.t + seconds

    def add_particle(self, kind: str, x: float, y: float, *, vx: float = 0.0, vy: float = 0.0,
                     life: float = 1.0, size: float = 12.0, color: str = "#ff8fa9",
                     gravity: float = 0.0, rot: float = 0.0, vr: float = 0.0,
                     text: str = "") -> Particle:
        p = Particle(kind, x, y, vx, vy, life, life, size, color, rot, vr, gravity, text)
        self.particles.append(p)
        if len(self.particles) > 260:
            self.particles = self.particles[-240:]
        return p

    def _notify_wallet(self) -> None:
        cb = getattr(self, 'wallet_callback', None)
        if cb is None:
            return
        try:
            cb(int(self.wallet))
        except Exception:
            pass

    def add_wallet(self, amount: int, *, notify: bool = True) -> int:
        """Начислить (или списать) малышарики. Возвращает фактическое изменение."""
        before = self.wallet
        self.wallet = max(0, int(self.wallet) + int(amount))
        delta = self.wallet - before
        if delta and notify:
            self._notify_wallet()
        return delta

    def _update_wallet_income(self, dt: float) -> None:
        if not self.fishing:
            self._fish_income = 0.0
            return
        # С удочкой каждый котик компании приносит по 1 малышарику в секунду:
        # 1 котик — 1/с, 2 котика — 2/с и так далее. Ушедшие гулять тоже
        # считаются в компании, поэтому доход не пропадает, пока они вне экрана.
        self._fish_income += dt * COINS_PER_FISHING_CAT_SECOND * self.total_cat_count()
        gained = int(self._fish_income)
        if gained <= 0:
            return
        self._fish_income -= gained
        if self.add_wallet(gained):
            self.add_particle('text', self.fish_pos.x(), self.fish_pos.y() - 26,
                              vx=self.rng.uniform(-4, 4), vy=-34, life=1.0, size=15,
                              text=f'+{gained} {_coins_word(gained)}', color='#b9792a')

    def fishing_income_per_second(self) -> int:
        """Сколько малышариков в секунду приносит удочка при текущей компании."""
        return COINS_PER_FISHING_CAT_SECOND * self.total_cat_count() if self.fishing else 0

    def _burst_hearts(self, x: float, y: float, count: int = 4) -> None:
        cols = ("#ff8fa9", "#ff8fa9", "#ffb1c4", "#f7a0b8", "#ffd0dc", "#ffd97a")
        for i in range(count):
            self.add_particle("heart", x + self.rng.uniform(-22, 22), y + self.rng.uniform(-10, 10),
                             vx=self.rng.uniform(-36, 36), vy=self.rng.uniform(-82, -36),
                             life=self.rng.uniform(0.9, 1.6), size=self.rng.uniform(11, 20),
                             color=self.rng.choice(cols), gravity=-18, rot=self.rng.uniform(-22, 22),
                             vr=self.rng.uniform(-35, 35))

    def _burst_sparkles(self, x: float, y: float, count: int = 6) -> None:
        cols = ("#ffe18b", "#fff1bb", "#fffaf0", "#ffcf8a", "#ffc2d6")
        for i in range(count):
            a = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(35, 110)
            self.add_particle("sparkle", x, y, vx=math.cos(a) * sp, vy=math.sin(a) * sp - 25,
                             life=self.rng.uniform(0.5, 1.0), size=self.rng.uniform(8, 15),
                             color=self.rng.choice(cols), gravity=60, rot=self.rng.uniform(0, 90),
                             vr=self.rng.uniform(-160, 160))

    def _puff(self, x: float, y: float, count: int = 4, color: str = "#eadde2") -> None:
        for i in range(count):
            self.add_particle("puff", x + self.rng.uniform(-10, 10), y + self.rng.uniform(-4, 4),
                             vx=self.rng.uniform(-22, 22), vy=self.rng.uniform(-16, -4),
                             life=self.rng.uniform(0.35, 0.65), size=self.rng.uniform(8, 15),
                             color=color, gravity=-6)

    def _current_hour(self) -> int:
        """Час суток по Москве; без провайдера считается нейтральный день (для тестов)."""
        return self._current_minute() // 60

    def _current_minute(self) -> int:
        """Минуты от полуночи по Москве; без провайдеров — нейтральный полдень."""
        if self.clock_provider is not None:
            try:
                return int(self.clock_provider()) % 1440
            except Exception:
                pass
        if self.hour_provider is not None:
            try:
                return (int(self.hour_provider()) % 24) * 60
            except Exception:
                pass
        return 12 * 60

    def _scheduled_sleep_minutes(self) -> int:
        """Сколько минут расписания сна ещё осталось с текущего момента (0 — не время спать)."""
        start = self.sleep_start % 1440
        end = self.sleep_end % 1440
        if start == end:
            # Одинаковое время — расписание выключено.
            return 0
        now = self._current_minute()
        if start < end:
            return max(0, end - now) if start <= now < end else 0
        # Через полночь: например, с 23:30 до 08:00.
        if now >= start:
            return 1440 - now + end
        if now < end:
            return end - now
        return 0

    def _sleep_seconds_left(self) -> float:
        return float(self._scheduled_sleep_minutes() * 60)

    def _is_sleep_time(self) -> bool:
        """Расписание сна: котики спят в заданном окне (по умолчанию 01:00–09:00 МСК)."""
        return bool(self.night_schedule) and self._scheduled_sleep_minutes() > 0

    def apply_sleep_schedule(self, enabled: bool, start: int, end: int) -> None:
        """Применить новое расписание сна из настроек, не перезапуская игру."""
        try:
            start = int(start) % 1440
            end = int(end) % 1440
        except (TypeError, ValueError):
            start, end = self.sleep_start, self.sleep_end
        enabled = bool(enabled)
        changed = (enabled != self.night_schedule or start != self.sleep_start
                   or end != self.sleep_end)
        self.night_schedule = enabled
        self.sleep_start = start
        self.sleep_end = end
        if not changed:
            # Настройки могли сохранить ради другого параметра — сон не трогаем.
            return
        left = self._sleep_seconds_left() if enabled else 0.0
        for cat in list(self.cats):
            if cat.mode != 'sleep':
                continue
            if left > 0.0:
                if cat.tv_bed_id is not None:
                    # В ТВ-кровати котик спит строго до конца расписания.
                    cat.sleep_until = self.t + left
                elif cat.sleep_until > self.t + left + 25.0:
                    # Обычный сон подрезаем, чтобы он не тянулся далеко за новое окно.
                    cat.sleep_until = self.t + left + self.rng.uniform(0.0, 25.0)
            else:
                # Расписание выключили или окно сдвинули — мягко будим сонь.
                self._gentle_wake(cat)

    def _pick_phrase(self, cat: Cat, lines: Iterable[str]) -> str:
        """Случайная фраза без недавних повторов — у каждого котика своя память."""
        pool = tuple(dict.fromkeys(str(line) for line in lines if line))
        if not pool:
            return 'мур~'
        recent = self._phrase_history.get(cat.id, [])
        fresh = [line for line in pool if line not in recent]
        if not fresh:
            last = recent[-1] if recent else None
            fresh = [line for line in pool if line != last] or list(pool)
        phrase = self.rng.choice(fresh)
        window = max(4, min(9, len(pool) // 3 or 4))
        self._phrase_history[cat.id] = (recent + [phrase])[-window:]
        return phrase

    def _say(self, cat: Cat, text: str, y_off: float = 115.0, *, force: bool = False) -> None:
        if not force and self.t - cat.last_say < 0.8:
            return
        cat.last_say = self.t
        self.add_particle("text", cat.x, cat.y - y_off * cat.scale, vx=self.rng.uniform(-5, 5),
                         vy=-20, life=1.15, size=17, text=text, color="#5a3a50")

    def _sound(self, name: str) -> None:
        hook = getattr(self, 'sound_hook', None)
        if hook is None:
            return
        try:
            hook(name)
        except Exception:
            pass

    def _meow_tick(self) -> None:
        if self.t < self.next_meow_at:
            return
        self.next_meow_at = self.t + 29.0
        if self.card is not None:
            return
        cats = [c for c in self.cats if c.mode == 'sit' and self.t >= c.pet_until and self.t >= c.groom_until]
        if cats:
            self._sound('meow')

    def _dust(self, cat: Cat) -> None:
        self._puff(cat.x - cat.facing * 35 * cat.scale, cat.y - 2, 2, "#e7d6da")
        cat.next_dust = self.t + 0.075

    # ------------------------------------------------------------------ update
    def update(self, dt: float, cursor: QPointF | None = None) -> None:
        dt = _clamp(float(dt), 0.0, 0.05)
        if dt <= 0.0:
            return
        self.t += dt
        if cursor is not None:
            dx = cursor.x() - self.prev_cursor.x()
            dy = cursor.y() - self.prev_cursor.y()
            moved = math.hypot(dx, dy)
            inst = moved / dt if dt > 0 else 0.0
            self.cursor_speed = self.cursor_speed * 0.82 + inst * 0.18
            # Сглаженная скорость курсора по осям — её использует маятник подвешивания.
            k = 1.0 - math.exp(-dt * 18.0)
            target_vx = _clamp(dx / dt, -4000.0, 4000.0)
            target_vy = _clamp(dy / dt, -4000.0, 4000.0)
            self.cursor_vx += (target_vx - self.cursor_vx) * k
            self.cursor_vy += (target_vy - self.cursor_vy) * k
            if moved > 0.6:
                self.last_cursor_move = self.t
            self.prev_cursor = QPointF(cursor)
            self.cursor = QPointF(cursor)
        else:
            decay = math.exp(-dt * 12.0)
            self.cursor_vx *= decay
            self.cursor_vy *= decay
        self._follow_dragged_bowl()
        self._follow_dragged_bed()
        self._follow_dragged_tv()
        self._update_fish(dt)
        self._update_wallet_income(dt)
        for cat in list(self.cats):
            self._update_cat(cat, dt)
        self._separate_cats()
        self._update_bowls(dt)
        self._update_bowl_reminders(dt)
        self._update_card(dt)
        self._update_particles(dt)
        self._autoplay_tick()
        self._auto_card_tick()
        self._praise_tick()
        self._meow_tick()
        self._bed_request_tick()
        self._care_request_tick()
        self._icon_curiosity_tick()
        self._icon_mischief_tick()
        self._tv_tick()
        self._sync_icon_drag_state()

    # ------------------------------------------------------------------ cat state helpers
    def _enter_sit(self, cat: Cat, delay: float | None = None) -> None:
        cat.mode = 'sit'
        cat.entering = False
        self._release_tv(cat)
        cat.eat_finishing = False
        cat.pull_frame = 0
        cat.pull_wait_finish = False
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.hop_offset = 0.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_bed_id = None
        cat.sleep_until = 0.0
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.drop_bed_id = None
        cat.drop_tv_id = None
        cat.walk_dir = ''
        cat.drag_angle = 0.0
        cat.drag_ang_vel = 0.0
        cat.drag_phase = 0.0
        cat.tv_bed_id = None
        cat.next_think = self.t + (delay if delay is not None else self.rng.uniform(2.4, 5.6))

    def toggle_blanket(self, cat: Cat) -> str:
        """Накинуть или снять пледик. Возвращает applied / removed / poor / busy.

        Пледик только меняет внешность: сон, еда, телевизор, переноска и игры
        продолжаются как обычно, а положение и таймеры котика не сбрасываются.
        Накинуть пледик стоит BLANKET_COST малышариков, снять — бесплатно.
        """
        if cat not in self.cats:
            return 'busy'
        if getattr(cat, 'blanket', False):
            cat.blanket = False
            return 'removed'
        if self.wallet < BLANKET_COST:
            return 'poor'
        self.add_wallet(-BLANKET_COST)
        cat.blanket = True
        return 'applied'

    def clear_blankets(self) -> int:
        """Снять пледик со всех котиков (включая ушедших гулять)."""
        cleared = 0
        for cat in (*self.cats, *self.away_cats):
            if getattr(cat, 'blanket', False):
                cat.blanket = False
                cleared += 1
        return cleared

    def _enter_sleep(self, cat: Cat) -> None:
        cat.mode = 'sleep'
        cat.entering = False
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.hop_offset = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.care_request = ''
        cat.care_request_until = 0.0
        lazy = max(0.0, min(1.0, getattr(cat, 'trait_laziness', 0.5)))
        if self._is_sleep_time():
            # По расписанию сон глубокий и долгий — котики спят заметно больше,
            # чем ходят. Ленивые спят ещё слаще, а сон не длится дольше расписания.
            base = self.rng.uniform(260.0, 520.0)
            base *= 0.85 + 0.35 * lazy
            base = min(base, max(40.0, self._sleep_seconds_left() + self.rng.uniform(0.0, 25.0)))
        else:
            # Днём котики в основном гуляют и наблюдают: сон короткий, но не
            # настолько, чтобы просыпаться каждые несколько секунд.
            base = self.rng.uniform(26.0, 48.0)
            base *= 0.85 + 0.30 * lazy
        cat.sleep_until = self.t + base
        cat.next_think = 0.0
        cat.phase = 0.0
        self._puff(cat.x, cat.y - 5, 3, "#fff6ef")
        self._sound('purr')

    def _gentle_wake(self, cat: Cat) -> None:
        """Сон закончился сам: котик просыпается, а если спал на значке — спрыгивает и идёт гулять."""
        was_on_icon = bool(cat.sleep_on_icon)
        tv_bed = self._tv_bed_by_id(cat.tv_bed_id) if cat.tv_bed_id is not None else None
        self._release_tv(cat)
        cat.sleep_until = 0.0
        cat.sleep_bed_id = None
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.sparkle_until = -1.0
        cat.hop_offset = 0.0
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.bowl_id = None
        cat.bowl_side = 0
        self._puff(cat.x, cat.y - 5.0, 3, "#fff7ef")
        self._burst_sparkles(cat.x, cat.y - 40.0 * cat.scale, 3)
        if was_on_icon:
            side = -1 if cat.x > self.W * 0.5 else 1
            tx = _clamp(cat.x + side * self.rng.uniform(60.0, 125.0), self.margin_x + 24, self.W - self.margin_x - 24)
            ty = _clamp(cat.y + self.rng.uniform(48.0, 88.0), self.min_y + 8, self.max_y - 8)
            cat.mode = 'walk'
            cat.pending = ''
            cat.target_x, cat.target_y = tx, ty
            cat.walk_speed = self.rng.uniform(62.0, 78.0)
            cat.next_think = 0.0
            self._say(cat, self._pick_phrase(cat, ('сладко потянулся~', 'лапки проснулись!', 'мур-р-р, доброе утро~')), 108.0)
        else:
            cat.mode = 'sit'
            cat.pending = ''
            if tv_bed is not None:
                # Встаём рядом с ТВ-кроватью, а не поверх неё.
                side = -1 if cat.x <= tv_bed.x else 1
                cat.x = _clamp(tv_bed.x + side * 118.0, self.margin_x, self.W - self.margin_x)
                cat.y = _clamp(tv_bed.y, self.min_y, self.max_y)
            cat.next_think = self.t + self.rng.uniform(2.2, 4.8)

    def _start_going_to_sleep(self, cat: Cat, bed: Bed | None = None) -> None:
        spot = self._pick_sleep_spot(cat, bed=bed)
        if spot is None:
            self._enter_sit(cat, self.rng.uniform(2.0, 4.0))
            return
        x, y, on_icon, bed_id = spot
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.mode = 'walk'
        cat.pending = 'sleep'
        cat.target_x, cat.target_y = x, y
        cat.sleep_on_icon = on_icon
        cat.sleep_key = (round(x), round(y)) if on_icon else None
        cat.sleep_bed_id = bed_id
        cat.state_t = 0.0
        cat.walk_speed = self.rng.uniform(56, 70)
        cat.groom_until = -1.0
        cat.care_request = ''
        cat.care_request_until = 0.0
        cat.next_think = 0.0

    def _cuddle_chance(self, cat: Cat) -> float:
        """Вероятность, что котик захочет прижаться к спящему соседу."""
        social = max(0.0, min(1.0, getattr(cat, 'trait_sociability', 0.5)))
        lazy = max(0.0, min(1.0, getattr(cat, 'trait_laziness', 0.5)))
        return 0.12 + 0.46 * social + 0.12 * lazy

    def _sleep_spot_free(self, x: float, y: float, occupied: list[tuple[float, float]],
                         card_rect: QRectF | None) -> bool:
        if not (self.margin_x + 32.0 <= x <= self.W - self.margin_x - 32.0):
            return False
        if not (self.min_y + 8.0 <= y <= self.max_y - 8.0):
            return False
        if any(_dist(x, y, ox, oy) < 72.0 for ox, oy in occupied):
            return False
        if card_rect is not None and card_rect.adjusted(-38, -38, 38, 38).contains(QPointF(x, y)):
            return False
        if any(_dist(x, y, bed.x, bed.y) < 96.0 for bed in self.beds):
            return False
        for tv in self.tv_beds:
            if QRectF(tv.x - 100.0, tv.y - 164.0, 200.0, 180.0).contains(QPointF(x, y)):
                return False
        return True

    def _cuddle_spot(self, sleepers: list[Cat], occupied: list[tuple[float, float]],
                     card_rect: QRectF | None) -> tuple[float, float] | None:
        candidates = list(sleepers)
        self.rng.shuffle(candidates)
        for sleeper in candidates[:3]:
            on_bed = sleeper.sleep_bed_id is not None
            others = [p for p in occupied if _dist(p[0], p[1], sleeper.x, sleeper.y) > 2.0]
            for _ in range(16):
                side = self.rng.choice((-1, 1))
                if on_bed:
                    dx = side * self.rng.uniform(116.0, 150.0)
                else:
                    dx = side * self.rng.uniform(60.0, 88.0)
                dy = self.rng.uniform(-8.0, 20.0)
                x = _clamp(sleeper.x + dx, self.margin_x + 34.0, self.W - self.margin_x - 34.0)
                y = _clamp(sleeper.y + dy, self.min_y + 10.0, self.max_y - 8.0)
                if self._sleep_spot_free(x, y, others, card_rect):
                    return x, y
        return None

    def _pick_sleep_spot(self, cat: Cat, bed: Bed | None = None) -> tuple[float, float, bool, int | None] | None:
        """Куда лечь: своя или свободная лежанка, тёплый бок спящего соседа или пол."""
        if bed is not None:
            return bed.x, bed.y, False, bed.id
        occupied: list[tuple[float, float]] = []
        for other in self.cats:
            if other.id == cat.id:
                continue
            if other.mode == 'sleep' or (other.mode == 'walk' and other.pending == 'sleep'):
                occupied.append((other.x, other.y))
        card_rect = self._card_rect()
        # 1. Лежанки в приоритете: своя, а если её нет — ближайшая свободная.
        free_beds = []
        for candidate in self.beds:
            if candidate.owner_id is not None and candidate.owner_id != cat.id:
                continue
            if self._bed_busy(candidate, ignore_id=cat.id):
                continue
            if card_rect is not None and card_rect.adjusted(-20, -20, 20, 20).contains(QPointF(candidate.x, candidate.y)):
                continue
            free_beds.append(candidate)
        if free_beds:
            own = next((b for b in free_beds if b.owner_id == cat.id), None)
            chosen = own or min(free_beds,
                                key=lambda b: _dist(cat.x, cat.y, b.x, b.y) + self.rng.uniform(0.0, 140.0))
            return chosen.x, chosen.y, False, chosen.id
        # 2. Иногда хочется прижаться к уже спящему соседу и погреться.
        sleepers = [c for c in self.cats if c.id != cat.id and c.mode == 'sleep' and c.tv_bed_id is None]
        if sleepers and self.rng.random() < self._cuddle_chance(cat):
            spot = self._cuddle_spot(sleepers, occupied, card_rect)
            if spot is not None:
                return spot[0], spot[1], False, None
        # 3. Лежанок нет или все заняты — ложимся на пол подальше от соседей.
        for _ in range(30):
            x, y = self._random_point(90.0, self.W - 90.0, self.min_y + 24.0, self.max_y - 12.0)
            if self._sleep_spot_free(x, y, occupied, card_rect):
                return x, y, False, None
        return None

    # ------------------------------------------------------------------ лежанки
    def place_bed(self, x: float, y: float, owner_id: int | None = None) -> Bed:
        """Поставить лежанку. owner_id — под какого котика она («None» — общая)."""
        x = _clamp(float(x), 82.0, self.W - 82.0)
        y = _clamp(float(y), self.min_y + 24.0, self.max_y)
        if owner_id is not None and not any(c.id == owner_id for c in self.cats):
            owner_id = None
        bed = Bed(id=self._next_id, x=x, y=y, owner_id=owner_id, born=self.t)
        self._next_id += 1
        self.beds.append(bed)
        self._puff(x, y - 15, 4, '#ffe7ef')
        self._burst_sparkles(x, y - 34, 5)
        cat = next((c for c in self.cats if c.id == owner_id), None)
        if cat is not None and cat.mode == 'sit' and self.t >= cat.pet_until:
            self._start_going_to_sleep(cat, bed=bed)
            cat.next_belly_at = self.t + 40.0
        elif cat is not None:
            cat.next_belly_at = self.t + 40.0
        return bed

    def bed_at(self, point: QPointF) -> Bed | None:
        for bed in reversed(self.beds):
            if ((point.x() - bed.x) / 68.0) ** 2 + ((point.y() - (bed.y - 30.0)) / 38.0) ** 2 <= 1.0:
                return bed
        return None

    def bed_has_sleeper(self, bed: Bed) -> bool:
        """Спит ли на этой лежанке котик (тогда её нижнюю часть можно схватить за коврик)."""
        return any(c.sleep_bed_id == bed.id and c.mode == 'sleep' for c in self.cats)

    # ------------------------------------------------------------------ перетаскивание лежанок
    def _bed_by_id(self, bid: int | None) -> Bed | None:
        if bid is None:
            return None
        for bed in self.beds:
            if bed.id == bid:
                return bed
        return None

    def held_bed(self) -> Bed | None:
        return self._bed_by_id(self.hold_bed_id)

    def begin_bed_drag(self, bed: Bed, point: QPointF | None = None) -> bool:
        """Взять лежанку за коврик. Сонный котик на ней едет вместе с лежанкой."""
        if bed not in self.beds or self.hold_bed_id is not None:
            return False
        if self.hold_bowl_id is not None or self.hold_tv_id is not None:
            return False
        if point is None:
            point = self.cursor
        self.hold_bed_id = bed.id
        self.bed_drag_dx = bed.x - float(point.x())
        self.bed_drag_dy = bed.y - float(point.y())
        return True

    def _follow_dragged_bed(self) -> None:
        if self.hold_bed_id is None:
            return
        bed = self._bed_by_id(self.hold_bed_id)
        if bed is None:
            self.hold_bed_id = None
            return
        bed.x = _clamp(self.cursor.x() + self.bed_drag_dx, 82.0, self.W - 82.0)
        bed.y = _clamp(self.cursor.y() + self.bed_drag_dy, self.min_y + 24.0, self.max_y)
        for cat in self.cats:
            if cat.sleep_bed_id != bed.id:
                continue
            if cat.mode == 'sleep':
                cat.x, cat.y = bed.x, bed.y
            elif cat.mode == 'walk' and cat.pending == 'sleep':
                cat.target_x, cat.target_y = bed.x, bed.y

    def _cat_for_bed_drop(self, bed: Bed) -> Cat | None:
        for cat in sorted(self.cats, key=lambda c: c.y, reverse=True):
            if cat.mode in ('dragging', 'leave', 'away'):
                continue
            if cat.sleep_bed_id == bed.id and (cat.mode == 'sleep' or
                                               (cat.mode == 'walk' and cat.pending == 'sleep')):
                continue  # этот котик уже едет на лежанке — второго жильца не подселяем
            if self._hit_cat(cat, self.cursor):
                return cat
        return None

    def end_bed_drag(self) -> Bed | None:
        bed = self._bed_by_id(self.hold_bed_id)
        was_held = bed is not None and self.hold_bed_id == bed.id
        self.hold_bed_id = None
        if bed is None or bed not in self.beds:
            return None
        if was_held:
            bed.x = _clamp(self.cursor.x() + self.bed_drag_dx, 82.0, self.W - 82.0)
            bed.y = _clamp(self.cursor.y() + self.bed_drag_dy, self.min_y + 24.0, self.max_y)
        occupied = any(c.mode == 'sleep' and c.sleep_bed_id == bed.id for c in self.cats)
        chosen = None if occupied else self._cat_for_bed_drop(bed)
        if chosen is not None:
            # Бросили лежанку на котика — она становится его и он идёт спать.
            bed.owner_id = chosen.id
            if chosen.mode == 'sit' and self.t >= chosen.pet_until:
                self._start_going_to_sleep(chosen, bed=bed)
        for cat in self.cats:
            if cat.sleep_bed_id != bed.id:
                continue
            if cat.mode == 'sleep':
                cat.x, cat.y = bed.x, bed.y
            elif cat.mode == 'walk' and cat.pending == 'sleep':
                cat.target_x, cat.target_y = bed.x, bed.y
        self._puff(bed.x, bed.y - 4.0, 3, '#ffeaf1')
        return bed

    def remove_bed(self, bed: Bed) -> bool:
        """Убрать лежанку. Спящий на ней котик мягко просыпается, идущий — остаётся на месте."""
        if bed not in self.beds:
            return False
        self.beds.remove(bed)
        if self.hold_bed_id == bed.id:
            self.hold_bed_id = None
        for cat in list(self.cats):
            if cat.sleep_bed_id != bed.id:
                continue
            if cat.mode == 'sleep':
                self._gentle_wake(cat)
            elif cat.mode == 'walk' and cat.pending == 'sleep':
                self._enter_sit(cat, self.rng.uniform(1.0, 2.2))
            cat.sleep_bed_id = None
        self._puff(bed.x, bed.y - 12.0, 4, '#f3e8ea')
        return True

    def _bed_request_tick(self) -> None:
        if self.t < self.next_bed_request_at:
            return
        self.next_bed_request_at = self.t + self.rng.uniform(34.0, 58.0)
        if len(self.cats) < 3 or not self.beds or len(self.beds) >= len(self.cats):
            return
        busy_on_bed = any(c.mode == 'sleep' and c.sleep_bed_id is not None for c in self.cats)
        if not busy_on_bed:
            return
        cats = [c for c in self.cats if c.mode == 'sit' and self.t >= c.pet_until and self.t >= c.groom_until]
        if cats:
            self._say(self.rng.choice(cats), 'Таня, поставь мне тоже лежанку', 112.0)

    # ------------------------------------------------------------------ просьбы покормить или попоить
    def _find_care_bowl(self, cat: Cat, kind: str) -> tuple[Bowl, int] | None:
        best: tuple[float, Bowl, int] | None = None
        for bowl in self.bowls:
            if bowl.kind != kind or bowl.id == self.hold_bowl_id or bowl.amount <= 0.02:
                continue
            side = next((s for s in (-1, 1) if not self._bowl_side_in_use(bowl, s)), None)
            if side is None:
                continue
            distance = _dist(cat.x, cat.y, bowl.x, bowl.y)
            if best is None or distance < best[0]:
                best = (distance, bowl, side)
        if best is None:
            return None
        return best[1], best[2]

    def _care_request_servable(self, cat: Cat) -> bool:
        if cat.mode not in ('sit', 'walk'):
            return False
        if cat.mode == 'walk' and cat.pending in ('sleep', 'curious', 'drag'):
            return False
        if self._tv_bed_locked(cat):
            return False
        if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
            return False
        return self.t >= cat.pet_until

    def _serve_care_request(self, cat: Cat) -> bool:
        kind = cat.care_request
        if not kind or not self._care_request_servable(cat):
            return False
        choice = self._find_care_bowl(cat, kind)
        if choice is None:
            return False
        bowl, side = choice
        self._send_cat_to_bowl(cat, bowl, side)
        return True

    def _start_care_request(self, cat: Cat, kind: str | None = None) -> bool:
        if cat not in self.cats or cat.care_request:
            return False
        if kind not in ('food', 'water'):
            kind = self.rng.choice(('food', 'water'))
        cat.care_request = kind
        # Просьба должна успеть дождаться миски, даже если Таня придёт не сразу.
        cat.care_request_until = self.t + self.rng.uniform(360.0, 600.0)
        if kind == 'water':
            self._say(cat, self._pick_phrase(cat, WATER_REQUEST_LINES), 122.0, force=True)
            missing = 'водички'
        else:
            self._say(cat, self._pick_phrase(cat, FEED_REQUEST_LINES), 122.0, force=True)
            missing = 'кушать'
        self._sound('meow')
        if self._serve_care_request(cat):
            return True
        self.show_toast(f'{cat.name} просит {missing} — поставь миску ♥', 3.2)
        return True

    def _care_request_tick(self) -> None:
        # Истёкшие просьбы забываются, а новые появляются время от времени.
        for cat in self.cats:
            if cat.care_request and cat.care_request_until and self.t >= cat.care_request_until:
                if not (cat.bowl_id is not None and cat.mode in ('to_food', 'to_water', 'eat', 'drink')):
                    cat.care_request = ''
                    cat.care_request_until = 0.0
            elif cat.care_request:
                # Миску могли поставить или освободить позже — просьба всё ещё в силе.
                self._serve_care_request(cat)
        if self.t < self.next_care_request_at:
            return
        self.next_care_request_at = self.t + self.rng.uniform(65.0, 125.0)
        candidates = [c for c in self.cats
                      if c.mode == 'sit' and not c.care_request
                      and self.t >= c.groom_until and self.t >= c.pet_until
                      and not self._tv_bed_locked(c)
                      and not (self.card is not None and self.card.carrier_id == c.id
                               and self.card.phase in CARD_ACTIVE_PHASES)]
        if not candidates:
            return
        self._start_care_request(self.rng.choice(candidates))

    # ------------------------------------------------------------------ значки рабочего стола
    def configure_icon_behavior(self, curiosity: int, mischief: int, stealing: bool | None = None) -> None:
        was_active = self.icon_mischief > 0 and self.icon_stealing
        self.icon_curiosity = int(_clamp(curiosity, 0, 100))
        self.icon_mischief = int(_clamp(mischief, 0, 100))
        if stealing is not None:
            self.icon_stealing = bool(stealing)
        self.next_curiosity_at = self.t + 2.0
        active = self.icon_mischief > 0 and self.icon_stealing
        if not active:
            self.next_icon_drag_at = 1e12
        elif not was_active or self.next_icon_drag_at > self.t + 900.0:
            # Только что включили воровство значков — дадим котику повод попробовать поскорее.
            self.next_icon_drag_at = self.t + self.rng.uniform(6.0, 14.0)

    def _curiosity_delay(self) -> float:
        v = max(1, min(100, self.icon_curiosity))
        # Ночью любопытство не будит соню так часто, но настройка по-прежнему работает.
        night = 2.2 if self._is_sleep_time() else 1.0
        return self.rng.uniform(7.5, 13.0) * (60.0 / v) * night

    def _mischief_delay(self) -> float:
        v = max(1, min(100, self.icon_mischief))
        night = 1.8 if self._is_sleep_time() else 1.0
        return self.rng.uniform(0.8, 1.3) * 600.0 / v * night

    def _icon_candidates(self, cat: Cat, *, for_drag: bool = False) -> list[int]:
        out: list[int] = []
        for i, (ix, iy) in enumerate(self.icon_anchors):
            if i >= len(self.icon_names) or not self.icon_names[i]:
                continue
            if self._inside_card_zone(ix, iy, 48.0):
                continue
            # Украденные (сдвинутые) ярлыки не трогаем, пока их не вернут на место.
            if self._icon_displaced(i):
                continue
            if any(c.id != cat.id and c.curious_icon == i for c in self.cats):
                continue
            if any(c.id != cat.id and c.mode == 'sleep' and _dist(ix, iy, c.x, c.y) < 70 for c in self.cats):
                continue
            if for_drag and iy > self.max_y - 40:
                continue
            out.append(i)
        return out

    def _pick_icon_for_cat(self, cat: Cat, *, for_drag: bool = False) -> int | None:
        pool = self._icon_candidates(cat, for_drag=for_drag)
        if not pool:
            return None
        if len(pool) > 2 and self._last_curious_icon in pool:
            pool = [i for i in pool if i != self._last_curious_icon]
        pool.sort(key=lambda i: _dist(cat.x, cat.y, self.icon_anchors[i][0], self.icon_anchors[i][1]))
        # Из ближайших восьми значков — случайный: котики разглядывают разные.
        return self.rng.choice(pool[:min(8, len(pool))])

    def _start_icon_approach(self, cat: Cat, idx: int, *, for_drag: bool = False) -> bool:
        ix, iy = self.icon_anchors[idx]
        # Для воровства отходим дальше: котик тянет верёвку и пятится от ярлыка.
        gaps = (ICON_THIEF_STANDOFF, 110.0, 85.0) if for_drag else (70.0,)
        sx = None
        facing = 1
        for gap in gaps:
            if ix + gap <= self.W - self.margin_x:
                sx, facing = ix + gap, -1
                break
            if ix - gap >= self.margin_x:
                sx, facing = ix - gap, 1
                break
        if sx is None:
            return False
        sy = _clamp(iy + 96.0, self.min_y, self.max_y)
        cat.mode = 'walk'
        cat.pending = 'drag' if for_drag else 'curious'
        cat.curious_icon = idx
        cat.carrying_icon = None
        cat.returning_icon = None
        cat.icon_drag_from = None
        cat.icon_cat_from = None
        cat.target_x, cat.target_y = sx, sy
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.walk_speed = self.rng.uniform(48.0, 62.0)
        cat.next_think = 0.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.groom_until = -1.0
        cat.hop_offset = 0.0
        cat.facing = facing
        self._last_curious_icon = idx
        return True

    def _begin_icon_curious(self, cat: Cat) -> None:
        if cat.curious_icon is None:
            self._enter_sit(cat)
            return
        ix, iy = self.icon_anchors[cat.curious_icon]
        cat.mode = 'curious'
        cat.state_t = 0.0
        cat.state_dur = self.rng.uniform(2.8, 4.4)
        cat.pending = ''
        cat.hop_offset = 0.0
        cat.facing = 1 if ix >= cat.x else -1
        self._say(cat, self._pick_phrase(cat, CURIOUS_LINES), 114.0)
        self._burst_sparkles(ix + 12, iy - 22, 2)

    def _update_icon_curious(self, cat: Cat, dt: float) -> None:
        if cat.state_t >= cat.state_dur:
            self._enter_sit(cat, self.rng.uniform(1.6, 3.2))

    def _begin_icon_sniff(self, cat: Cat) -> None:
        if cat.curious_icon is None:
            self._enter_sit(cat)
            return
        ix, iy = self.icon_anchors[cat.curious_icon]
        cat.mode = 'sniff_icon'
        cat.state_t = 0.0
        cat.state_dur = self.rng.uniform(1.15, 1.7)
        cat.walk_speed = 44.0
        cat.hop_offset = 0.0
        cat.facing = 1 if ix >= cat.x else -1
        self._say(cat, self._pick_phrase(cat, CURIOUS_LINES), 114.0)
        self._burst_sparkles(ix + 12, iy - 22, 2)

    def _update_icon_sniff(self, cat: Cat, dt: float) -> None:
        if cat.state_t >= cat.state_dur:
            self._begin_icon_drag(cat)

    def _sync_icon_drag_state(self) -> None:
        """Сообщить приложению, тащит ли сейчас хоть один котик ярлык."""
        active = any(c.mode in ('drag_icon', 'return_icon') for c in (*self.cats, *self.away_cats))
        if active == self._icon_drag_active:
            return
        self._icon_drag_active = active
        hook = getattr(self, 'on_icon_drag_state', None)
        if hook is not None:
            try:
                hook(active)
            except Exception:
                pass

    def _begin_icon_drag(self, cat: Cat) -> None:
        idx = cat.curious_icon
        if idx is None or not (0 <= idx < len(self.icon_anchors)):
            self._enter_sit(cat)
            return
        ix, iy = self.icon_anchors[idx]
        facing = 1 if ix >= cat.x else -1
        # Котик стоит сбоку от ярлыка и пятится от него; назад должно хватить места.
        available = (cat.x - self.margin_x) if facing == 1 else (self.W - self.margin_x - cat.x)
        pull_distance = min(self.rng.uniform(160.0, 240.0), available - 12.0)
        if pull_distance < 50.0:
            self._enter_sit(cat)
            return
        cat.facing = facing
        cat.mode = 'drag_icon'
        cat.carrying_icon = idx
        cat.curious_icon = None
        cat.stolen_icon = idx
        cat.returning_icon = None
        cat.pending = ''
        cat.state_t = 0.0
        cat.state_dur = 9.0
        cat.phase = 0.0
        cat.hop_offset = 0.0
        cat.icon_drag_from = (ix, iy)
        cat.icon_cat_from = (cat.x, cat.y)
        cat.target_x, cat.target_y = cat.x - facing * pull_distance, cat.y
        cat.walk_speed = ICON_THIEF_DRAG_SPEED
        self._say(cat, self._pick_phrase(cat, PULL_LINES), 120.0)
        self._sound('purr')

    @staticmethod
    def _cat_mouth_x(cat: Cat) -> float:
        return cat.x + cat.facing * 31.0 * cat.scale

    @staticmethod
    def _cat_mouth_y(cat: Cat) -> float:
        return cat.y - 92.0 * cat.scale + cat.hop_offset * 0.25

    @staticmethod
    def _pull_step_back(cat: Cat, speed: float, dt: float) -> float:
        """Шаг назад спиной к цели, не меняя facing: котик смотрит на ярлык и пятится."""
        dx, dy = cat.target_x - cat.x, cat.target_y - cat.y
        d = math.hypot(dx, dy)
        if d <= 1e-5:
            return 0.0
        step = min(d, speed * dt)
        cat.x += dx / d * step
        cat.y += dy / d * step
        return max(0.0, d - step)

    def _sync_carried_icon(self, cat: Cat) -> None:
        """Ярлык едет вместе с котиком на тот же сдвиг — верёвка остаётся натянутой."""
        idx = cat.carrying_icon
        if idx is None or not (0 <= idx < len(self.icon_anchors)):
            return
        if cat.icon_drag_from is None or cat.icon_cat_from is None:
            return
        self._set_icon_anchor(
            idx, cat.icon_drag_from[0] + (cat.x - cat.icon_cat_from[0]),
            cat.icon_drag_from[1] + (cat.y - cat.icon_cat_from[1]), notify=True)

    def _update_icon_drag(self, cat: Cat, dt: float) -> None:
        idx = cat.carrying_icon
        if idx is None or not (0 <= idx < len(self.icon_anchors)):
            self._enter_sit(cat)
            return
        cat.phase += dt * 10.4
        remaining = self._pull_step_back(cat, cat.walk_speed, dt)
        self._sync_carried_icon(cat)
        if self.t >= cat.next_dust:
            self._dust(cat)
        if remaining <= 2.5 or cat.state_t >= cat.state_dur:
            self._burst_hearts(cat.x + cat.facing * 22.0, cat.y - 96.0 * cat.scale, 3)
            self._say(cat, self._pick_phrase(cat, FINISH_LINES), 118.0)
            cat.carrying_icon = None
            cat.icon_drag_from = None
            cat.icon_cat_from = None
            self._enter_sit(cat, self.rng.uniform(2.0, 4.2))

    def _icon_displaced(self, idx: int) -> bool:
        if not (0 <= idx < len(self.icon_anchors)) or idx >= len(self._initial_icon_anchors):
            return False
        ix, iy = self.icon_anchors[idx]
        ox, oy = self._initial_icon_anchors[idx]
        return math.hypot(ix - ox, iy - oy) > 2.0

    def _icon_at(self, point: QPointF, radius: float = 44.0) -> int | None:
        for i, (ix, iy) in enumerate(self.icon_anchors):
            if i < len(self.icon_names) and self.icon_names[i] and _dist(point.x(), point.y(), ix, iy) <= radius:
                return i
        return None

    def icon_thief_at(self, point: QPointF) -> Cat | None:
        """Котик, связанный с ярлыком под курсором: тащит его или может вернуть по клику."""
        idx = self._icon_at(point)
        if idx is None:
            return None
        for cat in self.cats:
            if cat.carrying_icon == idx and cat.mode in ('drag_icon', 'return_icon'):
                return cat
            if cat.stolen_icon == idx and self._icon_displaced(idx):
                if cat.mode in ('sit', 'return_icon') or (cat.mode == 'walk' and cat.pending == 'return_icon'):
                    return cat
        return None

    def request_icon_return(self, cat: Cat) -> bool:
        """ЛКМ по котику-воришке или украденному ярлыку: обойти ярлык и притащить его обратно."""
        if cat not in self.cats:
            return False
        if cat.mode == 'drag_icon' and cat.carrying_icon is not None:
            idx = cat.carrying_icon
        elif cat.mode == 'sit' and cat.stolen_icon is not None:
            idx = cat.stolen_icon
        else:
            return False
        if not self._icon_displaced(idx):
            if cat.stolen_icon == idx:
                cat.stolen_icon = None
            return False
        ix, iy = self.icon_anchors[idx]
        ox, oy = self._initial_icon_anchors[idx]
        # Встаём с той стороны ярлыка, куда он должен вернуться, и пятимся к родному месту.
        side = -1.0 if ox < ix - 1.0 else (1.0 if ox > ix + 1.0 else (1.0 if cat.x >= ix else -1.0))
        if side < 0:
            room_icon, room_origin = ix - self.margin_x, ox - self.margin_x
        else:
            room_icon = self.W - self.margin_x - ix
            room_origin = self.W - self.margin_x - ox
        gap = min(ICON_THIEF_STANDOFF, room_icon - 8.0, room_origin - 8.0)
        if gap < 24.0:
            gap = max(12.0, min(room_icon, room_origin) - 4.0)
        cat.carrying_icon = None
        cat.stolen_icon = idx
        cat.returning_icon = idx
        cat.curious_icon = None
        cat.icon_drag_from = None
        cat.icon_cat_from = None
        cat.mode = 'walk'
        cat.pending = 'return_icon'
        cat.target_x = ix + side * gap
        cat.target_y = _clamp(iy + 96.0, self.min_y, self.max_y)
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.walk_speed = 72.0
        cat.hop_offset = 0.0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.next_think = 0.0
        self._say(cat, self._pick_phrase(cat, ('мяу~', 'иду-иду!', 'сейчас верну!', 'лапки уже несут!')), 118.0)
        self._sync_icon_drag_state()
        return True

    def _begin_icon_return(self, cat: Cat) -> None:
        idx = cat.returning_icon
        if idx is None or not (0 <= idx < len(self.icon_anchors)):
            self._enter_sit(cat)
            return
        if not self._icon_displaced(idx):
            cat.returning_icon = None
            cat.stolen_icon = None
            self._enter_sit(cat)
            return
        ix, iy = self.icon_anchors[idx]
        ox, oy = self._initial_icon_anchors[idx]
        cat.facing = 1 if ix >= cat.x else -1
        cat.mode = 'return_icon'
        cat.carrying_icon = idx
        cat.curious_icon = None
        cat.stolen_icon = idx
        cat.pending = ''
        cat.state_t = 0.0
        cat.state_dur = 30.0
        cat.phase = 0.0
        cat.hop_offset = 0.0
        cat.icon_drag_from = (ix, iy)
        cat.icon_cat_from = (cat.x, cat.y)
        cat.target_x = _clamp(cat.x + (ox - ix), self.margin_x + 4.0, self.W - self.margin_x - 4.0)
        cat.target_y = _clamp(cat.y + (oy - iy), self.min_y, self.max_y)
        cat.walk_speed = ICON_THIEF_RETURN_SPEED

    def _update_icon_return(self, cat: Cat, dt: float) -> None:
        idx = cat.carrying_icon
        if idx is None or not (0 <= idx < len(self.icon_anchors)):
            self._enter_sit(cat)
            return
        cat.phase += dt * 9.6
        remaining = self._pull_step_back(cat, cat.walk_speed, dt)
        self._sync_carried_icon(cat)
        if self.t >= cat.next_dust:
            self._dust(cat)
        ix, iy = self.icon_anchors[idx]
        ox, oy = self._initial_icon_anchors[idx]
        if remaining <= 2.5 or cat.state_t >= cat.state_dur or abs(ix - ox) <= 2.5:
            self._set_icon_anchor(idx, ox, oy, notify=True)
            cat.carrying_icon = None
            cat.returning_icon = None
            cat.stolen_icon = None
            cat.icon_drag_from = None
            cat.icon_cat_from = None
            self._burst_sparkles(ox, oy - 24.0, 3)
            self._say(cat, 'вот твоё!', 124.0)
            self._enter_sit(cat, self.rng.uniform(1.8, 3.6))

    def _set_icon_anchor(self, idx: int, x: float, y: float, *, notify: bool = False) -> None:
        if not (0 <= idx < len(self.icon_anchors)):
            return
        x = _clamp(x, 24.0, self.W - 24.0)
        y = _clamp(y, 24.0, self.H - 30.0)
        self.icon_anchors[idx] = (x, y)
        if notify and self.on_icon_moved is not None:
            try:
                self.on_icon_moved(idx, x, y)
            except Exception:
                pass

    def sync_icon_anchor(self, idx: int, x: float, y: float) -> None:
        """Приложение сообщает фактическую позицию значка после привязки к сетке."""
        if 0 <= idx < len(self.icon_anchors):
            self.icon_anchors[idx] = (float(x), float(y))

    def reset_icon_activity(self, anchors: Iterable[tuple[float, float]]):
        """Кнопка «Вернуть значки на место»: прекращаем возню и берём исходные координаты."""
        self.icon_anchors = [(float(x), float(y)) for x, y in anchors]
        for cat in self.cats:
            if (cat.mode in ('curious', 'sniff_icon', 'drag_icon', 'return_icon') or
                    (cat.mode == 'walk' and cat.pending in ('curious', 'drag', 'return_icon'))):
                self._enter_sit(cat, self.rng.uniform(1.2, 2.6))
            cat.curious_icon = None
            cat.carrying_icon = None
            cat.returning_icon = None
            cat.stolen_icon = None
            cat.icon_drag_from = None
            cat.icon_cat_from = None
        self._last_curious_icon = -1
        self.next_curiosity_at = self.t + 3.0
        self.next_icon_drag_at = (self.t + self.rng.uniform(30.0, 50.0) if self.icon_mischief > 0 and self.icon_stealing else 1e12)
        self._sync_icon_drag_state()

    def _icon_curiosity_tick(self) -> None:
        if self.t < self.next_curiosity_at:
            return
        if self.icon_curiosity <= 0 or not self.icon_anchors or self.card is not None:
            self.next_curiosity_at = self.t + self._curiosity_delay()
            return
        cats = [c for c in self.cats if c.mode == 'sit' and self.t >= c.pet_until and self.t >= c.groom_until]
        self.rng.shuffle(cats)
        for cat in cats:
            idx = self._pick_icon_for_cat(cat)
            if idx is not None and self._start_icon_approach(cat, idx):
                self.next_curiosity_at = self.t + self._curiosity_delay()
                return
        self.next_curiosity_at = self.t + 1.8

    def _icon_mischief_tick(self) -> None:
        if self.t < self.next_icon_drag_at:
            return
        if not self.icon_stealing or self.icon_mischief <= 0 or not self.icon_anchors:
            self.next_icon_drag_at = 1e12
            return
        if self.card is not None:
            self.next_icon_drag_at = self.t + 2.0
            return
        if any(c.mode in ('curious', 'sniff_icon', 'drag_icon', 'return_icon') or c.carrying_icon is not None or
               c.returning_icon is not None or
               (c.mode == 'walk' and c.pending in ('curious', 'drag', 'return_icon')) for c in self.cats):
            self.next_icon_drag_at = self.t + 2.0
            return
        cats = [c for c in self.cats if c.mode == 'sit' and self.t >= c.pet_until and self.t >= c.groom_until]
        self.rng.shuffle(cats)
        for cat in cats:
            idx = self._pick_icon_for_cat(cat, for_drag=True)
            if idx is not None and self._start_icon_approach(cat, idx, for_drag=True):
                self.next_icon_drag_at = self.t + self._mischief_delay()
                return
        self.next_icon_drag_at = self.t + 2.0

    def _weighted_pick(self, weights: dict[str, float]) -> str:
        items = [(name, max(0.0, float(weight))) for name, weight in weights.items()]
        total = sum(weight for _, weight in items)
        if total <= 1e-9:
            return items[0][0] if items else 'observe'
        roll = self.rng.uniform(0.0, total)
        acc = 0.0
        for name, weight in items:
            acc += weight
            if roll <= acc:
                return name
        return items[-1][0]

    def _remember_activity(self, cat: Cat, name: str) -> None:
        cat.recent_activities = (list(cat.recent_activities) + [name])[-6:]

    def _idle_weights(self, cat: Cat) -> dict[str, float]:
        """Веса досуга: ночью сон, днём прогулки и наблюдение. Характер лишь сдвигает акценты."""
        energy = max(0.0, min(1.0, getattr(cat, 'trait_energy', 0.5)))
        curiosity = max(0.0, min(1.0, getattr(cat, 'trait_curiosity', 0.5)))
        social = max(0.0, min(1.0, getattr(cat, 'trait_sociability', 0.5)))
        playful = max(0.0, min(1.0, getattr(cat, 'trait_playfulness', 0.5)))
        lazy = max(0.0, min(1.0, getattr(cat, 'trait_laziness', 0.5)))
        if self._is_sleep_time():
            return {'sleep': 5.0 + 4.5 * lazy, 'observe': 0.4 + 0.25 * curiosity,
                    'walk': 0.25 + 0.35 * energy, 'groom': 0.15 + 0.10 * lazy,
                    'belly': 0.08 + 0.20 * playful}
        return {'walk': 2.2 + 1.7 * energy,
                'observe': 1.8 + 1.1 * curiosity + 0.5 * social,
                'sleep': 0.14 + 0.24 * lazy, 'groom': 0.5 + 0.15 * lazy,
                'belly': 0.35 + 0.55 * playful}

    def _pick_stroll_target(self, cat: Cat) -> tuple[float, float]:
        """Дальность и направление прогулки зависят от характера, времени суток и соседей."""
        night = self._is_sleep_time()
        energy = max(0.0, min(1.0, getattr(cat, 'trait_energy', 0.5)))
        social = max(0.0, min(1.0, getattr(cat, 'trait_sociability', 0.5)))
        others = [c for c in self.cats if c.id != cat.id and c.mode not in ('leave', 'away')]
        tx = ty = None
        if others and self.rng.random() < 0.18 + 0.32 * social:
            other = self.rng.choice(others)
            tx = other.x + self.rng.uniform(-72.0, 72.0)
            ty = other.y + self.rng.uniform(-24.0, 46.0)
        else:
            for _ in range(6):
                dist = self.rng.uniform(55.0, 170.0) if night else self.rng.uniform(85.0, 230.0 + 220.0 * energy)
                angle = self.rng.uniform(0.0, math.tau)
                cand_x = cat.x + math.cos(angle) * dist
                cand_y = cat.y + math.sin(angle) * dist * 0.45
                if not (self.margin_x + 12 <= cand_x <= self.W - self.margin_x - 12):
                    continue
                if not (self.min_y + 10 <= cand_y <= self.max_y - 8):
                    continue
                if self._inside_card_zone(cand_x, cand_y, 40.0):
                    continue
                tx, ty = cand_x, cand_y
                break
        if tx is None or ty is None:
            tx, ty = self._random_point(90, self.W - 90, self.min_y + 12, self.max_y - 10)
        tx = _clamp(tx, self.margin_x + 12, self.W - self.margin_x - 12)
        ty = _clamp(ty, self.min_y + 10, self.max_y - 8)
        if self._inside_card_zone(tx, ty, 40.0):
            tx = self.margin_x + 80 if tx < self.W / 2 else self.W - self.margin_x - 80
        return tx, ty

    def _start_observing(self, cat: Cat) -> None:
        """Котик просто сидит и наблюдает: за подругой, за Таней или за тем, что вокруг."""
        cat.mode = 'sit'
        cat.pending = ''
        cat.state_t = 0.0
        cat.hop_offset = 0.0
        cat.groom_until = -1.0
        cat.look_front_until = -1.0
        curiosity = max(0.0, min(1.0, getattr(cat, 'trait_curiosity', 0.5)))
        social = max(0.0, min(1.0, getattr(cat, 'trait_sociability', 0.5)))
        others = [c for c in self.cats if c.id != cat.id and c.mode not in ('leave', 'away')
                  and abs(c.x - cat.x) > 12.0]
        roll = self.rng.random()
        if others and roll < 0.30 + 0.35 * social:
            other = self.rng.choice(others)
            cat.facing = 1 if other.x >= cat.x else -1
        elif self.cursor_chase and roll < 0.72:
            cat.facing = 1 if self.cursor.x() >= cat.x else -1
        elif self.rng.random() < 0.60:
            cat.facing = self.rng.choice((-1, 1))
        else:
            cat.look_front_until = self.t + self.rng.uniform(1.8, 4.2)
        cat.next_think = self.t + self.rng.uniform(3.4, 7.6) * (0.8 + 0.4 * curiosity)
        if self.rng.random() < 0.24:
            pool = OBSERVE_LINES if self.rng.random() < 0.65 else TENDER_LINES
            self._say(cat, self._pick_phrase(cat, pool), 112.0)

    def _choose_idle(self, cat: Cat) -> None:
        if self.t < cat.pet_until:
            cat.next_think = self.t + 0.8
            return
        # Котик, принёсший открытку, остаётся рядом с ней, пока её не закроют
        # или пока он сам не унесёт её обратно по таймеру.
        if self.card is not None and self.card.carrier_id == cat.id:
            cat.next_think = self.t + 1.0
            return
        if self.fishing:
            self._start_chase_toy(cat)
            return
        night = self._is_sleep_time()
        n_sleeping = sum(1 for c in self.cats if c.mode == 'sleep' or (c.mode == 'walk' and c.pending == 'sleep'))
        # Ночью спать могут все; днём — не больше трети компании одновременно,
        # чтобы большинство котиков гуляли, сидели и наблюдали.
        can_sleep = night or n_sleeping < max(1, len(self.cats) // 3)
        weights = self._idle_weights(cat)
        if not can_sleep:
            weights['sleep'] = 0.0
        if self.t < cat.next_belly_at:
            weights['belly'] = 0.0
        # Снижаем шанс повторить то же занятие два раза подряд — так поведение разнообразнее.
        for name in list(cat.recent_activities)[-2:]:
            if name in weights and not (name == 'sleep' and night):
                weights[name] *= 0.30
        for _ in range(5):
            choice = self._weighted_pick(weights)
            if choice == 'sleep':
                if weights.get('sleep', 0.0) <= 0.0:
                    continue
                self._remember_activity(cat, 'sleep')
                self._say(cat, self._pick_phrase(cat, (
                    'сладкие сны~', 'свернусь клубочком~', 'мур-р-р...', 'обниму хвостик~',
                    'тихий час для лапок~', 'пусть приснится что-то тёплое~')), 112.0)
                self._start_going_to_sleep(cat)
                return
            if choice == 'walk':
                tx, ty = self._pick_stroll_target(cat)
                cat.mode = 'walk'
                cat.pending = ''
                cat.target_x, cat.target_y = tx, ty
                cat.state_t = 0.0
                cat.walk_speed = self.rng.uniform(54.0, 78.0) * (0.85 + 0.3 * getattr(cat, 'trait_energy', 0.5))
                cat.hop_offset = 0.0
                cat.groom_until = -1.0
                self._remember_activity(cat, 'walk')
                return
            if choice == 'observe':
                self._remember_activity(cat, 'observe')
                self._start_observing(cat)
                return
            if choice == 'groom':
                cat.groom_until = self.t + self.rng.uniform(1.8, 3.2)
                cat.next_think = cat.groom_until + self.rng.uniform(0.2, 0.6)
                self._burst_sparkles(cat.x + 30 * cat.facing * cat.scale, cat.y - 55 * cat.scale, 2)
                self._remember_activity(cat, 'groom')
                return
            if choice == 'belly':
                if weights.get('belly', 0.0) <= 0.0:
                    continue
                self._remember_activity(cat, 'belly')
                self._enter_belly(cat)
                return
        # Запасной вариант — спокойно посидеть и осмотреться.
        self._start_observing(cat)

    def _start_chase_cursor(self, cat: Cat, kind: str, duration: float,
                            offset: tuple[float, float]) -> None:
        if cat.mode in ('dragging', 'leave'):
            return
        self._release_tv(cat)
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.mode = 'chase_cursor'
        cat.chase_kind = kind
        cat.chase_offset = offset
        cat.state_t = 0.0
        cat.state_dur = duration
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.groom_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.hop_offset = 0.0
        if kind == 'play':
            cat.pounce_start = -99.0
            cat.pounce_until = -99.0

    def _start_chase_toy(self, cat: Cat) -> None:
        if cat.mode in ('dragging', 'leave'):
            return
        if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
            return
        self._release_tv(cat)
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.mode = 'chase_toy'
        cat.state_t = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.groom_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.hop_offset = 0.0
        cat.pounce_start = -99.0
        cat.pounce_until = -99.0
        cat.toy_cd = self.t
        cat.toy_stage = ''
        cat.toy_stage_start = -99.0

    # ------------------------------------------------------------------ dragging cats
    def _cat_by_id(self, cid: int | None) -> Cat | None:
        if cid is None:
            return None
        for c in self.cats:
            if c.id == cid:
                return c
        return None

    def _drag_feet_dy(self) -> float:
        """Расстояние от точки хвата до лап на спрайтах подвешивания."""
        try:
            from .pixel_art import DRAG_FEET_DY
        except ImportError:
            return 132.0
        return float(DRAG_FEET_DY)

    def dragged_cat(self) -> Cat | None:
        return self._cat_by_id(self.dragged_cat_id)

    def begin_cat_drag(self, cat: Cat, point: QPointF | None = None) -> bool:
        if cat not in self.cats or cat.mode == 'leave':
            return False
        if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
            self._cancel_card()
        if self.dragged_cat_id is not None and self.dragged_cat_id != cat.id:
            self.end_cat_drag()
        if point is None:
            point = self.cursor
        was_tv_watcher = cat.tv_bed_id is not None
        # Вытащили зрителя — кровать освобождается почти сразу, чтобы туда успел забраться другой.
        self._release_tv(cat, delay=(TV_REASSIGN_AFTER_PULL if was_tv_watcher else None))
        cat.mode = 'dragging'
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.hop_offset = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_bed_id = None
        cat.sleep_until = 0.0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.drop_bed_id = None
        cat.drop_tv_id = None
        cat.eat_finishing = False
        cat.walk_dir = ''
        cat.step_phase = -1
        cat.facing = 1
        cat.drag_anchor_x = float(point.x())
        cat.drag_anchor_y = float(point.y())
        cat.drag_angle = 0.0
        cat.drag_ang_vel = 0.0
        cat.drag_phase = 0.0
        feet = self._drag_feet_dy() * cat.scale
        cat.x = cat.drag_anchor_x
        cat.y = cat.drag_anchor_y + feet
        self.dragged_cat_id = cat.id
        self._burst_hearts(cat.x + self.rng.uniform(-10, 10), cat.y - 98.0 * cat.scale, 2)
        self._sound('purr')
        return True

    def _update_drag(self, cat: Cat, dt: float) -> None:
        if self.dragged_cat_id != cat.id:
            cat.mode = 'landing'
            cat.state_t = 0.0
            cat.state_dur = DRAG_LANDING_SECONDS
            return
        s = cat.scale
        cat.drag_anchor_x = self.cursor.x()
        cat.drag_anchor_y = self.cursor.y()
        # Маятник: курсор вправо — тело отклоняется влево (отрицательный угол).
        target = -_clamp(self.cursor_vx / DRAG_REF_VX, -1.0, 1.0) * DRAG_MAX_ANGLE
        still = _clamp(1.0 - abs(self.cursor_vx) / 150.0, 0.0, 1.0)
        target += 0.028 * math.sin(self.t * 2.15 + cat.seed * 1.7) * still
        target += _clamp(-self.cursor_vy / 2800.0, -0.10, 0.10)
        target = _clamp(target, -0.46, 0.46)
        acc = DRAG_OMEGA * DRAG_OMEGA * (target - cat.drag_angle) - 2.0 * DRAG_ZETA * DRAG_OMEGA * cat.drag_ang_vel
        cat.drag_ang_vel = _clamp(cat.drag_ang_vel + acc * dt, -11.0, 11.0)
        # Холст подвешивания рассчитан примерно на ±0.5 рад — не даём спрайту обрезаться.
        new_angle = cat.drag_angle + cat.drag_ang_vel * dt
        if new_angle > 0.49:
            new_angle = 0.49
            cat.drag_ang_vel = min(0.0, cat.drag_ang_vel)
        elif new_angle < -0.49:
            new_angle = -0.49
            cat.drag_ang_vel = max(0.0, cat.drag_ang_vel)
        cat.drag_angle = new_angle
        # Фаза кадров не крутится механически: она ускоряется от движения и затухает.
        activity = min(1.0, abs(self.cursor_vx) / DRAG_REF_VX) + min(1.0, abs(cat.drag_ang_vel) / 3.2)
        rate = 0.85 + 4.4 * activity
        cat.drag_phase = (cat.drag_phase + dt * rate) % 6.0
        feet = self._drag_feet_dy() * s
        cat.x = cat.drag_anchor_x
        cat.y = cat.drag_anchor_y + feet
        cat.hop_offset = 0.0
        cat.phase = 0.0
        cat.step_phase = -1

    def end_cat_drag(self, cat: Cat | None = None) -> Cat | None:
        cat_id = cat.id if cat is not None else self.dragged_cat_id
        self.dragged_cat_id = None
        target = self._cat_by_id(cat_id)
        if target is None or target not in self.cats:
            return None
        if target.mode != 'dragging':
            return target
        # Точка отпускания — текущий курсор, даже если кадр физики ещё не успел обновиться.
        target.drag_anchor_x = self.cursor.x()
        target.drag_anchor_y = self.cursor.y()
        feet = self._drag_feet_dy() * target.scale
        gx = _clamp(target.drag_anchor_x, self.margin_x, self.W - self.margin_x)
        gy = _clamp(target.drag_anchor_y + feet, self.min_y, self.max_y)
        target.x = gx
        target.y = gy
        target.drag_anchor_x = gx
        target.drag_anchor_y = gy - feet
        target.mode = 'landing'
        target.state_t = 0.0
        target.state_dur = DRAG_LANDING_SECONDS
        target.hop_offset = 0.0
        target.drag_angle = 0.0
        target.drag_ang_vel = 0.0
        target.drag_phase = 0.0
        target.walk_dir = 'front'
        target.pending = ''
        target.bowl_id = None
        target.drop_bed_id = None
        target.drop_tv_id = None
        # Бросили котика на предмет — после посадки он ляжет спать на лежанку
        # или станет зрителем ТВ-кровати.
        drop_point = QPointF(gx, gy - 30.0)
        if self._bed_by_id(target.sleep_bed_id) is not None:
            target.sleep_bed_id = None
        # Ориентируемся на точку, куда встанут лапки: случайный курсор над
        # предметом не должен отправлять котика спать, если он сел мимо.
        tv_hit = self.tv_bed_at(drop_point)
        if tv_hit is not None:
            target.drop_tv_id = tv_hit.id
        else:
            bed_hit = self.bed_at(drop_point)
            if bed_hit is not None:
                target.drop_bed_id = bed_hit.id
        self._puff(gx, gy - 2.0, 4, '#f4e4e8')
        return target

    def _update_landing(self, cat: Cat, dt: float) -> None:
        u = _clamp(cat.state_t / max(0.01, cat.state_dur), 0.0, 1.0)
        # Мягкое приседание после приземления, без растягивания картинки.
        cat.hop_offset = -4.0 * math.sin(math.pi * min(1.0, u * 1.25))
        if cat.state_t >= cat.state_dur:
            cat.hop_offset = 0.0
            drop_tv_id, drop_bed_id = cat.drop_tv_id, cat.drop_bed_id
            cat.drop_tv_id = None
            cat.drop_bed_id = None
            if drop_tv_id is not None:
                tv = self._tv_bed_by_id(drop_tv_id)
                if tv is not None and self._send_cat_to_tv(cat, tv):
                    return
            if drop_bed_id is not None:
                bed = self._bed_by_id(drop_bed_id)
                if bed is not None and not self._bed_busy(bed, ignore_id=cat.id):
                    bed.owner_id = cat.id
                    self._start_going_to_sleep(cat, bed=bed)
                    return
            self._enter_sit(cat, self.rng.uniform(2.0, 4.2))

    def _bed_busy(self, bed: Bed, ignore_id: int | None = None) -> bool:
        """Занята ли лежанка спящим или идущим к ней котиком."""
        return any(c.id != ignore_id and c.sleep_bed_id == bed.id and
                   (c.mode == 'sleep' or (c.mode == 'walk' and c.pending == 'sleep'))
                   for c in self.cats)

    # ------------------------------------------------------------------ TV-кровать
    def _tv_ready_cat(self, cat: Cat) -> bool:
        if cat.mode == 'sit' or cat.mode == 'chase_cursor':
            return not (self.card is not None and self.card.carrier_id == cat.id
                        and self.card.phase in CARD_ACTIVE_PHASES)
        if cat.mode == 'walk':
            return cat.pending not in ('sleep', 'curious', 'drag')
        return False

    def tv_watcher_inside(self, bed: TvBed) -> bool:
        """Котик уже лежит в кровати (а не только бежит к ней)."""
        watcher = self._cat_by_id(bed.watcher_id)
        return watcher is not None and watcher.mode in ('watch_tv', 'sleep')

    def _tv_bed_locked(self, cat: Cat) -> bool:
        """Котик спит в ТВ-кровати по расписанию и не должен вставать до утра."""
        return (cat.mode == 'sleep' and cat.tv_bed_id is not None
                and bool(self.night_schedule) and self._scheduled_sleep_minutes() > 0)

    def _enter_tv_sleep(self, cat: Cat, bed: TvBed) -> None:
        """Уложить котика в ТВ-кровать до конца расписания сна."""
        cat.mode = 'sleep'
        cat.tv_bed_id = bed.id
        cat.x, cat.y = bed.x, bed.y
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.hop_offset = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_bed_id = None
        cat.care_request = ''
        cat.care_request_until = 0.0
        cat.sleep_until = self.t + max(1.0, self._sleep_seconds_left())
        cat.next_think = 0.0
        cat.walk_dir = ''
        cat.step_phase = -1
        self._puff(cat.x, cat.y - 5.0, 3, '#fff6ef')
        self._sound('purr')

    def _clamp_tv_position(self, x: float, y: float) -> tuple[float, float]:
        # Шире, чем было: кровать можно ставить почти к любому краю, как миску.
        return (_clamp(x, 88.0, self.W - 88.0),
                _clamp(y, 152.0, self.max_y - 10.0))

    def tv_bed_at(self, point: QPointF) -> TvBed | None:
        """Полная сценка ТВ-кровати под точкой — для броска котика на кроватку."""
        for bed in reversed(self.tv_beds):
            if QRectF(bed.x - 88.0, bed.y - 152.0, 176.0, 166.0).contains(point):
                return bed
        return None

    def tv_grip_at(self, point: QPointF) -> TvBed | None:
        """Куда нажать, чтобы тащить кровать: занятую — за телевизор, пустую — целиком."""
        for bed in reversed(self.tv_beds):
            if self.tv_watcher_inside(bed):
                rect = QRectF(bed.x + 12.0, bed.y - 98.0, 78.0, 108.0)
            else:
                rect = QRectF(bed.x - 88.0, bed.y - 152.0, 176.0, 166.0)
            if rect.contains(point):
                return bed
        return None

    def _tv_bed_by_id(self, bid: int | None) -> TvBed | None:
        if bid is None:
            return None
        for bed in self.tv_beds:
            if bed.id == bid:
                return bed
        return None

    def _send_cat_to_tv(self, cat: Cat, bed: TvBed) -> bool:
        """Отправить конкретного котика к выбранной ТВ-кровати, даже если он занят."""
        if cat not in self.cats or cat.mode in ('dragging', 'leave') or bed not in self.tv_beds:
            return False
        old = self._cat_by_id(bed.watcher_id)
        if old is not None and old.id == cat.id:
            return True
        if old is not None:
            self._evict_tv_watcher(bed)
        if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
            self._cancel_card()
        self._release_tv(cat)
        cat.mode = 'to_tv'
        cat.tv_bed_id = bed.id
        bed.watcher_id = cat.id
        cat.target_x, cat.target_y = bed.x, bed.y
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.hop_offset = 0.0
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.eat_finishing = False
        cat.walk_speed = 155.0
        cat.phase = 0.0
        return True

    def _evict_tv_watcher(self, bed: TvBed) -> None:
        old = self._cat_by_id(bed.watcher_id)
        if old is None:
            bed.watcher_id = None
            return
        if old.mode == 'sleep' and old.tv_bed_id == bed.id:
            # Соню в ТВ-кровати будит только явное действие: новая кровать, уборка или его собственный выбор.
            self._gentle_wake(old)
            bed.watcher_id = None
            return
        was_inside = old.mode == 'watch_tv'
        self._release_tv(old)
        if old in self.cats and old.mode in ('watch_tv', 'to_tv'):
            self._enter_sit(old, self.rng.uniform(1.5, 3.0))
            if was_inside:
                # Бывший зритель вылезает рядом с кроватью и не перекрывает нового.
                side = -1 if old.x <= bed.x else 1
                old.x = _clamp(bed.x + side * 110.0, self.margin_x, self.W - self.margin_x)
                old.y = _clamp(bed.y, self.min_y, self.max_y)
        bed.watcher_id = None

    def _assign_tv(self, bed: TvBed) -> Cat | None:
        if self._is_sleep_time():
            # По расписанию сна телевизор не смотрим: котики спят.
            return None
        if bed.watcher_id is not None:
            return None
        candidates = [c for c in self.cats if self._tv_ready_cat(c)]
        if not candidates:
            return None
        # По возможности чередуем зрителей: предыдущий котик уступает место другому.
        fresh = [c for c in candidates if c.id != bed.last_watcher_id]
        if fresh:
            candidates = fresh
        sitting = [c for c in candidates if c.mode == 'sit']
        pool = sitting or candidates
        cat = min(pool, key=lambda c: abs(c.x - bed.x) + abs(c.y - bed.y) * 0.4)
        return cat if self._send_cat_to_tv(cat, bed) else None

    def _tv_tick(self) -> None:
        for bed in self.tv_beds:
            if bed.id == self.hold_tv_id:
                continue
            if bed.watcher_id is not None:
                watcher = self._cat_by_id(bed.watcher_id)
                if (watcher is None or watcher.tv_bed_id != bed.id
                        or watcher.mode not in ('to_tv', 'watch_tv', 'sleep')):
                    bed.watcher_id = None
                    bed.next_at = max(bed.next_at, self.t + 1.5)
                continue
            if self.t < bed.next_at:
                continue
            if self._is_sleep_time():
                continue
            if self._assign_tv(bed) is None:
                bed.next_at = self.t + 2.0

    def place_tv_bed(self, x: float, y: float, watcher_id: int | None = None) -> TvBed | None:
        if self.wallet < TV_BED_COST:
            self.show_toast(f'Телевизор стоит {TV_BED_COST} малышариков — пока не хватает', 3.0)
            return None
        chosen = self._cat_by_id(watcher_id) if watcher_id is not None else None
        if chosen is not None and (chosen not in self.cats or chosen.mode in ('dragging', 'leave')):
            chosen = None
        # Ставим ровно туда, куда попросили: без сдвигов из-за карточки, котиков или других кроватей.
        x, y = self._clamp_tv_position(x, y)
        self.add_wallet(-TV_BED_COST)
        bed = TvBed(id=self._next_id, x=x, y=y, born=self.t, price_paid=TV_BED_COST)
        self._next_id += 1
        self.tv_beds.append(bed)
        self._burst_sparkles(x, y - 46.0, 8)
        self._puff(x, y - 4.0, 4, '#fff1e6')
        if chosen is not None:
            self._send_cat_to_tv(chosen, bed)
        else:
            self._assign_tv(bed)
        self.show_toast(
            f'Телевизор с кроватью готов! −{TV_BED_COST} малышариков · потяни — перетащить, ПКМ — убрать и вернуть монетки',
            4.6)
        return bed

    # ------------------------------------------------------------------ перетаскивание ТВ-кровати
    def held_tv_bed(self) -> TvBed | None:
        return self._tv_bed_by_id(self.hold_tv_id)

    def begin_tv_bed_drag(self, bed: TvBed, point: QPointF | None = None) -> bool:
        if (bed not in self.tv_beds or self.hold_tv_id is not None
                or self.hold_bowl_id is not None or self.hold_bed_id is not None):
            return False
        if point is None:
            point = self.cursor
        self.hold_tv_id = bed.id
        self.tv_drag_dx = bed.x - float(point.x())
        self.tv_drag_dy = bed.y - float(point.y())
        # Пока кровать держат, автопоиск зрителя не должен перехватывать её из рук.
        bed.next_at = max(bed.next_at, self.t + 1_000_000.0)
        return True

    def _follow_dragged_tv(self) -> None:
        if self.hold_tv_id is None:
            return
        bed = self._tv_bed_by_id(self.hold_tv_id)
        if bed is None:
            self.hold_tv_id = None
            return
        bed.x = self.cursor.x() + self.tv_drag_dx
        bed.y = self.cursor.y() + self.tv_drag_dy
        for cat in self.cats:
            if cat.tv_bed_id != bed.id:
                continue
            if cat.mode in ('watch_tv', 'sleep'):
                # Зритель едет вместе с кроватью.
                cat.x, cat.y = bed.x, bed.y
            elif cat.mode == 'to_tv':
                cat.target_x, cat.target_y = bed.x, bed.y

    def _cat_for_tv_drop(self, bed: TvBed) -> Cat | None:
        for cat in sorted(self.cats, key=lambda c: c.y, reverse=True):
            if cat.id == bed.watcher_id or cat.mode in ('dragging', 'leave'):
                continue
            if self._hit_cat(cat, self.cursor):
                return cat
        return None

    def end_tv_bed_drag(self) -> TvBed | None:
        bed = self._tv_bed_by_id(self.hold_tv_id)
        was_held = bed is not None and self.hold_tv_id == bed.id
        self.hold_tv_id = None
        if bed is None or bed not in self.tv_beds:
            return None
        if was_held:
            bed.x = self.cursor.x() + self.tv_drag_dx
            bed.y = self.cursor.y() + self.tv_drag_dy
        chosen = self._cat_for_tv_drop(bed)
        if chosen is not None:
            # Отпустили на котике — он становится зрителем, а кровать встаёт под него.
            bed.x, bed.y = self._clamp_tv_position(chosen.x, chosen.y)
            if self._send_cat_to_tv(chosen, bed):
                self.show_toast(f'{chosen.name} теперь смотрит телевизор ♥', 2.4)
            elif bed.watcher_id is None:
                bed.next_at = self.t + 1.5
        else:
            bed.x, bed.y = self._clamp_tv_position(bed.x, bed.y)
            if bed.watcher_id is None:
                bed.next_at = self.t + 1.5
        # После финального ограничения позиции зритель остаётся точно в кровати.
        for cat in self.cats:
            if cat.tv_bed_id != bed.id:
                continue
            if cat.mode in ('watch_tv', 'sleep'):
                cat.x, cat.y = bed.x, bed.y
            elif cat.mode == 'to_tv':
                cat.target_x, cat.target_y = bed.x, bed.y
        return bed

    def remove_tv_bed(self, bed: TvBed, *, notify: bool = True) -> int:
        """Убрать ТВ-кровать и вернуть заплаченные за неё малышарики."""
        if bed not in self.tv_beds:
            return 0
        refund = max(0, int(getattr(bed, 'price_paid', 0) or 0))
        for cat in list(self.cats):
            if cat.tv_bed_id != bed.id:
                continue
            was_inside = cat.mode == 'watch_tv'
            if cat.mode == 'sleep':
                # Котик спал в кровати — убираем её вместе с пробуждением.
                self._gentle_wake(cat)
                continue
            self._release_tv(cat)
            if cat.mode in ('watch_tv', 'to_tv'):
                self._enter_sit(cat, self.rng.uniform(1.2, 2.6))
                if was_inside:
                    # Бывший зритель вылезает рядом с тем местом, где стояла кровать.
                    side = -1 if cat.x <= bed.x else 1
                    cat.x = _clamp(bed.x + side * 110.0, self.margin_x, self.W - self.margin_x)
                    cat.y = _clamp(bed.y, self.min_y, self.max_y)
        self.tv_beds.remove(bed)
        if self.hold_tv_id == bed.id:
            self.hold_tv_id = None
        if refund and notify:
            # При массовой уборке монеты возвращаются одним общим начислением ниже.
            self.add_wallet(refund)
        self._burst_sparkles(bed.x, bed.y - 46.0, 5)
        self._puff(bed.x, bed.y - 4.0, 4, '#fff1e6')
        return refund

    def remove_bowl(self, bowl: Bowl) -> bool:
        """Убрать миску вручную. Наполнение — уже съеденное лакомство, его стоимость не возвращается."""
        if bowl not in self.bowls:
            return False
        self._remove_bowl(bowl)
        return True

    def remove_all_items(self) -> tuple[int, int]:
        """Убрать все миски, лежанки и ТВ-кровати. Возвращает (сколько убрано, сколько монет вернулось)."""
        removed = 0
        refund = 0
        for bowl in list(self.bowls):
            if self.remove_bowl(bowl):
                removed += 1
        for bed in list(self.beds):
            if self.remove_bed(bed):
                removed += 1
        for bed in list(self.tv_beds):
            refund += self.remove_tv_bed(bed, notify=False)
            removed += 1
        if refund:
            self.add_wallet(refund)
        return removed, refund

    def _update_to_tv(self, cat: Cat, dt: float) -> None:
        bed = next((b for b in self.tv_beds if b.id == cat.tv_bed_id), None)
        if bed is None or bed.watcher_id != cat.id:
            self._enter_sit(cat, self.rng.uniform(1.4, 2.8))
            return
        cat.phase += dt * 14.0
        remaining = self._step_towards(cat, bed.x, bed.y, 155.0, dt)
        cat.hop_offset = 0.0
        if remaining <= 4.0 or cat.state_t > 24.0:
            cat.x, cat.y = bed.x, bed.y
            if self._is_sleep_time():
                self._enter_tv_sleep(cat, bed)
                return
            cat.mode = 'watch_tv'
            cat.state_t = 0.0
            cat.state_dur = self.rng.uniform(17.0, 30.0)
            cat.hop_offset = 0.0
            cat.walk_dir = ''
            cat.facing = 1
            cat.step_phase = -1
            self._burst_hearts(bed.x + 6.0, bed.y - 100.0 * cat.scale, 3)

    def _update_watch_tv(self, cat: Cat, dt: float) -> None:
        bed = next((b for b in self.tv_beds if b.id == cat.tv_bed_id), None)
        if bed is None or bed.watcher_id != cat.id:
            self._enter_sit(cat, self.rng.uniform(1.6, 3.0))
            return
        cat.hop_offset = 0.0
        if self._is_sleep_time():
            # Начался режим сна — зритель укладывается в кровати до конца расписания.
            self._enter_tv_sleep(cat, bed)
            return
        if cat.state_t >= cat.state_dur:
            self._enter_sit(cat, self.rng.uniform(2.2, 4.4))

    # ------------------------------------------------------------------ прогулки за экран
    def _prepare_for_leave(self, cat: Cat) -> None:
        if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
            self._cancel_card()
        had_tv = cat.tv_bed_id is not None
        self._release_tv(cat, delay=(TV_REASSIGN_AFTER_PULL if had_tv else None))
        if self.dragged_cat_id == cat.id:
            self.dragged_cat_id = None
        cat.drag_angle = 0.0
        cat.drag_ang_vel = 0.0
        cat.drag_phase = 0.0

    def release_cats(self, cat_id: int | None = None) -> int:
        """Отпустить гулять: без cat_id — всех, с cat_id — одного конкретного."""
        targets = [c for c in self.cats if (cat_id is None or c.id == cat_id)
                   and not self._tv_bed_locked(c)]
        moved = 0
        for cat in targets:
            if cat.mode == 'leave':
                continue
            self._prepare_for_leave(cat)
            direction = -1 if cat.x < self.W / 2.0 else 1
            cat.leave_dir = direction
            cat.mode = 'leave'
            cat.state_t = 0.0
            cat.state_dur = 0.0
            cat.pending = ''
            cat.bowl_id = None
            cat.bowl_side = 0
            cat.hop_offset = 0.0
            cat.sleep_on_icon = False
            cat.sleep_key = None
            cat.sleep_until = 0.0
            cat.groom_until = -1.0
            cat.pet_until = -1.0
            cat.curious_icon = None
            cat.carrying_icon = None
            cat.eat_finishing = False
            cat.target_x = (-LEAVE_EDGE) if direction < 0 else (self.W + LEAVE_EDGE)
            cat.target_y = cat.y
            cat.facing = direction
            cat.walk_dir = 'side'
            cat.phase = 0.0
            cat.step_phase = -1
            cat.walk_speed = 145.0
            self._puff(cat.x - direction * 8.0, cat.y - 3.0, 2, '#efe2e6')
            moved += 1
        if moved:
            if cat_id is None:
                self.show_toast('Малышата ушли гулять — верни их кнопкой «Вернуть» ♥', 2.8)
            else:
                self.show_toast(f'{targets[0].name} убежала гулять ♥', 2.3)
        elif cat_id is None:
            if any(self._tv_bed_locked(c) for c in self.cats):
                self.show_toast('Сони в ТВ-кроватях остаются до конца расписания сна ♥', 2.8)
            else:
                self.show_toast('На экране уже никого нет — загляни в «Вернуть»', 2.6)
        return moved

    def _update_leave(self, cat: Cat, dt: float) -> None:
        cat.phase += dt * 11.0
        cat.walk_dir = 'side'
        remaining = self._step_towards(cat, cat.target_x, cat.target_y, 150.0, dt)
        cat.hop_offset = 0.0
        if self.t >= cat.next_dust and remaining > 10.0:
            self._dust(cat)
        if (remaining <= 2.0 or cat.x <= -110.0 or cat.x >= self.W + 110.0) and cat in self.cats:
            self.cats.remove(cat)
            cat.mode = 'away'
            cat.x = -LEAVE_EDGE if cat.leave_dir < 0 else self.W + LEAVE_EDGE
            cat.y = _clamp(cat.y, self.min_y, self.max_y)
            self.away_cats.append(cat)
            self._bowl_reminders = [e for e in self._bowl_reminders if e[1] != cat.id]

    # ------------------------------------------------------------------ перетаскивание миски
    def held_bowl(self) -> Bowl | None:
        return self._bowl_by_id(self.hold_bowl_id)

    def begin_bowl_drag(self, bowl: Bowl, point: QPointF | None = None) -> bool:
        if (bowl not in self.bowls or self.hold_bowl_id is not None
                or self.hold_tv_id is not None or self.hold_bed_id is not None):
            return False
        if point is None:
            point = self.cursor
        self.hold_bowl_id = bowl.id
        self.bowl_drag_dx = bowl.x - float(point.x())
        self.bowl_drag_dy = bowl.y - float(point.y())
        self._bowl_reminders = [e for e in self._bowl_reminders if e[2] != bowl.id]
        for cat in self.cats:
            if cat.bowl_id == bowl.id and cat.mode in ('to_food', 'to_water', 'eat', 'drink'):
                self._enter_sit(cat, self.rng.uniform(1.2, 2.4))
        bowl.empty_at = None
        bowl.pop = 0.0
        return True

    def _follow_dragged_bowl(self) -> None:
        if self.hold_bowl_id is None:
            return
        bowl = self._bowl_by_id(self.hold_bowl_id)
        if bowl is None:
            self.hold_bowl_id = None
            return
        bowl.x = self.cursor.x() + self.bowl_drag_dx
        bowl.y = self.cursor.y() + self.bowl_drag_dy

    def end_bowl_drag(self) -> Bowl | None:
        bowl = self._bowl_by_id(self.hold_bowl_id)
        was_held = bowl is not None and self.hold_bowl_id == bowl.id
        self.hold_bowl_id = None
        if bowl is None or bowl not in self.bowls:
            return None
        if was_held:
            bowl.x = self.cursor.x() + self.bowl_drag_dx
            bowl.y = self.cursor.y() + self.bowl_drag_dy
        bowl.x, bowl.y = self._adjust_bowl_position(bowl.x, bowl.y, ignore_id=bowl.id)
        bowl.empty_at = None
        bowl.pop = 0.8
        bowl.last_used = self.t
        self._burst_sparkles(bowl.x, bowl.y - 28.0, 4)
        self._puff(bowl.x, bowl.y - 4.0, 3, '#fff1e6')
        self._queue_bowl_reminder(bowl)
        if bowl.amount > 0.02:
            self._assign_bowl(bowl, limit=1)
        return bowl

    def refill_cost(self, bowl: Bowl) -> int:
        return int(REFILL_COSTS.get(bowl.kind, REFILL_COSTS['food']))

    def try_refill_bowl(self, bowl: Bowl) -> bool:
        """Пополнить миску платно. Единственный путь досыпки — кнопка «+»."""
        if bowl not in self.bowls:
            return False
        if self.hold_bowl_id == bowl.id:
            self.show_toast('Сначала поставь миску на место', 2.1)
            return False
        if bowl.amount >= 0.999:
            self.show_toast('Миска уже полная ♥', 1.9)
            return False
        cost = self.refill_cost(bowl)
        if self.wallet < cost:
            self.show_toast(f'Нужно {cost} малышариков — пока не хватает', 2.7)
            return False
        self.add_wallet(-cost)
        self.refill_bowl(bowl)
        if bowl.kind == 'food':
            self.show_toast(f'Досыпала корма: −{cost} малышариков', 2.4)
        elif bowl.kind == 'water':
            self.show_toast(f'Водичка долита: −{cost} малышариков', 2.4)
        else:
            self.show_toast(f'Вкусняшки досыпаны: −{cost} малышариков', 2.4)
        return True

    # ------------------------------------------------------------------ per-cat update
    def _update_cat(self, cat: Cat, dt: float) -> None:
        if cat.mode != 'walk':
            cat.entering = False
        cat.state_t += dt
        if self.t >= cat.next_blink_at:
            cat.blink_until = self.t + 0.13
            cat.blink_count += 1
            cat.next_blink_at = self.t + _blink_gap(cat.seed, cat.blink_count)
        mode = cat.mode
        if mode == 'dragging':
            # Наивысший приоритет: никакие другие состояния не трогают котика.
            self._update_drag(cat, dt)
            return
        if mode == 'leave':
            self._update_leave(cat, dt)
            return
        if mode == 'landing':
            self._update_landing(cat, dt)
        elif mode == 'to_tv':
            self._update_to_tv(cat, dt)
        elif mode == 'watch_tv':
            self._update_watch_tv(cat, dt)
        elif mode == 'sit':
            cat.hop_offset = 0.0
            if self.t >= cat.next_think and self.t >= cat.groom_until and self.t >= cat.pet_until:
                self._choose_idle(cat)
        elif mode == 'belly':
            cat.hop_offset = 0.0
            if cat.state_t >= cat.state_dur:
                self._enter_sit(cat, self.rng.uniform(1.8, 4.0))
        elif mode == 'walk':
            self._update_walk(cat, dt)
        elif mode == 'wake':
            u = _clamp(cat.state_t / max(0.01, cat.state_dur), 0.0, 1.0)
            cat.hop_offset = -22.0 * math.sin(math.pi * u)
            cat.groom_until = -1.0
            if cat.state_t >= cat.state_dur:
                self._begin_flee(cat)
        elif mode == 'flee':
            self._update_flee(cat, dt)
        elif mode in ('to_food', 'to_water'):
            self._update_to_bowl(cat, dt)
        elif mode in ('eat', 'drink'):
            self._update_eating(cat, dt)
        elif mode == 'chase_cursor':
            self._update_chase_cursor(cat, dt)
        elif mode == 'chase_toy':
            self._update_chase_toy(cat, dt)
        elif mode == 'joy':
            self._update_joy(cat, dt)
        elif mode == 'curious':
            self._update_icon_curious(cat, dt)
        elif mode == 'sniff_icon':
            self._update_icon_sniff(cat, dt)
        elif mode == 'drag_icon':
            self._update_icon_drag(cat, dt)
        elif mode == 'return_icon':
            self._update_icon_return(cat, dt)
        elif mode == 'fetch_card':
            self._update_fetch_card(cat, dt)
        elif mode == 'pull_card':
            self._update_pull_card(cat, dt)
        elif mode == 'sleep':
            cat.hop_offset = 0.0
            if cat.tv_bed_id is not None:
                # В ТВ-кровати котик лежит до конца расписания, даже если его "сон" давно истёк.
                bed = self._tv_bed_by_id(cat.tv_bed_id)
                if bed is None or not self._tv_bed_locked(cat):
                    self._gentle_wake(cat)
            elif cat.sleep_until > 0 and self.t >= cat.sleep_until:
                self._gentle_wake(cat)
        # страховка от NaN и вылета за границы
        min_y = 90.0 if (mode == 'sleep' or (mode == 'walk' and cat.pending == 'sleep') or mode == 'wake') else self.min_y
        entering = cat.mode == 'walk' and cat.entering
        returning_card = cat.mode == 'pull_card' and self.card is not None and self.card.phase == 'returning'
        if not (entering or returning_card):
            cat.x = _clamp(cat.x, self.margin_x, self.W - self.margin_x)
        cat.y = _clamp(cat.y, min_y, self.max_y)
        if cat.mode == 'belly':
            # Лежачий спрайт широкий и несимметричный; при развороте влево ушки
            # уезжают уже в левую сторону, поэтому край зависит от facing.
            cat.x = self._clamp_belly_x(cat.x, cat.facing)
        elif cat.mode == 'sleep':
            pad = max(self.margin_x, 82.0)
            cat.x = _clamp(cat.x, pad, max(pad, self.W - pad))
        if cat.mode in ('walk', 'to_food', 'to_water', 'to_tv', 'chase_cursor', 'chase_toy', 'flee',
                        'drag_icon', 'return_icon', 'fetch_card', 'pull_card', 'joy'):
            bucket = int(cat.phase / math.pi)
            if bucket != cat.step_phase:
                cat.step_phase = bucket
                self._sound('step')
        elif cat.step_phase != -1:
            cat.step_phase = -1

    @staticmethod
    def _walk_dir_for(dx: float, dy: float) -> str:
        """Направление ходьбы по вектору: фронт, три четверти, профиль или спина."""
        ax = abs(dx)
        if dy > 0.0:
            if dy > ax * 1.25:
                return 'front'
            if dy > ax * 0.42:
                return 'front_side'
            return 'side'
        if ax > abs(dy) * 0.62:
            return 'side'
        return 'back'

    def _step_towards(self, cat: Cat, tx: float, ty: float, speed: float, dt: float) -> float:
        dx, dy = tx - cat.x, ty - cat.y
        d = math.hypot(dx, dy)
        if d <= 1e-5:
            return 0.0
        if abs(dx) > 0.6:
            cat.facing = 1 if dx > 0 else -1
        if d > 0.5:
            cat.walk_dir = self._walk_dir_for(dx, dy)
        step = min(d, speed * dt)
        cat.x += dx / d * step
        cat.y += dy / d * step
        return max(0.0, d - step)

    def _update_walk(self, cat: Cat, dt: float) -> None:
        cat.phase += dt * 9.6
        # 120 мс на кадр среднего ряда; 22 исходных px шага × 0.5 / 0.12 с = 91.67 px/с.
        remaining = self._step_towards(cat, cat.target_x, cat.target_y, KITTEN_WALK_SPEED, dt)
        if remaining <= 2.5 or cat.state_t > 26.0:
            if cat.entering:
                cat.x, cat.y = cat.target_x, cat.target_y
            cat.entering = False
            if cat.pending == 'sleep':
                self._enter_sleep(cat)
            elif cat.pending == 'curious' and cat.curious_icon is not None:
                self._begin_icon_curious(cat)
            elif cat.pending == 'drag' and cat.curious_icon is not None:
                self._begin_icon_sniff(cat)
            elif cat.pending == 'return_icon' and cat.returning_icon is not None:
                self._begin_icon_return(cat)
            elif cat.pending == 'toy' and self.fishing:
                self._start_chase_toy(cat)
            else:
                self._enter_sit(cat)

    def _begin_flee(self, cat: Cat) -> None:
        ox, oy = cat.flee_from
        dx, dy = cat.x - ox, cat.y - oy
        d = math.hypot(dx, dy)
        if d < 4.0:
            a = self.rng.uniform(0, math.tau)
            dx, dy = math.cos(a), math.sin(a)
            d = 1.0
        nx, ny = dx / d, dy / d
        # убегает в сторону от места, где его тронули; чуть больше по горизонтали
        distance = self.rng.uniform(230.0, 360.0)
        tx = cat.x + nx * distance
        ty = cat.y + ny * distance * 0.55
        # если упёрлись в край — разворачиваем направление по оси
        if tx < self.margin_x + 12 or tx > self.W - self.margin_x - 12:
            nx = -nx
            tx = cat.x + nx * distance
        if ty < self.min_y + 12 or ty > self.max_y - 12:
            ny = -ny
            ty = cat.y + ny * distance * 0.55
        tx = _clamp(tx, self.margin_x + 4, self.W - self.margin_x - 4)
        ty = _clamp(ty, self.min_y + 4, self.max_y - 4)
        cat.mode = 'flee'
        cat.state_t = 0.0
        cat.state_dur = 1.2
        cat.target_x, cat.target_y = tx, ty
        cat.hop_offset = 0.0
        cat.next_dust = self.t
        self._say(cat, self._pick_phrase(cat, ('мяу!', 'ой!', 'я бегу!', 'лапки вперёд!')), 126.0)

    def _update_flee(self, cat: Cat, dt: float) -> None:
        cat.phase += dt * 18.5
        remaining = self._step_towards(cat, cat.target_x, cat.target_y, 305.0, dt)
        cat.hop_offset = 0.0
        if self.t >= cat.next_dust:
            self._dust(cat)
        if remaining <= 4.0 or cat.state_t >= 1.35:
            self._enter_sit(cat, self.rng.uniform(2.2, 4.2))

    def _update_to_bowl(self, cat: Cat, dt: float) -> None:
        bowl = self._bowl_by_id(cat.bowl_id)
        if bowl is None or bowl.amount <= 0.002:
            self._enter_sit(cat, self.rng.uniform(1.2, 2.6))
            return
        cat.phase += dt * 14.0
        eating = bowl.kind != 'water'
        if eating:
            # Лапы фиксируются на месте, а язык кадра 3 касается корма в центре миски.
            tx = bowl.x + cat.bowl_side * EAT_MOUTH_DX
            ty = bowl.y + BOWL_FOOD_TOP - EAT_MOUTH_DY
        else:
            tx = bowl.x + cat.bowl_side * 58.0
            ty = bowl.y + 5.0
        remaining = self._step_towards(cat, tx, ty, 148.0, dt)
        if remaining <= 3.0 or cat.state_t > 16.0:
            cat.x = tx
            cat.y = ty
            cat.facing = 1 if cat.bowl_side < 0 else -1
            cat.mode = 'eat' if eating else 'drink'
            cat.state_t = 0.0
            cat.state_dur = (4.6 if bowl.kind == 'food' else 3.2) if eating else 3.8
            cat.eat_finishing = False
            cat.hop_offset = 0.0
            bowl.last_used = self.t
            self._burst_sparkles(bowl.x, bowl.y - 34, 4)

    def _update_eating(self, cat: Cat, dt: float) -> None:
        if cat.mode == 'eat' and cat.eat_finishing:
            # Кадр 6 (облизывает носик) показывается один раз, потом обычная поза.
            if cat.state_t >= EAT_FINISH_SECONDS:
                self._burst_hearts(cat.x + cat.facing * 22, cat.y - 80 * cat.scale, 3)
                self._enter_sit(cat, self.rng.uniform(2.0, 4.2))
            return
        bowl = self._bowl_by_id(cat.bowl_id)
        if bowl is None or bowl.amount <= 0.002:
            self._enter_sit(cat, self.rng.uniform(1.5, 3.0))
            return
        rate = 0.055 if bowl.kind == 'water' else (0.080 if bowl.kind == 'food' else 0.125)
        bowl.amount = max(0.0, bowl.amount - rate * dt)
        bowl.last_used = self.t
        cat.phase += dt * 6.0
        # редкие крошки / капельки
        if self.rng.random() < dt * (8.0 if bowl.kind == 'water' else 13.0):
            if bowl.kind == 'water':
                self.add_particle('drop', bowl.x + self.rng.uniform(-14, 14), bowl.y - 23,
                                  vx=self.rng.uniform(-20, 20), vy=self.rng.uniform(-45, -16),
                                  life=0.55, size=self.rng.uniform(3.5, 6.0), color="#7cc4e8", gravity=170)
            else:
                colors = ("#b77a45", "#8d5835", "#e0ac70") if bowl.kind == 'food' else ("#f2bd62", "#fff0b4", "#e39b47")
                self.add_particle('crumb', bowl.x + self.rng.uniform(-18, 18), bowl.y - 15,
                                  vx=self.rng.uniform(-16, 16), vy=self.rng.uniform(-30, -8),
                                  life=0.5, size=self.rng.uniform(2.5, 4.2), color=self.rng.choice(colors),
                                  gravity=150, rot=self.rng.uniform(0, 90), vr=self.rng.uniform(-200, 200))
        if cat.state_t >= cat.state_dur or bowl.amount <= 0.003:
            if cat.mode == 'eat':
                cat.eat_finishing = True
                cat.state_t = 0.0
                cat.state_dur = EAT_FINISH_SECONDS
                bowl.last_used = self.t
            else:
                self._burst_hearts(cat.x + cat.facing * 22, cat.y - 80 * cat.scale, 3)
                self._enter_sit(cat, self.rng.uniform(2.0, 4.2))

    def _update_chase_cursor(self, cat: Cat, dt: float) -> None:
        cursor = self.cursor
        tx = cursor.x() + cat.chase_offset[0]
        ty = cursor.y() + cat.chase_offset[1]
        tx = _clamp(tx, self.margin_x + 4, self.W - self.margin_x - 4)
        ty = _clamp(ty, self.min_y + 4, self.max_y - 4)
        cat.phase += dt * 17.0
        remaining = self._step_towards(cat, tx, ty, 255.0, dt)
        cat.hop_offset = 0.0
        if self.t >= cat.next_dust and remaining > 8:
            self._dust(cat)
        # игривый подскок, когда почти догнал
        cursor_d = _dist(cat.x, cat.y, cursor.x(), cursor.y())
        if cursor_d < 135 and self.t >= cat.pounce_until and self.t - cat.pounce_start > 0.95:
            cat.pounce_start = self.t
            cat.pounce_until = self.t + 0.30
            self._burst_sparkles(tx, ty - 14, 3)
        if self.t < cat.pounce_until:
            u = _clamp((self.t - cat.pounce_start) / 0.30, 0, 1)
            cat.hop_offset = -15.0 * math.sin(math.pi * u)
        if cat.chase_kind == 'play' and remaining <= 14.0 and cursor_d < 104.0:
            self._start_joy(cat)
            return
        if cat.chase_kind == 'call':
            if remaining <= 10.0:
                self._burst_hearts(cat.x, cat.y - 90 * cat.scale, 3)
                self._say(cat, self._pick_phrase(cat, ('мур!', 'я тут!', 'мы пришли!', 'лапки уже здесь!')), 118.0)
                cat.look_front_until = self.t + 4.5
                self._enter_sit(cat, self.rng.uniform(2.0, 3.8))
                return
            if cat.state_t >= max(5.5, cat.state_dur):
                cat.look_front_until = self.t + 3.0
                self._enter_sit(cat)
                return
        else:
            if cat.state_t >= cat.state_dur:
                self._enter_sit(cat, self.rng.uniform(1.8, 3.4))
                return
            if cat.state_t > 0.85 and self.t - self.last_cursor_move > 1.15:
                self._say(cat, self._pick_phrase(cat, ('ну ладно~', 'ладно-ладно~', 'сдаюсь, но я ещё вернусь!', 'пойду посижу~')), 115.0)
                self._enter_sit(cat, self.rng.uniform(2.3, 4.5))
                return

    def _clamp_belly_x(self, x: float, facing: int) -> float:
        """Держит лежачего котика целиком в кадре: спрайт вытянут на 152 px в сторону головы."""
        if facing < 0:
            # При развороте влево широкие ушки и поднятые лапки — слева.
            lo = min(max(self.margin_x, 158.0), self.W - self.margin_x)
            hi = self.W - self.margin_x
        else:
            lo = self.margin_x
            hi = max(self.margin_x, self.W - 158.0)
        return _clamp(x, lo, max(lo, hi))

    def _enter_belly(self, cat: Cat) -> None:
        """Котик переворачивается на спинку — пузико готово к почёсыванию."""
        # На спинке котик вытянут на 155 px в сторону головы; у края экрана сдвигаем
        # его так, чтобы ушки и поднятые лапки не срезались ни справа, ни слева.
        cat.x = self._clamp_belly_x(cat.x, cat.facing)
        cat.mode = 'belly'
        cat.state_t = 0.0
        cat.state_dur = self.rng.uniform(9.0, 15.0)
        cat.hop_offset = 0.0
        cat.pending = ''
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.groom_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_bed_id = None
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.next_belly_at = self.t + self.rng.uniform(42.0, 68.0)
        cat.pet_until = -1.0  # поглаживание, запустившее перекат, не рисует сразу шестой кадр
        self._burst_hearts(cat.x, cat.y - 46.0 * cat.scale, 3)
        self._say(cat, 'почеши пузико ♥', 108.0)
        self._sound('purr')

    def _start_joy(self, cat: Cat) -> None:
        """Догнал(а) мышку — прыгает от радости."""
        cat.mode = 'joy'
        cat.state_t = 0.0
        cat.state_dur = self.rng.uniform(2.9, 4.1)
        cat.pending = ''
        cat.hop_offset = 0.0
        cat.carrying_icon = None
        cat.curious_icon = None
        cat.next_joy_heart = 0.0
        self._burst_hearts(cat.x, cat.y - 92.0 * cat.scale, 5)
        self._say(cat, self._pick_phrase(cat, JOY_LINES), 128.0)
        self._sound('meow')

    def _update_joy(self, cat: Cat, dt: float) -> None:
        period = 0.64
        t_in = (cat.state_t % period) / period
        cat.hop_offset = (-24.0 * math.sin(math.pi * t_in / 0.72)) if t_in < 0.72 else 0.0
        cat.phase += dt * 6.4
        if cat.state_t >= cat.next_joy_heart:
            cat.next_joy_heart = cat.state_t + 0.55
            self._burst_hearts(cat.x + self.rng.uniform(-20, 20), cat.y - 106.0 * cat.scale, 1)
        if cat.state_t >= cat.state_dur:
            cat.hop_offset = 0.0
            self._enter_sit(cat, self.rng.uniform(2.0, 4.0))

    def _praise_tick(self) -> None:
        if self.t < self.next_praise_at:
            return
        # Ночью комплименты звучат реже, чтобы не будить соню; днём — как раньше.
        self.next_praise_at = self.t + self.rng.uniform(7.0, 14.0) * (2.0 if self._is_sleep_time() else 1.0)
        cats = [c for c in self.cats if c.mode not in ('sleep', 'wake', 'fetch_card', 'pull_card',
                                                         'dragging', 'landing', 'leave', 'to_tv', 'watch_tv')]
        if not cats:
            return
        cat = self.rng.choice(cats)
        self._say(cat, self._pick_phrase(cat, TENDER_LINES), 112.0)

    def _toy_target(self, cat: Cat) -> tuple[float, float]:
        offsets = ((-56, 32), (57, 30), (-62, -6), (62, -10), (-12, 58), (10, -48))
        ox, oy = offsets[cat.id % len(offsets)]
        return (_clamp(self.fish_pos.x() + ox, self.margin_x + 4, self.W - self.margin_x - 4),
                _clamp(self.fish_pos.y() + oy, self.min_y + 4, self.max_y - 4))

    def _update_chase_toy(self, cat: Cat, dt: float) -> None:
        if not self.fishing:
            cat.toy_stage = ''
            self._enter_sit(cat, self.rng.uniform(1.5, 3.0))
            return
        tx, ty = self._toy_target(cat)
        # Три кадра удочки: присед 150 мс → прыжок с тянущимися лапками → посадка 220 мс.
        stage = cat.toy_stage
        if stage:
            elapsed = self.t - cat.toy_stage_start
            if stage == 'crouch':
                cat.hop_offset = 0.0
                if elapsed >= TOY_CROUCH_SECONDS:
                    cat.toy_stage = 'jump'
                    cat.toy_stage_start = self.t
            elif stage == 'jump':
                u = _clamp(elapsed / TOY_JUMP_SECONDS, 0.0, 1.0)
                cat.hop_offset = -44.0 * math.sin(math.pi * u)
                cat.phase += dt * 17.0
                self._step_towards(cat, tx, ty, 170.0, dt)
                if elapsed >= TOY_JUMP_SECONDS:
                    cat.toy_stage = 'land'
                    cat.toy_stage_start = self.t
                    cat.hop_offset = 0.0
            else:  # land
                cat.hop_offset = 0.0
                if elapsed >= TOY_LAND_SECONDS:
                    cat.toy_stage = ''
                    cat.toy_stage_start = -99.0
            return
        cat.phase += dt * 17.0
        remaining = self._step_towards(cat, tx, ty, 258.0, dt)
        cat.hop_offset = 0.0
        if self.t >= cat.next_dust and remaining > 12:
            self._dust(cat)
        # прыжок-цап, если рыбка рядом
        if _dist(cat.x, cat.y, self.fish_pos.x(), self.fish_pos.y()) < 150 and self.t >= cat.pounce_until and self.t - cat.pounce_start > 0.8:
            cat.pounce_start = self.t
            cat.pounce_until = self.t + TOY_CROUCH_SECONDS + TOY_JUMP_SECONDS + TOY_LAND_SECONDS
            cat.toy_stage = 'crouch'
            cat.toy_stage_start = self.t
            if abs(self.fish_pos.x() - cat.x) > 4:
                cat.facing = 1 if self.fish_pos.x() >= cat.x else -1

    def _update_fish(self, dt: float) -> None:
        if not self.fishing:
            return
        ax = self.cursor.x() - 52.0
        ay = self.cursor.y() - 18.0
        self.fish_anchor = QPointF(ax, ay)
        tx = ax
        ty = ay + 82.0
        # Пружинка с затуханием: рыбка забавно отстаёт и покачивается.
        self.fish_vx += ((tx - self.fish_pos.x()) * 135.0 - self.fish_vx * 10.5) * dt
        self.fish_vy += ((ty - self.fish_pos.y()) * 135.0 - self.fish_vy * 10.5) * dt
        self.fish_vx = _clamp(self.fish_vx, -1300.0, 1300.0)
        self.fish_vy = _clamp(self.fish_vy, -1300.0, 1300.0)
        self.fish_pos = QPointF(self.fish_pos.x() + self.fish_vx * dt, self.fish_pos.y() + self.fish_vy * dt)
        # ловим рывки лапками
        if self.t >= 0.0:
            for cat in self.cats:
                if cat.mode != 'chase_toy':
                    continue
                head_x = cat.x + cat.facing * 38.0 * cat.scale
                head_y = cat.y - 68.0 * cat.scale - cat.hop_offset * 0.2
                if _dist(head_x, head_y, self.fish_pos.x(), self.fish_pos.y()) < 45.0 and self.t >= cat.toy_cd + 0.75:
                    cat.toy_cd = self.t
                    cat.pounce_start = self.t - 0.08
                    cat.pounce_until = self.t + 0.35
                    self.fish_catches += 1
                    self.fish_vx += self.rng.uniform(-1, 1) * 380.0 + (self.fish_pos.x() - cat.x) * 3.0
                    self.fish_vy -= self.rng.uniform(170.0, 300.0)
                    self.fish_kick_until = self.t + 0.5
                    self._burst_sparkles(self.fish_pos.x(), self.fish_pos.y(), 6)
                    self._burst_hearts(cat.x + cat.facing * 22, cat.y - 95 * cat.scale, 2)
                    if self.rng.random() < 0.35:
                        self._say(cat, self._pick_phrase(cat, ('цап!', 'поймал!', 'моя рыбка!', 'лапки, хватайте!')), 126.0)

    # ------------------------------------------------------------------ separate / bowls
    def _separate_cats(self) -> None:
        """Только мягкие границы экрана.

        Котики не толкаются и не сталкиваются: они спокойно проходят друг
        сквозь друга. Убирать физику столкновений важно ещё и потому, что
        спящий или сидящий котик больше не мешает проходу остальных.
        """
        for c in self.cats:
            if c.mode in ('dragging', 'leave', 'watch_tv', 'away'):
                continue
            if c.mode == 'walk' and c.entering:
                continue
            if c.mode == 'pull_card' and self.card is not None and self.card.phase == 'returning':
                c.y = _clamp(c.y, self.min_y, self.max_y)
                continue
            c.x = _clamp(c.x, self.margin_x, self.W - self.margin_x)
            c.y = _clamp(c.y, self.min_y, self.max_y)

    def _bowl_by_id(self, bid: int | None) -> Bowl | None:
        if bid is None:
            return None
        for b in self.bowls:
            if b.id == bid:
                return b
        return None

    def _update_bowls(self, dt: float) -> None:
        for bowl in list(self.bowls):
            bowl.ripple_phase += dt * 3.2
            bowl.pop = max(0.0, bowl.pop - dt * 3.6)
            if bowl.id == self.hold_bowl_id:
                # Пока миску держат, она не исчезает и не наполняется сама.
                bowl.empty_at = None
                continue
            if bowl.amount <= 0.003:
                if bowl.empty_at is None:
                    bowl.empty_at = self.t
                elif self.t - bowl.empty_at > 2.8:
                    self._remove_bowl(bowl)
            elif bowl.empty_at is not None and bowl.amount > 0.02:
                bowl.empty_at = None

    def _remove_bowl(self, bowl: Bowl) -> None:
        if bowl in self.bowls:
            self.bowls.remove(bowl)
        if self.hold_bowl_id == bowl.id:
            self.hold_bowl_id = None
        self._bowl_reminders = [entry for entry in self._bowl_reminders if entry[2] != bowl.id]
        for cat in self.cats:
            if cat.bowl_id == bowl.id:
                self._enter_sit(cat, self.rng.uniform(1.0, 2.2))
        self._puff(bowl.x, bowl.y - 12, 4, "#f3e8ea")

    def _adjust_bowl_position(self, x: float, y: float, ignore_id: int | None = None) -> tuple[float, float]:
        x = _clamp(x, 70.0, self.W - 70.0)
        y = _clamp(y, 122.0, self.H - 154.0)
        rect = self._card_rect()
        if rect is not None and rect.adjusted(-24, -24, 24, 24).contains(QPointF(x, y)):
            candidates = [
                (rect.left() - 58.0, y),
                (rect.right() + 58.0, y),
                (x, rect.top() - 54.0),
                (x, rect.bottom() + 52.0),
            ]
            for cx, cy in candidates:
                cx = _clamp(cx, 70.0, self.W - 70.0)
                cy = _clamp(cy, 122.0, self.H - 154.0)
                if not rect.adjusted(-24, -24, 24, 24).contains(QPointF(cx, cy)):
                    x, y = cx, cy
                    break
        # не ставим миску точно на другую миску
        for b in self.bowls:
            if b.id == ignore_id:
                continue
            if _dist(x, y, b.x, b.y) < 86:
                direction = 1 if x >= b.x else -1
                x = _clamp(b.x + direction * 94.0, 70.0, self.W - 70.0)
        return x, y

    def place_bowl(self, kind: str, x: float, y: float) -> Bowl:
        kind = 'water' if kind == 'water' else ('treat' if kind in ('treat', 'treats') else 'food')
        x, y = self._adjust_bowl_position(x, y)
        same = [b for b in self.bowls if b.kind == kind]
        while len(same) >= 3:
            self._remove_bowl(same.pop(0))
        bowl = Bowl(id=self._next_id, kind=kind, x=x, y=y, amount=1.0, born=self.t,
                    last_used=self.t, pop=1.0, ripple_phase=self.rng.random() * 6.28)
        self._next_id += 1
        self.bowls.append(bowl)
        self._burst_sparkles(x, y - 26, 6)
        self._puff(x, y - 6, 3, "#fff1e6")
        self._assign_bowl(bowl, limit=1)
        self._queue_bowl_reminder(bowl)
        return bowl

    def refill_bowl(self, bowl: Bowl) -> None:
        bowl.amount = min(1.0, bowl.amount + 0.55)
        bowl.empty_at = None
        bowl.last_used = self.t
        bowl.pop = 0.8
        self._burst_sparkles(bowl.x, bowl.y - 28, 6)
        self._assign_bowl(bowl, limit=1)
        self._queue_bowl_reminder(bowl)

    def _bowl_side_in_use(self, bowl: Bowl, side: int) -> bool:
        if bowl.kind != 'water':
            # Еда — одна анимация с миской в кадре: за миской может сидеть только один котик.
            return any(c.bowl_id == bowl.id and c.mode in ('to_food', 'eat') for c in self.cats)
        return any(c.bowl_id == bowl.id and c.bowl_side == side and c.mode in ('to_water', 'drink')
                   for c in self.cats)

    def _eligible_for_bowl(self, cat: Cat, bowl: Bowl) -> bool:
        if bowl.id == self.hold_bowl_id:
            return False
        if cat.mode == 'sleep' and cat.tv_bed_id is not None:
            # Котик спит в ТВ-кровати по расписанию — не будим ради миски.
            return False
        return (cat.mode not in ('fetch_card', 'pull_card', 'wake', 'belly', 'curious', 'sniff_icon', 'drag_icon',
                                 'dragging', 'landing', 'leave', 'to_tv', 'watch_tv')
                and not (cat.mode == 'walk' and cat.pending in ('curious', 'drag'))
                and not (cat.mode in ('chase_cursor', 'chase_toy') and cat.chase_kind == 'call')
                and not (cat.bowl_id == bowl.id and cat.mode in ('to_food', 'to_water', 'eat', 'drink'))
                and not (self.card is not None and self.card.carrier_id == cat.id
                         and self.card.phase in CARD_ACTIVE_PHASES))

    def _send_cat_to_bowl(self, cat: Cat, bowl: Bowl, side: int) -> None:
        cat.mode = 'to_water' if bowl.kind == 'water' else 'to_food'
        cat.bowl_id = bowl.id
        cat.bowl_side = side
        if bowl.kind == 'water':
            cat.target_x = bowl.x + side * 58.0
            cat.target_y = bowl.y + 5.0
        else:
            cat.target_x = bowl.x + side * EAT_MOUTH_DX
            cat.target_y = bowl.y + BOWL_FOOD_TOP - EAT_MOUTH_DY
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.eat_finishing = False
        cat.pending = ''
        if cat.care_request and cat.care_request == bowl.kind:
            # Просьба исполнена: котик уже идёт к подходящей миске.
            cat.care_request = ''
            cat.care_request_until = 0.0
        cat.hop_offset = 0.0
        cat.groom_until = -1.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.sleep_until = 0.0
        cat.next_think = 0.0
        cat.curious_icon = None
        cat.carrying_icon = None

    def _queue_bowl_reminder(self, bowl: Bowl) -> None:
        """Не все малышата бегут к миске сразу: кто-то замечает её позже."""
        # Берём конкретных котиков (не того, кто уже побежал): часть придёт позже,
        # а кто-то может и не заинтересоваться.
        candidates = [c for c in self.cats if self._eligible_for_bowl(c, bowl)
                      and not any(cid == c.id and bid == bowl.id for _, cid, bid in self._bowl_reminders)]
        if not candidates:
            return
        self.rng.shuffle(candidates)
        if self.rng.random() < 0.18:
            return  # сегодня этот значок никому не приглянулся
        n = 1 + (1 if len(candidates) >= 2 and self.rng.random() < 0.40 else 0)
        n = min(n, len(candidates))
        for i, cat in enumerate(candidates[:n]):
            when = self.t + self.rng.uniform(4.5, 11.5) + i * self.rng.uniform(2.5, 5.5)
            self._bowl_reminders.append((when, cat.id, bowl.id))

    def _update_bowl_reminders(self, dt: float) -> None:
        if not self._bowl_reminders:
            return
        keep: list[tuple[float, int, int]] = []
        for when, cid, bid in self._bowl_reminders:
            if when > self.t:
                keep.append((when, cid, bid))
                continue
            bowl = self._bowl_by_id(bid)
            cat = next((c for c in self.cats if c.id == cid), None)
            if bowl is None or bowl.amount <= 0.02 or cat is None:
                continue
            if cat.mode == 'sleep' and cat.tv_bed_id is not None:
                continue
            if not self._eligible_for_bowl(cat, bowl):
                if cat.bowl_id == bowl.id and cat.mode in ('to_food', 'to_water', 'eat', 'drink'):
                    continue
                keep.append((self.t + 2.0, cid, bid))
                continue
            side = next((s for s in (-1, 1) if not self._bowl_side_in_use(bowl, s)), None)
            if side is None:
                keep.append((self.t + 2.0, cid, bid))
                continue
            self._send_cat_to_bowl(cat, bowl, side)
        self._bowl_reminders = keep

    def _assign_bowl(self, bowl: Bowl, limit: int = 1) -> int:
        assigned = 0
        for side in (-1, 1):
            if assigned >= limit:
                break
            if self._bowl_side_in_use(bowl, side):
                continue
            if bowl.kind == 'water':
                target_x, target_y = bowl.x + side * 58.0, bowl.y + 5.0
            else:
                target_x = bowl.x + side * EAT_MOUTH_DX
                target_y = bowl.y + BOWL_FOOD_TOP - EAT_MOUTH_DY
            candidates = [c for c in self.cats if self._eligible_for_bowl(c, bowl)]
            if not candidates:
                break
            # Сначала обслуживаем тех, кто сам просил покормить или попоить.
            candidates.sort(key=lambda c: (0 if c.care_request and c.care_request == bowl.kind else 1,
                                           _dist(c.x, c.y, target_x, target_y)))
            self._send_cat_to_bowl(candidates[0], bowl, side)
            assigned += 1
        return assigned

    def bowl_at(self, point: QPointF) -> Bowl | None:
        for bowl in reversed(self.bowls):
            if ((point.x() - bowl.x) / 47.0) ** 2 + ((point.y() - (bowl.y - 19.0)) / 26.0) ** 2 <= 1.0:
                return bowl
        return None

    # ------------------------------------------------------------------ interactions
    def cat_at(self, point: QPointF) -> Cat | None:
        for cat in sorted(self.cats, key=lambda c: c.y, reverse=True):
            if self._hit_cat(cat, point):
                return cat
        return None

    def _hit_cat(self, cat: Cat, point: QPointF) -> bool:
        px, py = point.x(), point.y()
        cx, cy, rx, ry = cat_hit_shape(cat, self.tv_beds)
        return ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1.0

    def poke_cat(self, cat: Cat, point: QPointF | None = None) -> str:
        """Тычок по сонному котику будит его и заставляет убежать. Проснувшегося — гладит."""
        if cat not in self.cats:
            return 'gone'
        if point is None:
            point = QPointF(cat.x, cat.y - 60.0)
        # Клик по котику-воришке (или по коту, который уже припрятал ярлык) — вернуть значок.
        if self.request_icon_return(cat):
            return 'icon_return'
        if cat.mode == 'sleep':
            if self._tv_bed_locked(cat):
                # Соню в ТВ-кровати не поднимаем: клик просто гладит.
                cat.pet_until = self.t + 1.15
                cat.last_pet = self.t
                self._burst_hearts(cat.x + self.rng.uniform(-18, 18), cat.y - 102 * cat.scale, 5)
                self._say(cat, self._pick_phrase(cat, TENDER_LINES + PET_SOUNDS), 132.0, force=True)
                self._sound('purr')
                return 'petted'
            cat.flee_from = (point.x(), point.y())
            cat.mode = 'wake'
            cat.state_t = 0.0
            cat.state_dur = 0.34
            cat.sleep_until = 0.0
            cat.sleep_bed_id = None
            cat.sleep_on_icon = False
            cat.sleep_key = None
            cat.pending = ''
            cat.bowl_id = None
            cat.bowl_side = 0
            cat.groom_until = -1.0
            cat.pet_until = -1.0
            cat.sparkle_until = -1.0
            cat.alert_until = self.t + 0.62
            cat.next_think = 0.0
            self.add_particle('bubble', cat.x + 28 * cat.scale, cat.y - 138 * cat.scale, vy=-14,
                              life=0.62, text='!', size=30, color='#4b3346')
            self._burst_sparkles(cat.x, cat.y - 55 * cat.scale, 4)
            self._sound('meow')
            return 'woke'
        if cat.mode in ('wake', 'flee'):
            self._burst_hearts(cat.x, cat.y - 80 * cat.scale, 2)
            return 'startled'
        if cat.mode == 'belly':
            cat.pet_until = self.t + 1.15
            cat.last_pet = self.t
            cat.state_dur = max(cat.state_dur, cat.state_t + 2.8)
            self._burst_hearts(cat.x + self.rng.uniform(-16, 16), cat.y - 44 * cat.scale, 6)
            self._say(cat, self._pick_phrase(cat, TENDER_LINES + PET_SOUNDS), 112.0, force=True)
            self._sound('purr')
            return 'belly_rubbed'
        was_recent_pet = (self.t - cat.last_pet) < 2.4
        cat.pet_until = self.t + 1.15
        cat.last_pet = self.t
        cat.next_think = max(cat.next_think if cat.mode == 'sit' else self.t, self.t + 2.0)
        if cat.mode == 'sit':
            cat.groom_until = -1.0
            cat.state_t = 0.0
        self._burst_hearts(cat.x + self.rng.uniform(-18, 18), cat.y - 102 * cat.scale, 5)
        if cat.mode == 'sit' and was_recent_pet and self.t >= cat.next_belly_at:
            self._enter_belly(cat)
            return 'belly'
        # На клик котик всегда отвечает тёплой фразой, а не молчит в 18% случаев.
        self._say(cat, self._pick_phrase(cat, TENDER_LINES + PET_SOUNDS), 132.0, force=True)
        self._sound('purr')
        return 'petted'

    def _return_away_to_screen(self, cat: Cat) -> None:
        """Вернуть котика, ушедшего за край экрана, в видимую компанию."""
        direction = cat.leave_dir or (1 if cat.x > self.W / 2.0 else -1)
        self.away_cats.remove(cat)
        cat.x = self.margin_x + 10.0 if direction < 0 else self.W - self.margin_x - 10.0
        cat.y = self.rng.uniform(self.min_y + 30.0, self.max_y - 10.0)
        cat.mode = 'sit'
        cat.leave_dir = 0
        cat.tv_bed_id = None
        cat.sleep_bed_id = None
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.pending = ''
        cat.hop_offset = 0.0
        cat.state_t = 0.0
        cat.state_dur = 0.0
        cat.facing = 1 if direction > 0 else -1
        cat.walk_dir = ''
        cat.groom_until = -1.0
        cat.pet_until = -1.0
        cat.sleep_until = 0.0
        cat.sleep_on_icon = False
        cat.sleep_key = None
        cat.curious_icon = None
        cat.carrying_icon = None
        cat.eat_finishing = False
        cat.toy_stage = ''
        cat.toy_stage_start = -99.0
        self.cats.append(cat)
        self._burst_hearts(cat.x, cat.y - 70.0 * cat.scale, 3)

    def _stop_leaving(self, cat: Cat) -> None:
        """Остановить котика, который уже шагает за край экрана."""
        if cat.mode != 'leave':
            return
        self._enter_sit(cat, self.rng.uniform(1.2, 2.4))
        cat.leave_dir = 0
        cat.sleep_bed_id = None

    def _gather_cats(self, cats: list[Cat]) -> int:
        offsets = ((-92, -26), (88, -20), (-118, 42), (114, 46), (-15, 76), (26, -78))
        count = 0
        first = None
        for i, cat in enumerate(cats):
            if self.card is not None and self.card.carrier_id == cat.id and self.card.phase in CARD_ACTIVE_PHASES:
                continue
            if self._tv_bed_locked(cat):
                continue  # спящего в ТВ-кровати не зовём до конца расписания
            if cat.mode in ('dragging', 'leave'):
                continue
            off = offsets[i % len(offsets)]
            self._start_chase_cursor(cat, 'call', 6.5, off)
            self._burst_sparkles(cat.x, cat.y - 95 * cat.scale, 3)
            first = first or cat
            count += 1
        if count and first is not None:
            self._say(first, self._pick_phrase(first, CALL_LINES + TENDER_LINES), 126.0)
            self._sound('meow')
        return count

    def call_cats(self) -> int:
        """Позвать всех к курсору. Заодно возвращает ушедших и уходящих."""
        for cat in list(self.away_cats):
            self._return_away_to_screen(cat)
        for cat in list(self.cats):
            if cat.mode == 'leave':
                self._stop_leaving(cat)
        return self._gather_cats(list(self.cats))

    def invite_back_cats(self) -> int:
        """Вернуть только убежавших и уходящих: остальные котики не отвлекаются."""
        returned: list[Cat] = []
        for cat in list(self.away_cats):
            self._return_away_to_screen(cat)
            returned.append(cat)
        for cat in list(self.cats):
            if cat.mode == 'leave':
                self._stop_leaving(cat)
                returned.append(cat)
        if returned:
            self._gather_cats(returned)
        return len(returned)

    def set_fishing(self, active: bool) -> None:
        active = bool(active)
        if active == self.fishing:
            return
        self.fishing = active
        if active:
            ax = self.cursor.x() - 52.0
            ay = self.cursor.y() - 18.0
            self.fish_anchor = QPointF(ax, ay)
            self.fish_pos = QPointF(ax, ay + 82.0)
            self.fish_vx = 0.0
            self.fish_vy = 0.0
            self.fish_catches = 0
            self.fish_kick_until = -99.0
            for cat in self.cats:
                if cat.mode == 'sleep' and (self.fishing_spares_sleeping or cat.tv_bed_id is not None):
                    # Пусть соня доспит; когда проснётся, сам присоединится к рыбалке.
                    continue
                if cat.mode in ('dragging', 'landing', 'leave', 'to_tv', 'watch_tv'):
                    continue
                self._start_chase_toy(cat)
            self._burst_sparkles(self.fish_pos.x(), self.fish_pos.y(), 5)
        else:
            for cat in self.cats:
                if cat.mode == 'chase_toy':
                    self._enter_sit(cat, self.rng.uniform(1.4, 3.0))
            self._burst_sparkles(self.fish_pos.x(), self.fish_pos.y(), 5)

    def _autoplay_tick(self) -> None:
        if not self.cursor_chase or self.fishing or self.card is not None:
            if self.t >= self.next_play_at:
                self.next_play_at = self.t + 4.0
            return
        if self.t < self.next_play_at:
            return
        if self.t - self.last_cursor_move > 1.05 or self.cursor_speed < 55.0:
            self.next_play_at = self.t + 2.0
            return
        candidates = [c for c in self.cats if c.mode == 'sit' and self.t >= c.pet_until
                      and self.t >= c.groom_until]
        if not candidates:
            candidates = [c for c in self.cats if c.mode == 'walk' and c.pending not in ('sleep', 'curious', 'drag')]
        if candidates and self.rng.random() < 0.78:
            cat = min(candidates, key=lambda c: _dist(c.x, c.y, self.cursor.x(), self.cursor.y()))
            side = -1 if cat.x < self.cursor.x() else 1
            self._start_chase_cursor(cat, 'play', self.rng.uniform(4.0, 5.8), (side * 62.0, 22.0))
            self._burst_sparkles(cat.x, cat.y - 96 * cat.scale, 3)
            self.next_play_at = self.t + self.rng.uniform(11.0, 18.0)
        else:
            self.next_play_at = self.t + self.rng.uniform(4.0, 8.0)

    # ------------------------------------------------------------------ romantic card
    def _next_quote_index(self) -> int:
        if not self.quote_seen:
            idx = 0
        else:
            pool = [i for i in range(len(ROMANTIC_QUOTES)) if i not in self.quote_seen[-2:]]
            if not pool:
                pool = [i for i in range(len(ROMANTIC_QUOTES)) if i != self.quote_seen[-1]]
            idx = self.rng.choice(pool)
        self.quote_seen.append(idx)
        if len(self.quote_seen) > 40:
            self.quote_seen = self.quote_seen[-30:]
        return idx

    def _card_layout(self) -> tuple[float, float, float, float]:
        # Открытка помещается между верхом экрана и панелью.
        cw, ch = CARD_W, CARD_H
        if ch > self.H - 214.0:
            factor = max(0.55, (self.H - 214.0) / ch)
            cw *= factor
            ch *= factor
        top = 58.0
        avail_top = top + 18.0
        avail_bottom = self.H - 148.0
        cy = (avail_top + avail_bottom) / 2.0 - 6.0
        tx = (self.W - cw) / 2.0
        ty = max(top, cy - ch / 2.0)
        if ty + ch > self.H - 138.0:
            ty = max(24.0, self.H - 138.0 - ch)
        return tx, ty, cw, ch

    def request_card(self, manual: bool = False) -> bool:
        if self.card is not None:
            if self.card.phase == 'settled':
                if manual:
                    self.card.quote_idx = self._next_quote_index()
                    self.card.bounce = 0.0
                    self.card.flip_t = 0.42
                    self.card.last_touch_t = self.t
                    self._burst_hearts(self.card.x + self.card.w / 2, self.card.y + 35, 6)
                    self.show_toast("Ещё немного тёплых слов для тебя ♥", 2.8)
                return False
            return False
        # выбираем того, кто понесёт открытку; ушедшие гулять не в счёт
        if not self.cats:
            if manual:
                self.show_toast('Никого нет рядом — позови малышат с прогулки ♥', 2.6)
            return False
        # Котика, спящего в ТВ-кровати по расписанию, не поднимаем даже ради открытки.
        pool = [c for c in self.cats if not self._tv_bed_locked(c)]
        if not pool:
            if manual:
                self.show_toast('Все котики спят в ТВ-кроватях — попробуй чуть позже ♥', 2.2)
            return False
        idle = [c for c in pool if c.mode == 'sit' and self.t >= c.groom_until]
        if not idle:
            idle = [c for c in pool if c.mode == 'walk' and c.pending not in ('sleep', 'curious', 'drag')]
        if not idle:
            idle = [c for c in pool if c.mode not in ('wake', 'fetch_card', 'pull_card',
                                                       'dragging', 'landing', 'leave', 'to_tv', 'watch_tv')]
        if not idle:
            if not manual:
                return False
            self.show_toast('Сейчас все заняты — попробуй чуть позже ♥', 2.2)
            return False
        carrier = min(idle, key=lambda c: abs(c.x - self.W * 0.5))
        if carrier.mode == 'sleep' and not manual:
            return False
        # Если котик спит — просто будим его ради такого дела.
        carrier.sleep_on_icon = False
        carrier.sleep_key = None
        carrier.sleep_until = 0.0
        carrier.groom_until = -1.0
        carrier.pet_until = -1.0
        carrier.bowl_id = None
        carrier.bowl_side = 0
        carrier.pending = ''
        carrier.hop_offset = 0.0
        carrier.pull_frame = 0
        carrier.pull_wait_finish = False
        # Новый котик смотрит влево на фото и пятится вправо; фото выезжает слева.
        side = -1
        tx, ty, cw, ch = self._card_layout()
        entry_x = 90.0
        entry_y = _clamp(ty + ch * 0.77, self.min_y + 20, self.max_y - 4)
        carrier.mode = 'fetch_card'
        carrier.state_t = 0.0
        carrier.state_dur = 0.0
        carrier.target_x, carrier.target_y = entry_x, entry_y
        carrier.next_think = 0.0
        self.card = CardState(phase='fetch', x=tx, y=ty, w=cw, h=ch, target_x=tx, target_y=ty,
                              quote_idx=self._next_quote_index(), side=side, carrier_id=carrier.id,
                              base_w=CARD_W, base_h=CARD_H)
        if manual:
            self.show_toast("Смотри, что несут малышата…", 2.6)
        return True

    def _update_fetch_card(self, cat: Cat, dt: float) -> None:
        cat.phase += dt * 16.0
        remaining = self._step_towards(cat, cat.target_x, cat.target_y, 235.0, dt)
        if self.t >= cat.next_dust and remaining > 10:
            self._dust(cat)
        if remaining <= 5.0 or cat.state_t > 5.0:
            self._begin_pull_card(cat)

    def _pull_card_x(self, cat: Cat, card: CardState) -> float:
        return cat.x + PULL_GAP if card.side > 0 else cat.x - PULL_GAP - card.w

    def _begin_pull_card(self, cat: Cat) -> None:
        card = self.card
        if card is None:
            self._enter_sit(cat)
            return
        entry_x = cat.target_x
        target_y = _clamp(card.target_y + card.h * 0.77, self.min_y + 20, self.max_y - 4)
        cat.mode = 'pull_card'
        cat.state_t = 0.0
        cat.bowl_id = None
        cat.bowl_side = 0
        cat.hop_offset = 0.0
        cat.look_front_until = -1.0
        cat.phase = 0.0
        cat.step_phase = 0
        cat.pull_frame = 0
        cat.pull_wait_finish = False
        # Котик смотрит влево на фото и пятится вправо.
        cat.facing = 1 if card.side > 0 else -1
        cat.x = entry_x
        cat.y = target_y
        cat.target_x = card.target_x - PULL_GAP if card.side > 0 else card.target_x + card.w + PULL_GAP
        cat.target_y = target_y
        # Сначала только котик с верёвочкой: фото целиком за краем и не рисуется.
        card.phase = 'straining'
        card.state_t = 0.0
        card.x = self._pull_card_x(cat, card)
        card.y = card.target_y
        self._burst_sparkles(cat.x + cat.facing * 52.0, cat.y - 86.0, 4)

    def _update_pull_card(self, cat: Cat, dt: float) -> None:
        card = self.card
        if card is None:
            self._enter_sit(cat)
            return
        if card.phase == 'returning':
            offscreen = (card.x + card.w <= 0.0) if card.side > 0 else (card.x >= self.W)
            if offscreen:
                self._finish_card_return(cat)
                return
        cat.facing = 1 if card.side > 0 else -1
        cat.phase = 0.0
        cat.step_phase = 0
        cat.hop_offset = 0.0
        if card.phase == 'straining':
            # Первое усилие: упирается лапками и натягивает верёвочку. Фото ещё за краем.
            card.x = self._pull_card_x(cat, card)
            card.y = card.target_y
            if cat.state_t >= PULL_STRAIN_SECONDS:
                card.phase = 'pulling'
                card.state_t = 0.0
                cat.state_t = 0.0
                cat.pull_frame = 0
                cat.pull_wait_finish = False
                self._burst_sparkles(card.x + card.w / 2.0, card.y + card.h * 0.64, 5)
            return
        frame_idx = pull_frame_index(cat.state_t)
        if cat.pull_wait_finish:
            # Фото уже полностью выехало: доигрываем текущий кадр-шаг и только потом садимся.
            if frame_idx != cat.pull_frame:
                if card.phase == 'returning':
                    self._finish_card_return(cat)
                else:
                    self._settle_card(cat)
            else:
                card.x = self._pull_card_x(cat, card)
                card.y = card.target_y
            return
        if frame_idx != cat.pull_frame:
            # Смена позы = постановка лапы: котик и фото сдвигаются на короткий шаг.
            steps = (frame_idx - cat.pull_frame) % len(PULL_FRAME_SECONDS)
            cat.pull_frame = frame_idx
            remaining = abs(cat.target_x - cat.x)
            advance = min(PULL_STEP * steps, remaining)
            if advance > 0.0:
                cat.x += (1.0 if cat.target_x > cat.x else -1.0) * advance
                self._sound('step')
            if remaining - advance <= 0.01:
                cat.x = cat.target_x
                cat.pull_wait_finish = True
        card.x = self._pull_card_x(cat, card)
        card.y = card.target_y

    def _settle_card(self, cat: Cat) -> None:
        card = self.card
        if card is None:
            self._enter_sit(cat)
            return
        card.x = card.target_x
        card.y = card.target_y
        card.phase = 'settled'
        card.state_t = 0.0
        card.settle_t = self.t
        card.last_touch_t = self.t
        card.bounce = 0.0
        self._burst_hearts(card.x + card.w / 2, card.y + 90, 10)
        self._burst_sparkles(card.x + card.w / 2, card.y + 45, 10)
        self._enter_sit(cat, self.rng.uniform(4.5, 7.0))
        if abs(cat.x - (card.x + card.w / 2)) < 120:
            cat.x = card.x - 46 if cat.x < card.x + card.w / 2 else card.x + card.w + 46
            cat.x = _clamp(cat.x, self.margin_x, self.W - self.margin_x)
        # Отпустил верёвочку — сидит и довольно смотрит на вытянутое фото.
        cat.facing = 1 if cat.x < card.x + card.w / 2 else -1
        self.next_card_at = self.t + self.rng.uniform(185.0, 360.0)

    def _card_carrier_ready(self, card: CardState) -> Cat | None:
        carrier = self._cat_by_id(card.carrier_id)
        if carrier is None or carrier not in self.cats or carrier.mode != 'sit':
            return None
        expected_x = card.x - PULL_GAP if card.side > 0 else card.x + card.w + PULL_GAP
        expected_y = _clamp(card.y + card.h * 0.77, self.min_y + 20.0, self.max_y - 4.0)
        if abs(carrier.x - expected_x) > 70.0 or abs(carrier.y - expected_y) > 90.0:
            return None
        return carrier

    def touch_card(self) -> None:
        """Клик по открытке продлевает её пребывание на столе."""
        if self.card is not None:
            self.card.last_touch_t = self.t

    def _start_card_return(self, card: CardState) -> bool:
        carrier = self._card_carrier_ready(card)
        if carrier is None:
            return False
        carrier.card_return_x = carrier.x
        carrier.card_return_y = carrier.y
        carrier.mode = 'pull_card'
        carrier.state_t = 0.0
        carrier.phase = 0.0
        carrier.step_phase = 0
        carrier.pull_frame = 0
        carrier.pull_wait_finish = False
        carrier.bowl_id = None
        carrier.bowl_side = 0
        carrier.hop_offset = 0.0
        carrier.groom_until = -1.0
        carrier.pet_until = -1.0
        carrier.facing = 1 if card.side > 0 else -1
        if card.side > 0:
            carrier.target_x = -PULL_GAP - card.w - 30.0
        else:
            carrier.target_x = self.W + PULL_GAP + card.w + 30.0
        carrier.target_y = carrier.y
        card.phase = 'returning'
        card.state_t = 0.0
        card.x = self._pull_card_x(carrier, card)
        card.y = card.target_y
        self._sound('meow')
        self._say(carrier, self._pick_phrase(carrier, (
            'мяу~', 'фото пора вернуть~', 'я уберу фото в галерею~', 'пусть фото отдохнёт~')), 118.0, force=True)
        return True

    def _finish_card_return(self, cat: Cat) -> None:
        if self.card is not None:
            self.card = None
        self.next_card_at = self.t + self.rng.uniform(120.0, 240.0)
        self._begin_entering(cat, cat.card_return_x, cat.card_return_y)

    def _auto_retire_card(self, card: CardState) -> None:
        who = self._cat_by_id(card.carrier_id)
        if who is None or who not in self.cats:
            who = min(self.cats, key=lambda c: abs(c.x - (card.x + card.w / 2.0))) if self.cats else None
        if who is not None:
            self._sound('meow')
            self._say(who, 'мяу~', 118.0, force=True)
        self.close_card()

    def _update_card(self, dt: float) -> None:
        card = self.card
        if card is None:
            return
        card.bounce += dt
        card.state_t += dt
        if card.flip_t > 0:
            card.flip_t = max(0.0, card.flip_t - dt)
        if card.phase == 'closing':
            card.closing_t += dt
            if card.closing_t >= 0.24:
                cx = card.x + card.w / 2
                cy = card.y + card.h / 2
                self.card = None
                self._burst_hearts(cx, cy, 8)
                self._burst_sparkles(cx, cy, 6)
                self.next_card_at = self.t + self.rng.uniform(180.0, 330.0)
        elif card.phase == 'settled':
            if self.t - card.last_touch_t >= CARD_IDLE_RETURN_SECONDS:
                if not self._start_card_return(card):
                    self._auto_retire_card(card)
                return
            # иногда сердечки сами поднимаются от открытки
            if self.rng.random() < dt * 1.8:
                self.add_particle('heart', card.x + self.rng.uniform(card.w * 0.1, card.w * 0.9), card.y + card.h - 20,

                                  vx=self.rng.uniform(-14, 14), vy=self.rng.uniform(-42, -22),
                                  life=self.rng.uniform(1.2, 2.0), size=self.rng.uniform(8, 13),
                                  color=self.rng.choice(("#ff9cb6", "#ffd0dd", "#ffcf80")),
                                  gravity=-6, rot=self.rng.uniform(-20, 20), vr=self.rng.uniform(-20, 20))

    def close_card(self) -> bool:
        if self.card is not None and self.card.phase == 'settled':
            self.card.phase = 'closing'
            self.card.closing_t = 0.0
            self._burst_sparkles(self.card.x + self.card.w - 37, self.card.y + 36, 4)
            return True
        return False

    def _cancel_card(self) -> None:
        if self.card is None:
            return
        carrier_id = self.card.carrier_id
        self.card = None
        for cat in self.cats:
            if cat.id == carrier_id and cat.mode in ('fetch_card', 'pull_card'):
                self._enter_sit(cat)
        self.next_card_at = self.t + 90.0

    def _auto_card_tick(self) -> None:
        if not self.auto_cards:
            return
        if self.t < self.next_card_at:
            return
        if self.card is not None or self.fishing:
            self.next_card_at = self.t + 8.0
            return
        started = self.request_card(manual=False)
        if not started:
            self.next_card_at = self.t + 12.0

    # ------------------------------------------------------------------ timers: particles etc.
    def _update_particles(self, dt: float) -> None:
        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += p.gravity * dt
            p.rot += p.vr * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0.0]
        # лёгкое затухание скорости курсора
        self.cursor_speed *= max(0.0, 1.0 - dt * 3.0)

    # ------------------------------------------------------------------ маленькие подсказки для тестов
    def sleeping_cats(self) -> list[Cat]:
        return [c for c in self.cats if c.mode == 'sleep']

    def summary(self) -> dict:
        return {
            "time": round(self.t, 2),
            "cats": [{"name": c.name, "mode": c.mode, "x": round(c.x, 1), "y": round(c.y, 1)} for c in self.cats],
            "bowls": [{"id": b.id, "kind": b.kind, "amount": round(b.amount, 2)} for b in self.bowls],
            "fishing": self.fishing,
            "card": ({"phase": self.card.phase, "quote": ROMANTIC_QUOTES[self.card.quote_idx]} if self.card else None),
        }


__all__ = ["World", "Cat", "Bowl", "Particle", "CardState", "ROMANTIC_QUOTES", "MOMENTS",
           "CARD_W", "CARD_H", "PULL_GAP", "PULL_STRAIN_SECONDS", "CARD_ACTIVE_PHASES",
           "CARD_IDLE_RETURN_SECONDS",
           "BOWL_FOOD_TOP", "STYLES", "style_for_key"]
