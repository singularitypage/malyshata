"""Лист новых игровых действий: еда у миски и походка с верёвочкой."""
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

W, H = 2320, 1080
COLS = 8
CW = W // COLS
bg = Image.new('RGB', (W, H), '#fff8f0')
d = ImageDraw.Draw(bg)
for yy in range(H):
    t = yy / max(1, H - 1)
    d.line([(0, yy), (W, yy)], fill=(int(255 - 12 * t), int(249 - 20 * t), int(242 + 8 * t)))
d.text((60, 26), '«Малышата» — еда у миски и походка с верёвочкой', font=font(45, True), fill='#4b3045')
d.text((60, 86), 'Четыре окраса из утверждённых листов: рыжий, персиковый, чёрно-белый, белый. Кадры 280×208, опорная точка (112, 184).', font=font(21), fill='#886c7d')

def row(title, items, labels, y, title_x=55, title_size=24, start=0):
    d.text((title_x, y), title, font=font(title_size, True), fill='#56344c')
    for i, ((style, name), lab) in enumerate(zip(items, labels)):
        im = spr(style, name)
        cell = start + i
        x = cell * CW + (CW - im.width) // 2
        bg.paste(im, (x, y + 36), im)
        d.text((cell * CW + 22, y + 248), lab, font=font(18, True), fill='#7a4d65')

row('Еда у миски · Персик · 8 кадров · 1.12 с · цикл повторяется, пока котик ест',
    [('persik', f'eat_{i}') for i in range(1, 9)],
    ['1 · 180 мс', '2 · 120 мс', '3 · 120 мс', '4 · 180 мс', '5 · 120 мс', '6 · 120 мс', '7 · 140 мс', '8 · 140 мс'],
    132)

row('Перетягивание фото · 4 кадра шага · 0.66 с',
    [('persik', f'pull_{i}') for i in range(1, 5)],
    ['шаг 1 · 180 мс', 'шаг 2 · 160 мс', 'шаг 3 · 180 мс', 'шаг 4 · 140 мс'],
    422)
row('Четыре окраса из листов · кадр упора',
    [('persik', 'pull_2'), ('tofu', 'pull_2'), ('chernika', 'pull_2'), ('miya', 'pull_2')],
    ['рыжий · Персик', 'персиковый · Тофу', 'чёрно-белый · Черничка', 'белый · Мия'],
    422, title_x=4 * CW + 22, start=4)

row('Еда у миски: все шесть окрасов в игре · четыре из листов + Луна и Ваниль на их основе',
    [('persik', 'eat_4'), ('tofu', 'eat_4'), ('chernika', 'eat_4'), ('miya', 'eat_4'), ('luna', 'eat_4'), ('vanil', 'eat_4')],
    ['Персик · рыжий', 'Тофу · персиковый', 'Черничка · чёрно-белый', 'Мия · белый', 'Луна · сиреневая', 'Ваниль · ванильная'],
    712)
d.text((60, H - 40), '6 окрасов × 34 кадра · еда 8 кадров, перетягивание 4 кадра · assets/kittens/', font=font(18), fill='#8d7582')
bg.save(ROOT / 'screenshots' / 'kitten_actions.png')
print('saved kitten_actions.png')