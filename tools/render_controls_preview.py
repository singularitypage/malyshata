from __future__ import annotations
import os, sys, math, random
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from PySide6.QtCore import QPointF, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient, QFont
from PySide6.QtWidgets import QApplication
from malyshata.world import World, BOWL_FOOD_TOP
from malyshata.pixel_art import EAT_MOUTH_DX, EAT_MOUTH_DY
from malyshata.overlay import Overlay
from malyshata.card_art import prepare_photo_cover
from malyshata.dock import DockWindow, OUTER_W, OUTER_H
from malyshata.theme import font
from malyshata.config import default_photo_path

app=QApplication([])
W,H=1600,900
def desktop_bg(w,h):
    im=QImage(w,h,QImage.Format.Format_ARGB32_Premultiplied); p=QPainter(im)
    g=QLinearGradient(0,0,w*0.3,h); g.setColorAt(0,QColor('#fce6d8')); g.setColorAt(0.45,QColor('#f6cfd9')); g.setColorAt(1,QColor('#cbc9ef')); p.fillRect(0,0,w,h,g)
    r=QRadialGradient(w*0.72,h*0.24,380); r.setColorAt(0,QColor(255,246,213,235)); r.setColorAt(.55,QColor(255,227,199,110)); r.setColorAt(1,QColor(255,220,200,0)); p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(QPointF(w*0.72,h*0.24),430,430)
    p.setBrush(QColor(214,175,204,70)); path=QPainterPath(); path.moveTo(0,h*0.68); path.cubicTo(w*.22,h*.55,w*.35,h*.66,w*.48,h*.61); path.cubicTo(w*.69,h*.52,w*.82,h*.65,w,h*.56); path.lineTo(w,h); path.lineTo(0,h); path.closeSubpath(); p.drawPath(path)
    p.setBrush(QColor(180,166,208,70)); path2=QPainterPath(); path2.moveTo(0,h*.8); path2.cubicTo(w*.25,h*.7,w*.44,h*.83,w*.62,h*.76); path2.cubicTo(w*.82,h*.68,w*.93,h*.76,w,h*.72); path2.lineTo(w,h); path2.lineTo(0,h); path2.closeSubpath(); p.drawPath(path2)
    rng=random.Random(2)
    for _ in range(45):
        x=rng.uniform(0,w); y=rng.uniform(30,h*.65); ss=rng.uniform(1.4,4.0); p.setBrush(QColor(255,255,255,rng.randint(45,120))); p.drawEllipse(QPointF(x,y),ss,ss)
    labels=[('Фото','PNG'),('Музыка','MP3'),('Заметки','TXT'),('Котики','EXE'),('Корзина','')]
    for i,(nm,sub) in enumerate(labels):
        cx=108; cy=250+i*90; rr=QRectF(cx-24,cy-23,48,48); p.setBrush(QColor(255,250,245,150)); p.setPen(QPen(QColor(255,255,255,200),1.8)); p.drawRoundedRect(rr,12,12)
        ccol=[QColor('#ffb3c6'),QColor('#bfb1ee'),QColor('#ffd583'),QColor('#a9d7ca'),QColor('#bdd7ee')][i]; p.setBrush(ccol); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(rr.adjusted(10,10,-10,-10),6,6)
        p.setPen(QColor(78,57,72)); p.setFont(font(11,QFont.Weight.DemiBold)); p.drawText(QRectF(cx-43,cy+28,86,18),Qt.AlignmentFlag.AlignHCenter,nm)
    p.setBrush(QColor(45,36,52,115)); p.setPen(Qt.PenStyle.NoPen); p.drawRect(QRectF(0,h-44,w,44))
    p.setFont(font(13,QFont.Weight.Medium)); p.setPen(QColor(255,255,255,200)); p.drawText(QRectF(w-120,h-40,96,36),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,'21:47')
    p.end(); return im

world=World(width=W,height=H,icon_anchors=[(108,250),(108,340),(108,430),(108,520)],cat_count=3,rng_seed=9,cursor_chase=False,auto_cards=False)
world.set_cat_count(4)
c0,c1,c2,c3=world.cats[:4]
food=world.place_bowl('food',360,735); water=world.place_bowl('water',1430,770)
# сон на лежанке
sleep_bed=world.place_bed(250,360,owner_id=c0.id)
c0.x=sleep_bed.x; c0.y=sleep_bed.y; c0.facing=1; c0.mode='sleep'; c0.sleep_bed_id=sleep_bed.id; c0.sleep_on_icon=False; c0.sleep_key=None; c0.sleep_until=99999; c0.pet_until=-1; c0.hop_offset=0
# ест
c1.mode='eat'; c1.bowl_id=food.id; c1.bowl_side=-1; c1.x=food.x-EAT_MOUTH_DX; c1.y=food.y+BOWL_FOOD_TOP-EAT_MOUTH_DY; c1.facing=1; c1.state_t=0.35; c1.state_dur=99; c1.eat_finishing=False; c1.phase=2.2; c1.hop_offset=0; c1.pet_until=-1; c1.sparkle_until=-1; c1.groom_until=-1; food.amount=0.67
# играет с рыбкой
world.fishing=True; world.cursor=QPointF(1285,300); world.prev_cursor=QPointF(1285,300); world.fish_anchor=QPointF(1233,282); world.fish_pos=QPointF(1240,365); world.fish_vx=40; world.fish_vy=-10; world.fish_kick_until=-1
c2.mode='chase_toy'; c2.x=1320; c2.y=520; c2.facing=-1; c2.state_t=0.7; c2.phase=2.1; c2.hop_offset=-10; c2.pounce_start=world.t-0.12; c2.pounce_until=world.t+0.3; c2.toy_stage='jump'; c2.toy_stage_start=world.t-0.22
# пьёт водичку
c3.mode='drink'; c3.bowl_id=water.id; c3.bowl_side=1; c3.x=water.x+58; c3.y=water.y+5; c3.facing=-1; c3.state_t=1.2; c3.state_dur=99; c3.phase=2.4; c3.hop_offset=0; c3.pet_until=-1; c3.sparkle_until=-1; c3.groom_until=-1; water.amount=0.62
world.t=11.0
world.toast_text='Води мышкой — рыбка плывёт за курсором. Ещё раз нажми «Удочка» или Esc.'
world.toast_started=world.t-1.0; world.toast_until=world.t+99.0
world._burst_hearts(340,640,5); world._burst_hearts(1400,690,4); world._burst_sparkles(1235,350,5)
for p in world.particles[:]: p.life=p.max_life*0.72
photo=prepare_photo_cover(str(default_photo_path()),width=372,height=350,dpr=2.0)
ov=Overlay(world,photo,QPoint(0,0),QSize(W,H)); ov._hover_cat_id=c1.id
pm=ov.grab()
bg=desktop_bg(W,H); comp=QPainter(bg); comp.drawPixmap(0,0,pm); comp.end()
dock=DockWindow(); dock.set_active_key('rod'); dock.show(); app.processEvents(); dpm=dock.grab()
comp=QPainter(bg); comp.drawPixmap((W-OUTER_W)//2, H-OUTER_H+2, dpm); comp.end()
bg.save(os.path.join(ROOT,'screenshots','controls.png'))
print('saved controls.png')
