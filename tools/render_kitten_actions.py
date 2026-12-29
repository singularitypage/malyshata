"""Лист игровых действий: еда у миски по новому листу 4×6 и походка с верёвочкой."""
from __future__ import annotations
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'malyshata' / 'assets' / 'kittens'
FONTS = r'C:\Windows\Fonts'

def font(sz, bold=False):
    return ImageFont.truetype(os.path.join(FONTS, 'segoeuib.ttf' if bold else 'segoeui.ttf'), sz)

def spr(style, name):
    return Image.open(P / style / f'{name}.png').convert('RGBA')

W, H = 2100, 1100
COLS = 7
CW = W // COLS
bg = Image.new('RGB', (W, H), '#fff8f0')
d = ImageDraw.Draw(bg)
for yy in range(H):
    t = yy / max(1, H - 1)
    d.line([(0, yy), (W, yy)], fill=(int(255 - 12 * t), int(249 - 20 * t), int(242 + 8 * t)))
d.text((60, 26), '«Малышата» — еда у миски по новому листу и походка с верёвочкой', font=font(42, True), fill='#4b3045')
d.text((60, 86), 'Семь окрасов: у Буси — собственный белоснежный лист, остальные — утверждённые строки четырёх цветов и производные окрасы. Кадры 280×208, опорная точка (112, 184).', font=font(20), fill='#886c7d')

def row(title, items, labels, y, flip=False):
    d.text((55, y), title, font=font(23, True), fill='#56344c')
    for i, ((style, name), lab) in enumerate(zip(items, labels)):
        im = spr(style, name)
        if flip: im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        x = i * CW + (CW - im.width) // 2
        bg.paste(im, (x, y + 36), im)
        d.text((i * CW + 20, y + 248), lab, font=font(17, True), fill='#7a4d65')

row('Еда у миски · Персик · 1 → цикл 2→3→4→5→4→5 → финальный 6',
    [('persik', f'eat_{i}') for i in range(1, 7)],
    ['1 · взгляд на корм · 140 мс', '2 · наклоняется · 140 мс', '3 · берёт кусочек · 220 мс',
     '4 · закрыл рот · 140 мс', '5 · жуёт и щурится · 140 мс', '6 · облизывает носик · 140 мс'],
    128)
row('Еда у миски · все семь окрасов · кадр 3 с язычком на корме',
    [('busya', 'eat_3'), ('persik', 'eat_3'), ('tofu', 'eat_3'), ('chernika', 'eat_3'), ('miya', 'eat_3'), ('luna', 'eat_3'), ('vanil', 'eat_3')],
    ['Буся · белоснежный', 'Персик · рыжий', 'Барсик · персиковый', 'Черничка · чёрно-белый', 'Мия · белый', 'Луна · сиреневая', 'Ваниль · ванильная'],
    428)
row('Перетягивание фото · 6 кадров · 0.84 с · смотрит влево и пятится вправо',
    [('persik', f'pull_{i}') for i in range(1, 7)],
    ['1 · упор · 180 мс', '2 · шаг · 120 мс', '3 · шаг · 120 мс', '4 · упор · 180 мс', '5 · шаг · 120 мс', '6 · шаг · 120 мс'],
    728, flip=True)
d.text((60, H - 40), '7 окрасов × 62 кадра · еда 6 кадров, перетягивание 6 кадров · assets/kittens/', font=font(18), fill='#8d7582')
bg.save(ROOT / 'screenshots' / 'kitten_actions.png')
print('saved kitten_actions.png')
