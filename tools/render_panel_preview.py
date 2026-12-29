import os, sys
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from PySide6.QtCore import QRectF, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import QApplication
from malyshata.dock import DockWindow, OUTER_W, OUTER_H
app = QApplication([])
def backdrop(w, h, dark):
    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(im); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    g = QLinearGradient(0, 0, w, h)
    if dark:
        g.setColorAt(0.0, QColor('#0b1429')); g.setColorAt(0.5, QColor('#162443')); g.setColorAt(1.0, QColor('#261b3d'))
    else:
        g.setColorAt(0.0, QColor('#fbeadf')); g.setColorAt(0.5, QColor('#f4e2ec')); g.setColorAt(1.0, QColor('#e9e3f8'))
    p.fillRect(0, 0, w, h, g)
    r = QRadialGradient(w * 0.22, h * 0.15, w * 0.5)
    r.setColorAt(0.0, QColor(70, 130, 230, 100) if dark else QColor(255, 227, 200, 150))
    r.setColorAt(1.0, QColor(70, 130, 230, 0) if dark else QColor(255, 227, 200, 0))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(QPointF(w * 0.22, h * 0.15), w * 0.5, w * 0.5)
    for i, (x, y, ww, hh) in enumerate(((0.03, 0.05, 0.28, 0.70), (0.69, 0.20, 0.28, 0.75), (0.34, 0.85, 0.30, 0.50))):
        p.setBrush(QColor(12, 22, 44, 120) if dark else QColor(255, 250, 245, 145))
        p.drawRoundedRect(QRectF(x * w, y * h, ww * w, hh * h), 16, 16)
    p.end(); return im
for theme, name in (('experimental', 'dock_experimental.png'), ('classic', 'dock_classic.png')):
    d = DockWindow(); d.set_wallet(99531); d.set_theme(theme); d.show(); app.processEvents()
    shot = d.grab(); d.hide()
    W, H = OUTER_W + 80, OUTER_H + 80
    bg = backdrop(W, H, theme == 'experimental')
    p = QPainter(bg); p.drawPixmap(40, 36, shot); p.end()
    bg.save(os.path.join(ROOT, 'screenshots', name))
    print(theme, 'panel saved', shot.size().toTuple())
