from __future__ import annotations
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen'); os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from types import SimpleNamespace
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from malyshata.card_art import CARD_DESIGN_W, CARD_DESIGN_H, paint_card, prepare_photo_cover
from malyshata.moments import MOMENTS
from malyshata.theme import font, handwritten, draw_heart, draw_sparkle
from PySide6.QtCore import QPointF

app=QApplication([])
W,H=1700,1280
paper=QImage(W,H,QImage.Format.Format_ARGB32_Premultiplied)
p=QPainter(paper); p.setRenderHint(QPainter.RenderHint.Antialiasing,True); p.setRenderHint(QPainter.RenderHint.TextAntialiasing,True)
g=QLinearGradient(0,0,W,H); g.setColorAt(0,QColor('#fff8ef')); g.setColorAt(.55,QColor('#fdeee9')); g.setColorAt(1,QColor('#efe7fb')); p.fillRect(0,0,W,H,g)
p.setFont(handwritten(62)); p.setPen(QColor('#5b3f30')); p.drawText(QPointF(70,95),'Шесть маленьких историй')
p.setFont(font(22)); p.setPen(QColor('#947a86')); p.drawText(QPointF(74,137),'все фотографии — с подписями · листай сюрпризами или жди открытку от котиков')
draw_heart(p,QPointF(1605,70),28,'#ff9ab4',rotation=9); draw_sparkle(p,QPointF(1557,114),14,'#ecc66d',14)

cellw=535; cellh=545; left=60; top=180
for i,moment in enumerate(MOMENTS):
    col=i%3; row=i//3
    x=left+col*cellw; y=top+row*cellh
    card=SimpleNamespace(phase='settled',x=24,y=22,w=CARD_DESIGN_W,h=CARD_DESIGN_H,target_x=24,target_y=22,
        quote_idx=i,side=1,carrier_id=1,state_t=2.6,settle_t=0.0,closing_t=0.0,bounce=0.0,flip_t=0.0,hover_close=False,base_w=CARD_DESIGN_W,base_h=CARD_DESIGN_H)
    im=QImage(470,610,QImage.Format.Format_ARGB32_Premultiplied); im.fill(Qt.GlobalColor.transparent)
    qp=QPainter(im); paint_card(qp,card,prepare_photo_cover(str(moment.photo_path),width=372,height=350,dpr=2.0),3.4); qp.end()
    pm=QPixmap.fromImage(im)
    target_w=int(435*0.80); target_h=int(569*0.80)
    p.drawPixmap(QRectF(x+22,y-4,target_w,target_h),pm,QRectF(0,0,pm.width(),pm.height()))
    num=f'{i+1:02d}'
    p.setBrush(QColor('#ff96ad')); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(QRectF(x+16,y+425,58,34),15,15)
    p.setPen(QColor('#fffef9')); p.setFont(font(17, weight=700)); p.drawText(QRectF(x+16,y+425,58,34),Qt.AlignmentFlag.AlignCenter,num)

p.setFont(font(17)); p.setPen(QColor('#9a7e8b')); p.drawText(QPointF(72,H-40),'Малышата · моменты от Artisha Studio · 6 из 6')
p.end(); paper.save(os.path.join(ROOT,'screenshots','moments_cards.png')); print('saved moments_cards.png')
