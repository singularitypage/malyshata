from __future__ import annotations
import os, sys, random
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from PySide6.QtCore import QPointF, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication
from malyshata.world import World
from malyshata.overlay import Overlay
from malyshata.theme import font

app=QApplication([])
W,H=1600,900

def night_bg(w,h):
    im=QImage(w,h,QImage.Format.Format_ARGB32_Premultiplied); p=QPainter(im)
    g=QLinearGradient(0,0,w*0.3,h)
    g.setColorAt(0,QColor('#1c2038')); g.setColorAt(0.5,QColor('#2a2c52')); g.setColorAt(1,QColor('#40365f'))
    p.fillRect(0,0,w,h,g)
    r=QRadialGradient(w*0.71,h*0.2,420)
    r.setColorAt(0,QColor(255,236,196,95)); r.setColorAt(1,QColor(255,236,196,0))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(QPointF(w*0.71,h*0.2),420,420)
    # Луна и звёзды
    p.setBrush(QColor(255,239,197,230)); p.drawEllipse(QPointF(1300,180),74,74)
    p.setBrush(QColor('#262a4b')); p.drawEllipse(QPointF(1332,160),66,66)
    rng=random.Random(3)
    for _ in range(95):
        x=rng.uniform(0,w); y=rng.uniform(16,h*0.66); ss=rng.uniform(1.0,3.2)
        p.setBrush(QColor(255,248,225,rng.randint(70,180))); p.drawEllipse(QPointF(x,y),ss,ss)
    # Ночные холмы
    p.setBrush(QColor(62,54,102,170)); path=QPainterPath(); path.moveTo(0,h*0.68)
    path.cubicTo(w*.22,h*.55,w*.35,h*.66,w*.48,h*.61)
    path.cubicTo(w*.69,h*.52,w*.82,h*.65,w,h*.56)
    path.lineTo(w,h); path.lineTo(0,h); path.closeSubpath(); p.drawPath(path)
    p.setBrush(QColor(48,43,86,195)); path2=QPainterPath(); path2.moveTo(0,h*.8)
    path2.cubicTo(w*.25,h*.7,w*.44,h*.83,w*.62,h*.76)
    path2.cubicTo(w*.82,h*.68,w*.93,h*.76,w,h*.72)
    path2.lineTo(w,h); path2.lineTo(0,h); path2.closeSubpath(); p.drawPath(path2)
    # Значки рабочего стола — котики на них больше не спят
    labels=[('Фото','PNG'),('Музыка','MP3'),('Заметки','TXT'),('Котики','EXE'),('Корзина','')]
    for i,(nm,sub) in enumerate(labels):
        cx=108; cy=250+i*90; rr=QRectF(cx-24,cy-23,48,48)
        p.setBrush(QColor(255,250,245,70)); p.setPen(QPen(QColor(255,255,255,120),1.8)); p.drawRoundedRect(rr,12,12)
        ccol=[QColor('#ffb3c6'),QColor('#bfb1ee'),QColor('#ffd583'),QColor('#a9d7ca'),QColor('#bdd7ee')][i]
        p.setBrush(ccol); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(rr.adjusted(10,10,-10,-10),6,6)
        p.setPen(QColor(244,233,245,210)); p.setFont(font(11,QFont.Weight.DemiBold))
        p.drawText(QRectF(cx-43,cy+28,86,18),Qt.AlignmentFlag.AlignHCenter,nm)
    # Час ночи
    p.setBrush(QColor(16,18,36,145)); p.setPen(Qt.PenStyle.NoPen); p.drawRect(QRectF(0,h-44,w,44))
    p.setFont(font(13,QFont.Weight.Medium)); p.setPen(QColor(255,255,255,190))
    p.drawText(QRectF(w-120,h-40,96,36),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,'02:14')
    p.end(); return im

world=World(width=W,height=H,icon_anchors=[(108,250),(108,340),(108,430),(108,520)],
            cat_count=4,rng_seed=8,cursor_chase=False,auto_cards=False,icon_curiosity=0,
            icon_mischief=0,icon_stealing=False,wallet=500,night_schedule=True,
            sleep_start=60,sleep_end=540,clock_provider=lambda: 2*60)
for c in world.cats:
    c.mode='sit'; c.next_think=999.0; c.entering=False; c.sleep_on_icon=False; c.sleep_key=None
c0,c1,c2,c3=world.cats[:4]

def asleep(cat,x,y,facing):
    cat.x=x; cat.y=y; cat.facing=facing; cat.mode='sleep'; cat.entering=False
    cat.sleep_until=99999.0; cat.sleep_on_icon=False; cat.sleep_key=None; cat.sleep_bed_id=None
    cat.tv_bed_id=None; cat.pet_until=-1.0; cat.groom_until=-1.0; cat.hop_offset=0.0; cat.state_t=0.0

bed=world.place_bed(360,630,owner_id=c0.id)
asleep(c0,bed.x,bed.y,1); c0.sleep_bed_id=bed.id
# Двое греются рядом на полу
asleep(c1,770,650,-1)
asleep(c2,838,661,1)
# Один лежит в ТВ-кровати до конца расписания
tv=world.place_tv_bed(1210,520,watcher_id=c3.id)
asleep(c3,tv.x,tv.y,1); c3.tv_bed_id=tv.id; tv.watcher_id=c3.id
world.t=11.0

ov=Overlay(world,None,QPoint(0,0),QSize(W,H))
pm=ov.grab()
bg=night_bg(W,H); comp=QPainter(bg); comp.drawPixmap(0,0,pm); comp.end()
bg.save(os.path.join(ROOT,'screenshots','sleep_1_30.png'))
print('saved sleep_1_30.png')
