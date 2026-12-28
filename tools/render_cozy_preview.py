from __future__ import annotations
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen'); os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from types import SimpleNamespace
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QLinearGradient, QRadialGradient, QColor, QFont
from PySide6.QtWidgets import QApplication
app=QApplication([])
from malyshata.cat_style import style_for_slot
from malyshata.pixel_art import draw_pixel_cat
from malyshata.bed_art import paint_bed
from malyshata.theme import font
W,H=1400,760
im=QImage(W,H,QImage.Format.Format_ARGB32_Premultiplied); p=QPainter(im); p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
g=QLinearGradient(0,0,W,H); g.setColorAt(0.0,QColor('#fbeee3')); g.setColorAt(0.55,QColor('#f7dbe9')); g.setColorAt(1.0,QColor('#d9d5f2')); p.fillRect(0,0,W,H,g)
r=QRadialGradient(W*.55,H*.28,420); r.setColorAt(0.0,QColor(255,246,214,210)); r.setColorAt(1.0,QColor(255,246,214,0)); p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(W*.55,H*.28,420,420)
p.setPen(QColor('#4b3045')); p.setFont(font(32,QFont.Weight.Bold)); p.drawText(QRectF(0,24,W,45),Qt.AlignmentFlag.AlignHCenter,'Лежанка и пузико: новые уютные позы')
p.setPen(QColor('#886c7d')); p.setFont(font(16,QFont.Weight.Medium)); p.drawText(QRectF(0,70,W,28),Qt.AlignmentFlag.AlignHCenter,'Лежанку можно поставить под выбранного котика  ·  на спинке — почесать пузико ♥')
def cat(style, x, y, mode, pet=False):
    return SimpleNamespace(style=style,seed=1.37+['miya','luna','tofu','persik','chernika','vanil'].index(style.key)*0.31, x=x, y=y, scale=1.0, facing=1, mode=mode, phase=0.4, hop_offset=0.0, state_t=0.9 if mode=='belly' else 0.0, state_dur=99.0, pet_until=999.0 if pet else -1.0, sparkle_until=-1.0, groom_until=-1.0, sleep_on_icon=False, blink_until=-1.0, look_front_until=-1.0)
bed=SimpleNamespace(x=335,y=535,id=77,born=0.0)
paint_bed(p,bed,0.3); draw_pixel_cat(p,cat(style_for_slot(3),335,535,'sleep'),0.42)
p.setPen(QColor('#4b3045')); p.setFont(font(22,QFont.Weight.Bold)); p.drawText(QRectF(60,574,530,34),Qt.AlignmentFlag.AlignHCenter,'Спит на лежанке ♥')
draw_pixel_cat(p,cat(style_for_slot(1),1010,535,'belly',pet=True),0.45)
p.setPen(QColor('#4b3045')); p.setFont(font(22,QFont.Weight.Bold)); p.drawText(QRectF(760,574,500,34),Qt.AlignmentFlag.AlignHCenter,'Перевернулся на спинку — почеши пузико ♥')
p.end(); im.save(os.path.join(ROOT,'screenshots','bed_belly.png')); print('saved screenshots/bed_belly.png')