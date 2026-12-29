from __future__ import annotations
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen'); os.environ.setdefault('QT_QPA_FONTDIR',r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
P=Path(ROOT)/'malyshata'/'assets'/'kittens'
def font(sz,bold=False):
    return ImageFont.truetype(os.path.join(r'C:\Windows\Fonts', ('segoeuib.ttf' if bold else 'segoeui.ttf')), sz)
def spr(style,name): return Image.open(P/style/(name+'.png')).convert('RGBA')
# ---------- animation board (1:1 sprites) ----------
W,H=1800,1320
bg=Image.new('RGB',(W,H),'#fff8f0'); d=ImageDraw.Draw(bg)
# soft gradient strips
for yy in range(H):
    t=yy/max(1,H-1); c=(int(255-12*t),int(249-20*t),int(242+8*t)); d.line([(0,yy),(W,yy)],fill=c)
d.text((60,26),'Новые спрайты «Малышат» — белоснежный Буся · 1:1 (280×208)',font=font(45,True),fill='#4b3045')
d.text((60,88),'Кадры взяты напрямую из утверждённых листов Буси. Опорная точка (112, 184) у всех поз; фон спрайтов прозрачный.',font=font(21),fill='#886c7d')
cols=6; cw=W//cols; top=130; rh=284
rows=[
 ('Покой · 3/4, моргание 3–6 с, «Позвать» → фронт', ['sit_quarter','sit_quarter_blink','sit_front'], ['покой 3/4','моргание','«Позвать»']),
 ('Ходьба · средний ряд, 4 кадра × 120 мс · 91.7 px/с', ['walk_1','walk_2','walk_3','walk_4'], ['0 мс','120 мс','240 мс','360 мс']),
 ('Сон · дыхание 2.8 с · только спинка', ['sleep','sleep_breath_2','crouch','jump','land'], ['выдох','вдох','присед 150 мс','полёт','посадка 220 мс']),
 ('«Показать пузико» · 6 поз · 0.8 с · пауза на 5-м; 6-й — при поглаживании', ['belly_1','belly_2','belly_3','belly_4','belly_5','belly_6'], ['1','2','3','4','5 · пауза','6 · пузико']),
]
for ri,(title,names,labs) in enumerate(rows):
    y=top+ri*rh; d.text((55,y),title,font=font(24,True),fill='#56344c')
    for i,(nm,lab) in enumerate(zip(names,labs)):
        im=spr('busya',nm); x=i*cw+(cw-im.width)//2; yy=y+32; bg.paste(im,(x,yy),im)
        bb=im.getchannel('A').getbbox(); gy=yy+(bb[3] if bb else im.height)+2
        d.text((i*cw+24,y+245),lab,font=font(19,True),fill='#7a4d65')
d.text((60,H-36),'7 окрасов × 62 кадра · assets/kittens/ · еда, перетягивание и ТВ — на других листах',font=font(18),fill='#8d7582')
bg.save(Path(ROOT)/'screenshots'/'kitten_animations.png')
# ---------- alpha check on light/dark backgrounds ----------
W,H=1500,830; bg=Image.new('RGB',(W,H),'#fff8f2'); d=ImageDraw.Draw(bg)
d.text((50,24),'Проверка прозрачности: светлые и тёмные обои',font=font(41,True),fill='#4b3045')
for row,bgc,label in [(1,'#fff7ee','светлые обои'),(2,'#211e2d','тёмные обои')]:
    y0=110+(row-1)*345; d.rectangle((0,y0,W,y0+328),fill=bgc); d.text((30,y0+8),label,font=font(21,True),fill='#a46880' if row==1 else '#f0a7be')
    for i,(sk,nm) in enumerate([('busya','sit_quarter'),('persik','sit_quarter'),('chernika','sit_quarter'),('busya','belly_5')]):
        im=spr(sk,nm); x=30+i*370; yy=y0+70; bg.paste(im,(x,yy),im)
    # one warning: need dark rows readable; second overlay after draw
bg.save(Path(ROOT)/'screenshots'/'kitten_alpha_check.png'); print('saved kitten_animations.png and kitten_alpha_check.png')