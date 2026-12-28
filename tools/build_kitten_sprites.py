"""Сборка игровых спрайтов из трёх утверждённых листов (оранжевый, чёрно-белый, белый)."""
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
SKINS = ('orange', 'tuxedo', 'white')
# Три исходных скина используем как есть; три остальных окраса красим по той же форме/мордочке.
STYLE_SKIN = {'persik': 'orange', 'chernika': 'tuxedo', 'miya': 'white',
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


def normalised(img: Image.Image, scale: float, ax: float, ay: float) -> Image.Image:
    tw, th = max(1, round(img.width * scale)), max(1, round(img.height * scale))
    r = img.resize((tw, th), Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    left = round(ANCHOR_X - ax * scale); top = round(ANCHOR_Y - ay * scale)
    assert left >= 0 and top >= 0 and left + tw <= CANVAS_W and top + th <= CANVAS_H, (left, top, tw, th)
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
}


def build_base(skin: str) -> dict[str, Image.Image]:
    s12 = Image.open(SRC / f'{skin}_12.png').convert('RGBA')
    s6 = Image.open(SRC / f'{skin}_6.png').convert('RGBA')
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


def split_four(path: Path):
    img = Image.open(path).convert('RGBA'); a = np.array(img); mask = a[..., 3] >= ALPHA_CUT
    comps = []; rem = mask.copy()
    while rem.any():
        c = largest_component(rem); rem[c] = False; ys, xs = np.where(c)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        out = np.zeros((y1 - y0, x1 - x0, 4), np.uint8); sub = c[y0:y1, x0:x1]
        out[sub] = a[y0:y1, x0:x1][sub]
        comps.append((Image.fromarray(out, 'RGBA'), float(xs.mean()) >= img.width / 2, float(ys.mean()) >= img.height / 2))
    assert len(comps) == 4, len(comps)
    ordered = [None] * 4
    for im, right, bottom in comps:
        ordered[(2 if bottom else 0) + (1 if right else 0)] = im
    assert all(x is not None for x in ordered)
    return ordered


def shift_head(img: Image.Image, dy: float) -> Image.Image:
    """Опустить только голову: плавная маска по x/y, хвост и миска остаются на месте."""
    if dy <= 0:
        return img.copy()
    arr = np.asarray(img).astype(np.float32); h, w = arr.shape[:2]
    ys = np.arange(h, dtype=np.float32)[:, None]; xs = np.arange(w, dtype=np.float32)[None, :]
    wx = np.clip((xs - 28.0) / 22.0, 0.0, 1.0)
    wy = np.clip((122.0 - ys) / 38.0, 0.0, 1.0)
    src_y = ys - dy * wx * wy
    valid = src_y >= 0
    y0 = np.clip(np.floor(src_y).astype(int), 0, h - 1)
    y1 = np.clip(y0 + 1, 0, h - 1)
    frac = np.clip(src_y - y0, 0.0, 1.0)[..., None]
    # Premultiplied alpha: прозрачные соседи не дают тёмной каймы.
    pre = arr.copy(); pre[..., :3] *= arr[..., 3:4] / 255.0
    col = np.broadcast_to(xs.astype(int), (h, w))
    out = pre[y0, col] * (1.0 - frac) + pre[y1, col] * frac
    alpha = out[..., 3:4]
    out[..., :3] = np.where(alpha > 0.5, out[..., :3] * 255.0 / np.maximum(alpha, 1.0), 0.0)
    out[~valid] = 0.0
    return Image.fromarray(np.clip(out, 0, 255).astype('uint8'), 'RGBA')


def bowl_anchor(img: Image.Image):
    a = np.asarray(img)[:, :, 3] >= ALPHA_CUT; xs = np.where(a[-18:].any(axis=0))[0]
    return (xs.min() + xs.max() + 1) / 2.0, float(img.height)


def peachify(im: Image.Image) -> Image.Image:
    a = np.array(im).astype(np.float32); lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    bright = lum > 100; a[..., :3][bright] = a[..., :3][bright] + (255 - a[..., :3][bright]) * 0.17
    return Image.fromarray(np.clip(a, 0, 255).astype('uint8'), 'RGBA')


def whiteify(im: Image.Image) -> Image.Image:
    a = np.array(im).astype(np.float32); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b; pink = (r > g + 20) & (b > g - 15) & (r > 200)
    t = np.clip((lum - 28) / (175 - 28), 0, 1); out = a.copy()
    out[..., 0] = 42 + t * 206; out[..., 1] = 38 + t * 205; out[..., 2] = 38 + t * 205
    out[pink, :3] = a[pink, :3]
    return Image.fromarray(np.clip(out, 0, 255).astype('uint8'), 'RGBA')


def shift_canvas(img: Image.Image, dx: int, dy: int) -> Image.Image:
    if not dx and not dy: return img
    out = Image.new('RGBA', img.size, (0, 0, 0, 0)); out.alpha_composite(img, (dx, dy)); return out


ACTION_SCALE = 0.78
EAT_SHIFTS = (0, 12, 26, 38, 28, 16, 20, 10)
EAT_SECONDS = (0.18, 0.12, 0.12, 0.18, 0.12, 0.12, 0.14, 0.14)
PULL_SHIFTS = ((0, 0), (3, 0), (5, -1), (2, 0))
PULL_SECONDS = (0.18, 0.16, 0.18, 0.14)


def build_action_frames():
    eat = split_four(SRC / 'actions_eat.png'); pull = split_four(SRC / 'actions_pull.png')
    # порядок в листах: TL рыжий, TR персиковый, BL чёрно-белый, BR белый.
    eat_by = {}
    for style, comp in zip(('persik', 'tofu', 'chernika', 'miya'), eat):
        ax, ay = bowl_anchor(comp); out = {}
        for i, dy in enumerate(EAT_SHIFTS):
            f = comp if dy == 0 else shift_head(comp, dy)
            out[f'eat_{i + 1}'] = normalised(f, ACTION_SCALE, ax, ay)
        eat_by[style] = out
    pull_skin = {'persik': pull[0], 'chernika': pull[2], 'tofu': peachify(pull[0]), 'miya': whiteify(pull[0])}
    pull_by = {}
    for style, comp in pull_skin.items():
        flipped = comp.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        base = normalised(flipped, ACTION_SCALE, flipped.width / 2.0, float(flipped.height))
        out = {}
        for i, (dx, dy) in enumerate(PULL_SHIFTS):
            out[f'pull_{i + 1}'] = shift_canvas(base, dx, dy)
        pull_by[style] = out
    for extra, mul in (('luna', (0.92, 0.88, 1.0)), ('vanil', (1.0, 0.95, 0.86))):
        eat_by[extra] = {n: tint(im, mul) for n, im in eat_by['miya'].items()}
        pull_by[extra] = {n: tint(im, mul) for n, im in pull_by['miya'].items()}
    return eat_by, pull_by



def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    bases = {skin: build_base(skin) for skin in SKINS}
    eat_by, pull_by = build_action_frames()
    all_names = sorted(bases['orange'].keys())
    for style in STYLE_SKIN:
        d = OUT / style; d.mkdir()
        for name in sorted(eat_by[style]): eat_by[style][name].save(d / f'{name}.png')
        for name in sorted(pull_by[style]): pull_by[style][name].save(d / f'{name}.png')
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
        'styles': {k: v for k, v in STYLE_SKIN.items()}, 'frames': sorted(all_names + list(eat_by['persik']) + list(pull_by['persik'])),
        'eat_seconds': list(EAT_SECONDS), 'eat_shifts': list(EAT_SHIFTS),
        'pull_seconds': list(PULL_SECONDS), 'pull_shifts': list(PULL_SHIFTS), 'action_scale': ACTION_SCALE,
        'source_sheets': ['orange_12', 'orange_6', 'tuxedo_12', 'tuxedo_6', 'white_12', 'white_6', 'actions_eat', 'actions_pull'],
        'sources': 'tools/kitten_sources (утверждённые листы пользователя)',
    }
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print('built', len(STYLE_SKIN), 'styles x', len(manifest['frames']), 'frames; walk_speed', round(WALK_SPEED, 2))


if __name__ == '__main__':
    main()