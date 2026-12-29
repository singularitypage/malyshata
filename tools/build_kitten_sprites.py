"""Сборка игровых спрайтов из утверждённых листов: позы, еда, фото, подвешивание, ходьба и ТВ."""
from __future__ import annotations

import json
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tools' / 'kitten_sources'
OUT = ROOT / 'malyshata' / 'assets' / 'kittens'
CANVAS_W, CANVAS_H = 280, 208
ANCHOR_X, ANCHOR_Y = 112, 184
ALPHA_CUT = 32
WALK_FRAME_SECONDS = 0.12
WALK_STRIDE_SRC = 22.0
WALK_SPEED = WALK_STRIDE_SRC * 0.50 / WALK_FRAME_SECONDS
SHEET12 = ['sit_front', 'sit_quarter', 'sit_profile', 'sit_back',
           'walk_1', 'walk_2', 'walk_3', 'walk_4', 'sleep', 'crouch', 'jump', 'land']
SHEET6 = ['belly_1', 'belly_2', 'belly_3', 'belly_4', 'belly_5', 'belly_6']
SKINS = ('orange', 'tuxedo', 'white', 'busya')
# Три старых исходных скина используем как есть; три окраса красим по той же форме/мордочке.
# Буся — собственный белый котик с угольным полосатым хвостом: у него свои листы на все действия.
STYLE_SKIN = {'busya': 'busya', 'persik': 'orange', 'chernika': 'tuxedo', 'miya': 'white',
              'luna': 'luna', 'tofu': 'tofu', 'vanil': 'vanil'}


def largest_component(mask):
    h, w = mask.shape; seen = np.zeros((h, w), bool); best = []
    for y, x in zip(*np.where(mask)):
        if seen[y, x]: continue
        q = deque([(int(y), int(x))]); seen[y, x] = True; pts = []
        while q:
            cy, cx = q.popleft(); pts.append((cy, cx))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and not seen[ny, nx] and mask[ny, nx]:
                        seen[ny, nx] = True; q.append((ny, nx))
        if len(pts) > len(best): best = pts
    out = np.zeros((h, w), bool)
    if best:
        yy, xx = zip(*best); out[list(yy), list(xx)] = True
    return out


def clean_tight(cell: Image.Image) -> Image.Image:
    a = np.array(cell.convert('RGBA')); main = largest_component(a[..., 3] >= ALPHA_CUT)
    ys, xs = np.where(main); x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    sel = main[y0:y1, x0:x1]; crop = a[y0:y1, x0:x1]; out = np.zeros_like(crop)
    out[..., :3][sel] = crop[..., :3][sel]; out[..., 3][sel] = crop[..., 3][sel]
    return Image.fromarray(out, 'RGBA')


def cut_white_background(img: Image.Image) -> Image.Image:
    """Срезает белый фон у листа без готовой прозрачности (walk_busya.png — RGB).

    Белое, связанное с краем листа, становится прозрачным; тёмный контур не пускает
    заливку на белую шерсть. Кромка контура получает частичную альфу и очищается от
    белого, чтобы на тёмных обоях не оставалось светлой каймы.
    """
    rgb = np.asarray(img.convert('RGB'), dtype=np.float32)
    h, w = rgb.shape[:2]
    # 1. Фон — светлые пиксели, связанные с краем листа (заливка от углов).
    mask = Image.fromarray(np.where(rgb.min(axis=2) >= 245.0, 255, 0).astype('uint8'), 'L').copy()
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if mask.getpixel((x, y)) == 255:
            ImageDraw.floodfill(mask, (x, y), 128, thresh=0)
    bg = np.asarray(mask) == 128
    alpha = np.ones((h, w), np.float32)
    alpha[bg] = 0.0
    # 2. Кромка: пиксели в 2 px от фона — смесь белого и цвета контура.
    pad = np.pad(bg, 2, constant_values=False)
    band = np.zeros((h, w), bool)
    for dy in range(5):
        for dx in range(5):
            band |= pad[dy:dy + h, dx:dx + w]
    band &= ~bg
    ys, xs = np.where(band)
    if ys.size:
        # Самый тёмный сосед — опорный цвет сплошного контура.
        best = np.full(ys.size, np.inf, np.float32)
        ref = np.zeros((ys.size, 3), np.float32)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                yy = np.clip(ys + dy, 0, h - 1); xx = np.clip(xs + dx, 0, w - 1)
                lum = rgb[yy, xx].mean(axis=1)
                lum = np.where(bg[yy, xx], np.inf, lum)
                better = lum < best
                best[better] = lum[better]
                ref[better] = rgb[yy[better], xx[better]]
        colours = rgb[ys, xs]
        white = np.float32(255.0)
        d = ref - white; x = colours - white
        denom = (d * d).sum(axis=1)
        a = np.where(denom > 1e-6, (x * d).sum(axis=1) / np.maximum(denom, 1e-6), 1.0)
        a = np.clip(a, 0.0, 1.0)
        alpha[ys, xs] = a
        part = (a > 0.0) & (a < 1.0)
        if part.any():
            # Убираем белую подмешку: C = a*F + (1-a)*W  =>  F = W + (C-W)/a.
            rgb = rgb.copy()
            rgb[ys[part], xs[part]] = np.clip(white + (colours[part] - white) / a[part, None], 0.0, 255.0)
    return Image.fromarray(np.dstack([rgb, alpha * 255.0]).astype(np.uint8), 'RGBA')


def load_rgba_sheet(path: Path) -> Image.Image:
    """Открыть лист как RGBA; лист без прозрачности или с полностью непрозрачным фоном
    сначала очищается от белого фона (у walk_busya.png его не было в альфа-канале)."""
    raw = Image.open(path)
    rgba = raw.convert('RGBA')
    if raw.mode == 'RGBA' and rgba.getchannel('A').getextrema()[0] < 255:
        return rgba
    return cut_white_background(rgba)


def normalised(img: Image.Image, scale: float, ax: float, ay: float,
               canvas_w: int = CANVAS_W, canvas_h: int = CANVAS_H,
               anchor_x: int = ANCHOR_X, anchor_y: int = ANCHOR_Y) -> Image.Image:
    tw, th = max(1, round(img.width * scale)), max(1, round(img.height * scale))
    r = img.resize((tw, th), Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    left = round(anchor_x - ax * scale); top = round(anchor_y - ay * scale)
    assert left >= 0 and top >= 0 and left + tw <= canvas_w and top + th <= canvas_h, (left, top, tw, th)
    canvas.alpha_composite(r, (left, top))
    arr = np.array(canvas); arr[..., 3][arr[..., 3] < 8] = 0
    return Image.fromarray(arr, 'RGBA')


def eye_blink(img: Image.Image, boxes, fill='auto', arc=(78, 47, 30)) -> Image.Image:
    """Закрытый глаз: закрашиваем глаз и рисуем короткую тёмную дугу."""
    im = img.copy(); d = ImageDraw.Draw(im); px = im.load()
    for (x0, y0, x1, y1) in boxes:
        w, h = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if fill == 'auto':
            cols = []
            for xx in range(x0 - 5, x1 + 6):
                for yy in (y0 - 4, y0 - 3, y1 + 2, y1 + 3):
                    if 0 <= xx < im.width and 0 <= yy < im.height:
                        r, g, b, a = px[xx, yy]
                        if a > 100 and r > 190 and g > 120:
                            cols.append((r, g, b))
            cols.sort(); fc = cols[len(cols) // 2] if cols else (247, 165, 94)
        else:
            fc = tuple(fill)
        d.ellipse((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=fc + (255,))
        d.arc((x0 - 1, cy - h * 0.22, x1 + 1, cy + h * 0.31), start=200, end=340,
              fill=tuple(arc) + (255,), width=8)
    return im


def lift_back(img: Image.Image, amp: float) -> Image.Image:
    """Дыхание: поднимается только верхняя дуга спинки; голова и лапы не двигаются."""
    arr = np.array(img).copy(); h, w = arr.shape[:2]; xs = np.arange(w)[None, :]; ys = np.arange(h)[:, None]
    wx = np.clip(1.0 - ((xs - 78.0) / 70.0) ** 2, 0.0, 1.0)
    wy = np.clip((118.0 - ys) / 95.0, 0.0, 1.0)
    d = np.rint(amp * wx * wy).astype(int); rows = np.clip(np.arange(h)[:, None] + d, 0, h - 1)
    out = arr.copy(); where = d > 0
    out[where] = arr[rows[where], np.broadcast_to(np.arange(w)[None, :], (h, w))[where]]
    return Image.fromarray(out, 'RGBA')


# Координаты глаз — по своим же листам каждого скина (tight-координаты после обрезки).
EYE_BOXES = {
    'orange': {1: [(54, 92, 108, 140), (154, 92, 207, 140)], 2: [(110, 97, 165, 146), (204, 92, 245, 138)]},
    'white':  {1: [(59, 91, 114, 141), (159, 91, 214, 141)], 2: [(133, 91, 190, 142), (231, 86, 271, 133)]},
    'tuxedo': {1: [(59, 92, 114, 141), (158, 91, 210, 141)], 2: [(133, 92, 188, 142), (230, 86, 270, 132)]},
    # Буся: серый глаз слева и карий справа; квадратики накрывают глаз целиком, включая ресницы.
    'busya': {1: [(39, 92, 105, 143), (142, 83, 209, 139)], 2: [(90, 96, 178, 146), (199, 84, 254, 135)]},
}


def build_base(skin: str) -> dict[str, Image.Image]:
    s12 = load_rgba_sheet(SRC / f'{skin}_12.png')
    s6 = load_rgba_sheet(SRC / f'{skin}_6.png')
    assert s12.size == (1448, 1086) and s6.size == (1536, 1024)
    cw, ch = s12.width // 4, s12.height // 3; twelve = []
    for i in range(12):
        r, c = divmod(i, 4); twelve.append(clean_tight(s12.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))))
    cw, ch = s6.width // 3, s6.height // 2; six = []
    for i in range(6):
        r, c = divmod(i, 3); six.append(clean_tight(s6.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))))
    # единая играбельная высота: сидящий в три четверти кадр = 145 px, лист 6 = тем же масштабом
    scale12 = 0.50 * 290.0 / twelve[1].height
    scale6 = 0.39 * 371.0 / six[0].height
    frames = {}
    for name, img in zip(SHEET12, twelve):
        frames[name] = normalised(img, scale12, img.width / 2.0, float(img.height))
    for idx, img in enumerate(six):
        if idx == 0:
            ax, ay = img.width / 2.0, float(img.height)
        elif idx == 1:
            ax, ay = img.width * 120.0 / 364.0, float(img.height)
        else:
            ys = np.where((np.array(img)[:, :, 3] >= 32)[:, 96:106].any(axis=1))[0]
            ax, ay = 100.0, float(ys.max() + 1)
        frames[SHEET6[idx]] = normalised(img, scale6, ax, ay)
    # blink: те же спокойные кадры с закрытыми иглами
    for idx, name in ((1, 'sit_front'), (2, 'sit_quarter')):
        if skin == 'tuxedo':
            b = eye_blink(twelve[idx - 1], EYE_BOXES[skin][idx], fill=(57, 48, 56), arc=(248, 233, 225))
        else:
            b = eye_blink(twelve[idx - 1], EYE_BOXES[skin][idx])
        frames[name + '_blink'] = normalised(b, scale12, b.width / 2.0, float(b.height))
    for amp in (1, 2):
        b = lift_back(twelve[8], amp)
        frames[f'sleep_breath_{amp}'] = normalised(b, scale12, b.width / 2.0, float(b.height))
    return frames


def tint(im: Image.Image, mul) -> Image.Image:
    a = np.array(im).astype(np.float32); a[..., :3] = np.clip(a[..., :3] * np.array(mul), 0, 255)
    return Image.fromarray(a.astype('uint8'), 'RGBA')


def lighten(im: Image.Image, f: float) -> Image.Image:
    # Peach = orange coat, подсветлённая только шерсть: тёмный контур и глаза не выцветают.
    a = np.array(im).astype(np.float32); bright = a[..., 0] > 130
    a[..., :3][bright] = a[..., :3][bright] + (255 - a[..., :3][bright]) * f
    return Image.fromarray(a.astype('uint8'), 'RGBA')


def alpha_bands(mask: np.ndarray):
    out, start = [], None
    for i, on in enumerate(mask):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append((start, i)); start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def split_color_sheet(path: Path):
    """Цветной лист действий 4×6: 4 строки-окраса, 6 кадров. Возвращает строки (кадр, anchor_x, anchor_y)."""
    img = load_rgba_sheet(path); a = np.array(img); mask = a[..., 3] >= ALPHA_CUT
    row_bands = alpha_bands(mask.any(axis=1)); assert len(row_bands) == 4, row_bands
    rows = []; cell_w = img.width / 6.0
    for y0, y1 in row_bands:
        col_bands = alpha_bands(mask[y0:y1].any(axis=0)); assert len(col_bands) == 6, col_bands
        row = []
        for c, (x0, x1) in enumerate(col_bands):
            ys = np.where(mask[y0:y1, x0:x1].any(axis=1))[0]
            top, bottom = y0 + int(ys.min()), y0 + int(ys.max()) + 1
            crop = Image.fromarray(a[top:bottom, x0:x1].copy(), 'RGBA')
            # Клетки листа 256 px: общий центр клетки держит лапки на месте, низ — линия пола.
            row.append((crop, (c + 0.5) * cell_w - x0, float(bottom - top)))
        rows.append(row)
    return rows


ACTION_SCALE = 0.78
PULL_FRAME_SECONDS = (0.18, 0.12, 0.12, 0.18, 0.12, 0.12)
PULL_STEP_SRC = 26.0
# Видимый кончик верёвочки: расстояние влево от центра клетки и высота над линией лап.
PULL_ROPE_TIP_SRC = ((118.0, -58.5), (108.0, -59.0), (117.0, -59.5),
                     (124.0, -58.0), (118.0, -59.5), (123.0, -59.0))
EAT_SCALE = 0.70
# Кадр 3: кончик языка чуть правее опоры лап и на 4 исходных px выше её линии.
EAT_MOUTH_SRC = (48.0, -4.0)
EAT_FRAME_SECONDS = 0.14
EAT_BITE_SECONDS = 0.22
EAT_FINISH_SECONDS = 0.14
EAT_LOOP_FRAMES = (2, 3, 4, 5, 4, 5)

# ---- Листы обновления 1.13: болтающийся котик, прогулки в четырёх ракурсах, ТВ-лежанка ----
# Строки всех новых цветных листов сверху вниз: рыжий, персиковый, чёрно-белый, белый.
NEW_SHEET_STYLES = ('persik', 'tofu', 'chernika', 'miya')
TINTS = (('luna', (0.92, 0.88, 1.0)), ('vanil', (1.0, 0.95, 0.86)))
# Висящий котик: клетки 256×256, голова наверху. Якорь — загривок (верх головы по центру мордочки);
# небольшие сдвиги регистрации выравнивают голову по первому кадру (замер по шаблону головы).
DRAG_SCALE = 0.74
# Холст с запасом под поворот вокруг якоря до ±60° (мир ограничивает drag_angle ±0.92 рад).
DRAG_W, DRAG_H = 320, 232
DRAG_ANCHOR_SRC = (176.0, 34.0)
DRAG_ANCHOR_X, DRAG_ANCHOR_Y = 168, 64
DRAG_REGISTRATION_SRC = ((0, 0), (0, 0), (7, 0), (2, 0), (-1, 0), (6, -1))
# Новые цветные листы Буси содержат четыре почти одинаковых белых варианта; берём верхнюю строку.
BUSYA_ROW = 0
# Голова Буси на листе уезжает влево вместе с тельцем. Сдвиги найдены сопоставлением с первым кадром
# (как и в старой таблице) и возвращают голову под якорь, оставляя тельцу естественное покачивание.
BUSYA_DRAG_REGISTRATION_SRC = ((0, 0), (4, 0), (18, 0), (29, 0), (35, 0), (49, 0))
# Прогулки: 4 ракурса × 4 кадра, клетки 1254/4. В атласе все кадры развёрнуты вправо, лапы на линии пола.
WALK_SCALE = 0.50
WALK_VIEWS = ('front', 'front_side', 'side', 'back')
WALK_SHEETS = (('white', 'miya'), ('tuxedo', 'chernika'), ('peach', 'tofu'), ('orange', 'persik'),
               ('busya', 'busya'))
# ТВ-лежанка: сценка и пустой значок приводятся к одной ширине 160 px и общему низу по центру.
TV_SCENE_W = 160.0
TV_SRC_SCENE_W = 239.0
TV_SRC_ICON_W = 999.0
TV_W, TV_H = 176, 160
TV_ANCHOR_X, TV_ANCHOR_Y = 88, 150



def build_action_frames():
    eat_rows = split_color_sheet(SRC / 'actions_eat.png'); pull_rows = split_color_sheet(SRC / 'actions_pull.png')
    # Строки обоих листов сверху вниз: рыжий, персиковый, чёрно-белый, белый.
    eat_by = {}
    for style, row in zip(('persik', 'tofu', 'chernika', 'miya'), eat_rows):
        out = {}
        for i, (comp, ax, ay) in enumerate(row):
            out[f'eat_{i + 1}'] = normalised(comp, EAT_SCALE, ax, ay)
        eat_by[style] = out
    pull_by = {}
    for style, row in zip(('persik', 'tofu', 'chernika', 'miya'), pull_rows):
        out = {}
        for i, (comp, ax, ay) in enumerate(row):
            # Атлас хранит кадры вправо; в игре facing=-1 разворачивает их влево, как в раскадровке.
            flipped = comp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            out[f'pull_{i + 1}'] = normalised(flipped, ACTION_SCALE, flipped.width - ax, ay)
        pull_by[style] = out
    # Буся: отдельные листы еды и перетягивания, верхняя строка.
    for source, bank, kind, flip in (('busya_actions_eat.png', eat_by, 'eat', False),
                                     ('busya_actions_pull.png', pull_by, 'pull', True)):
        out = {}
        for i, (comp, ax, ay) in enumerate(split_color_sheet(SRC / source)[BUSYA_ROW]):
            if flip:
                comp = comp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                ax = comp.width - ax
            out[f'{kind}_{i + 1}'] = normalised(comp, ACTION_SCALE if flip else EAT_SCALE, ax, ay)
        bank['busya'] = out
    for extra, mul in (('luna', (0.92, 0.88, 1.0)), ('vanil', (1.0, 0.95, 0.86))):
        eat_by[extra] = {n: tint(im, mul) for n, im in eat_by['miya'].items()}
        pull_by[extra] = {n: tint(im, mul) for n, im in pull_by['miya'].items()}
    return eat_by, pull_by



def alpha_bbox(cell: np.ndarray, cut: int = ALPHA_CUT) -> tuple[int, int, int, int]:
    """Границы всех видимых пикселей клетки (без фильтрации компонент)."""
    ys, xs = np.where(cell[..., 3] >= cut)
    assert len(xs), 'пустая клетка листа'
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def grid_cell(a: np.ndarray, r: int, c: int, cols: int, rows: int):
    """Клетка регулярной сетки листа и её начало в координатах листа."""
    h, w = a.shape[:2]
    x0, x1 = round(c * w / cols), round((c + 1) * w / cols)
    y0, y1 = round(r * h / rows), round((r + 1) * h / rows)
    return a[y0:y1, x0:x1], x0, y0


def visible_crop(cell: np.ndarray):
    """Плотная обрезка по всем видимым компонентам: ТВ, лежанка и звёздочки остаются в кадре."""
    x0, y0, x1, y1 = alpha_bbox(cell)
    return Image.fromarray(cell[y0:y1, x0:x1].copy(), 'RGBA'), x0, y0, x1, y1


def _drag_row_frames(a: np.ndarray, row: int, registration) -> dict[str, Image.Image]:
    """Шесть кадров одной строки листа подвешивания с общей точкой загривка."""
    out = {}
    for c in range(6):
        cell, _, _ = grid_cell(a, row, c, 6, 4)
        crop, bx0, by0, bx1, by1 = visible_crop(cell)
        reg_x, reg_y = registration[c]
        # Сдвиг регистрации двигает сам кадр, поэтому якорь в координатах кропа смещается навстречу.
        ax = DRAG_ANCHOR_SRC[0] - reg_x - bx0
        ay = DRAG_ANCHOR_SRC[1] - reg_y - by0
        out[f'drag_{c + 1}'] = normalised(crop, DRAG_SCALE, ax, ay,
                                          DRAG_W, DRAG_H, DRAG_ANCHOR_X, DRAG_ANCHOR_Y)
    return out


def build_drag_frames():
    """Висящие котята: 4 окраса × 6 кадров, голова/загривок в общей точке якоря."""
    img = load_rgba_sheet(SRC / 'drag_hang.png'); assert img.size == (1536, 1024)
    a = np.array(img); by = {}
    for style, r in zip(NEW_SHEET_STYLES, range(4)):
        by[style] = _drag_row_frames(a, r, DRAG_REGISTRATION_SRC)
    busya = np.array(load_rgba_sheet(SRC / 'busya_drag_hang.png'))
    assert busya.shape[:2] == (1024, 1536), busya.shape
    by['busya'] = _drag_row_frames(busya, BUSYA_ROW, BUSYA_DRAG_REGISTRATION_SRC)
    for extra, mul in TINTS:
        by[extra] = {n: tint(im, mul) for n, im in by['miya'].items()}
    return by


def build_walk_frames():
    """Прогулки: 4 ракурса × 4 кадра; исходники смотрят влево, атлас — вправо."""
    by = {}
    for sheet, style in WALK_SHEETS:
        img = load_rgba_sheet(SRC / f'walk_{sheet}.png'); assert img.size == (1254, 1254)
        a = np.array(img); cw, ch = img.width / 4.0, img.height / 4.0
        # Ряды старых листов выровнены по альфа-полосам: уши/лапы соседнего ракурса заходят в чужие
        # клетки сетки. У листа Буси ряды соприкасаются без прозрачных разрывов — режем по сетке 4×4.
        bands = alpha_bands((a[..., 3] >= ALPHA_CUT).any(axis=1))
        if len(bands) != 4:
            bands = [(round(r * ch), round((r + 1) * ch)) for r in range(4)]
        out = {}
        for r, view in enumerate(WALK_VIEWS):
            band_y0, band_y1 = bands[r]
            for c in range(4):
                cell, ox, oy = grid_cell(a, r, c, 4, 4)
                top = max(oy, band_y0); bottom = min(oy + cell.shape[0], band_y1)
                cell = a[top:bottom, ox:ox + cell.shape[1]]
                crop, bx0, by0, bx1, by1 = visible_crop(cell)
                flipped = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                # Горизонтальная привязка — центр клетки листа (как в actions_pull), низ кропа — линия лап.
                ax = (c + 0.5) * cw - (ox + bx0)
                out[f'walk_{view}_{c + 1}'] = normalised(
                    flipped, WALK_SCALE, flipped.width - ax, float(by1 - by0),
                    CANVAS_W, CANVAS_H, ANCHOR_X, ANCHOR_Y)
        by[style] = out
    for extra, mul in TINTS:
        by[extra] = {n: tint(im, mul) for n, im in by['miya'].items()}
    return by


def build_tv_frames():
    """ТВ-лежанка: вся сценка целиком (котик + кровать + ТВ + звёздочки), 4 окраса × 6 кадров."""
    img = load_rgba_sheet(SRC / 'tv_bed.png'); assert img.size == (1536, 1024)
    a = np.array(img); scale = TV_SCENE_W / TV_SRC_SCENE_W; by = {}
    for style, r in zip(NEW_SHEET_STYLES, range(4)):
        out = {}
        for c in range(6):
            cell, _, _ = grid_cell(a, r, c, 6, 4)
            crop, bx0, by0, bx1, by1 = visible_crop(cell)
            out[f'tv_{c + 1}'] = normalised(crop, scale, (bx1 - bx0) / 2.0, float(by1 - by0),
                                            TV_W, TV_H, TV_ANCHOR_X, TV_ANCHOR_Y)
        by[style] = out
    busya = load_rgba_sheet(SRC / 'busya_tv_bed.png'); assert busya.size == (1536, 1024)
    ab = np.array(busya); out = {}
    for c in range(6):
        cell, _, _ = grid_cell(ab, BUSYA_ROW, c, 6, 4)
        crop, bx0, by0, bx1, by1 = visible_crop(cell)
        out[f'tv_{c + 1}'] = normalised(crop, scale, (bx1 - bx0) / 2.0, float(by1 - by0),
                                        TV_W, TV_H, TV_ANCHOR_X, TV_ANCHOR_Y)
    by['busya'] = out
    for extra, mul in TINTS:
        by[extra] = {n: tint(im, mul) for n, im in by['miya'].items()}
    return by


def build_tv_icon():
    """Пустая ТВ-лежанка: тот же холст, якорь и ширина, что у сценок."""
    img = load_rgba_sheet(SRC / 'tv_bed_icon.png'); assert img.size == (1254, 1254)
    crop, x0, y0, x1, y1 = visible_crop(np.array(img))
    return normalised(crop, TV_SCENE_W / TV_SRC_ICON_W, crop.width / 2.0, float(crop.height),
                      TV_W, TV_H, TV_ANCHOR_X, TV_ANCHOR_Y)


def drag_feet_dy(drag_by) -> float:
    """Насколько ниже якоря опускаются лапы/низ самого нижнего кадра (px нормализованного холста)."""
    lowest = 0
    for frames in drag_by.values():
        for im in frames.values():
            bb = im.getchannel('A').getbbox()
            if bb is not None:
                lowest = max(lowest, bb[3] - DRAG_ANCHOR_Y)
    return float(lowest)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    bases = {skin: build_base(skin) for skin in SKINS}
    eat_by, pull_by = build_action_frames()
    drag_by = build_drag_frames(); walk_by = build_walk_frames()
    tv_by = build_tv_frames(); tv_icon = build_tv_icon()
    feet_dy = drag_feet_dy(drag_by)
    all_names = sorted(bases['orange'].keys())
    for style in STYLE_SKIN:
        d = OUT / style; d.mkdir()
        for name in sorted(eat_by[style]): eat_by[style][name].save(d / f'{name}.png')
        for name in sorted(pull_by[style]): pull_by[style][name].save(d / f'{name}.png')
        for bank in (drag_by, walk_by, tv_by):
            for name in sorted(bank[style]): bank[style][name].save(d / f'{name}.png')
    tv_icon.save(OUT.parent / 'tv_bed_icon.png')
    for style, skin in STYLE_SKIN.items():
        if skin in bases:
            frames = bases[skin]
        elif style == 'luna':
            frames = {n: tint(im, (0.92, 0.88, 1.0)) for n, im in bases['white'].items()}
        elif style == 'vanil':
            frames = {n: tint(im, (1.0, 0.95, 0.86)) for n, im in bases['white'].items()}
        elif style == 'tofu':
            frames = {n: lighten(im, 0.17) for n, im in bases['orange'].items()}
        else:
            raise KeyError(style)
        d = OUT / style
        for name in all_names:
            frames[name].save(d / f'{name}.png')

    manifest = {
        'canvas': [CANVAS_W, CANVAS_H], 'anchor': [ANCHOR_X, ANCHOR_Y],
        'walk_frame_seconds': WALK_FRAME_SECONDS, 'walk_stride_source_px': WALK_STRIDE_SRC,
        'walk_speed_px_s': round(WALK_SPEED, 2), 'belly_roll_seconds': 0.8,
        'belly_frame_cuts': [0.12, 0.24, 0.37, 0.50, 0.80],
        'styles': {k: v for k, v in STYLE_SKIN.items()},
        'frames': sorted(all_names + list(eat_by['persik']) + list(pull_by['persik'])
                         + list(drag_by['persik']) + list(tv_by['persik']) + list(walk_by['persik'])),
        'drag_canvas': [DRAG_W, DRAG_H], 'drag_anchor': [DRAG_ANCHOR_X, DRAG_ANCHOR_Y],
        'drag_scale': DRAG_SCALE, 'drag_anchor_src': list(DRAG_ANCHOR_SRC),
        'drag_registration_src': [list(t) for t in DRAG_REGISTRATION_SRC],
        'drag_registration_busya_src': [list(t) for t in BUSYA_DRAG_REGISTRATION_SRC], 'drag_feet_dy': feet_dy,
        'walk_scale': WALK_SCALE, 'walk_views': list(WALK_VIEWS),
        'tv_canvas': [TV_W, TV_H], 'tv_anchor': [TV_ANCHOR_X, TV_ANCHOR_Y],
        'tv_scene_width': TV_SCENE_W, 'tv_icon': 'tv_bed_icon.png',
        'eat_frame_seconds': EAT_FRAME_SECONDS, 'eat_bite_seconds': EAT_BITE_SECONDS,
        'eat_finish_seconds': EAT_FINISH_SECONDS, 'eat_loop_frames': list(EAT_LOOP_FRAMES),
        'eat_scale': EAT_SCALE, 'eat_mouth_src': list(EAT_MOUTH_SRC),
        'pull_frame_seconds': list(PULL_FRAME_SECONDS), 'pull_step_source_px': PULL_STEP_SRC,
        'pull_rope_tip_src': [list(t) for t in PULL_ROPE_TIP_SRC], 'action_scale': ACTION_SCALE,
        'source_sheets': ['orange_12', 'orange_6', 'tuxedo_12', 'tuxedo_6', 'white_12', 'white_6', 'actions_eat', 'actions_pull',
                          'drag_hang', 'tv_bed', 'tv_bed_icon', 'walk_white', 'walk_tuxedo', 'walk_peach', 'walk_orange',
                          'busya_12', 'busya_6', 'busya_actions_eat', 'busya_actions_pull', 'busya_drag_hang', 'busya_tv_bed',
                          'walk_busya'],
        'sources': 'tools/kitten_sources (утверждённые листы пользователя)',
    }
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('built', len(STYLE_SKIN), 'styles x', len(manifest['frames']), 'frames; walk_speed', round(WALK_SPEED, 2),
          '; drag_feet_dy', feet_dy)


if __name__ == '__main__':
    main()
