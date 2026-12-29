from __future__ import annotations
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from types import SimpleNamespace
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QLinearGradient, QRadialGradient, QColor, QFont
from PySide6.QtWidgets import QApplication
from malyshata.pixel_art import draw_pixel_cat
from malyshata.cat_style import STYLES, style_for_slot
from malyshata.theme import font
app=QApplication([])
W,H=1680,1000
im=QImage(W,H,QImage.Format.Format_ARGB32_Premultiplied); p=QPainter(im)
p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
g=QLinearGradient(0,0,W,H); g.setColorAt(0,QColor('#fbe9dc')); g.setColorAt(.5,QColor('#f6e1ec')); g.setColorAt(1,QColor('#d9d5f2')); p.fillRect(0,0,W,H,g)
r=QRadialGradient(W*.6,H*.25,500); r.setColorAt(0,QColor(255,246,214,220)); r.setColorAt(1,QColor(255,246,214,0)); p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(QPointF(W*.6,H*.25),500,500)
p.setPen(QColor('#4b3045')); p.setFont(font(34,QFont.Weight.Bold)); p.drawText(QRectF(0,26,W,48),Qt.AlignmentFlag.AlignHCenter,'Семь малышат — новые спрайты и семь окрасов')
p.setPen(QColor('#886c7d')); p.setFont(font(16,QFont.Weight.Medium)); p.drawText(QRectF(0,72,W,30),Qt.AlignmentFlag.AlignHCenter,'Четыре самостоятельных набора — рыжий, чёрно-белый, белый и Буся; Мурка, Барсик и Пушок — та же форма и мордочка')
captions={'busya':('Буся','белоснежный · свой набор кадров'),'miya':('Муся','белая в пятнышках · та же форма'),'luna':('Мурка','сиреневая · та же форма'),'tofu':('Барсик','кремовый · та же форма'),'persik':('Рыжик','рыжий · утверждённый скин'),'chernika':('Черныш','чёрно-белый · утверждённый скин'),'vanil':('Пушок','ванильный · та же форма')}
for slot in range(7):
    s=style_for_slot(slot); col=slot%4; row=slot//4; cx=230+col*406; cy=335+row*395
    cat=SimpleNamespace(style=s,seed=1.37+slot,x=cx,y=cy,scale=1.22,facing=1,mode='sit',phase=0.0,hop_offset=0.0,state_t=0.0,pet_until=-1.0,sparkle_until=-1.0,groom_until=-1.0,sleep_on_icon=False)
    p.save(); p.translate(cx, cy); p.scale(1.22, 1.22); cat.x=0.0; cat.y=0.0; draw_pixel_cat(p, cat, 0.42); p.restore()
    p.setPen(QColor('#4b3045')); p.setFont(font(22,QFont.Weight.Bold)); p.drawText(QRectF(cx-190,cy+38,380,32),Qt.AlignmentFlag.AlignHCenter,captions[s.key][0])
    p.setPen(QColor('#886c7d')); p.setFont(font(14,QFont.Weight.Medium)); p.drawText(QRectF(cx-190,cy+70,380,24),Qt.AlignmentFlag.AlignHCenter,captions[s.key][1])
p.end(); im.save(os.path.join(ROOT,'screenshots','cat_coats.png'))
print('saved screenshots/cat_coats.png', W,H)