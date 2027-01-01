import os, sys
os.environ['QT_QPA_PLATFORM']='offscreen'; os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
from PySide6.QtWidgets import QApplication
from malyshata.settings_dialog import SettingsDialog
from malyshata.config import DEFAULTS
from malyshata.theme import font
app=QApplication([]); app.setStyle('Fusion'); app.setFont(font(14))

def backdrop(w, h, dark):
    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(im); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    g = QLinearGradient(0, 0, w, h)
    if dark:
        g.setColorAt(0.0, QColor('#0a1226')); g.setColorAt(0.5, QColor('#141f3d')); g.setColorAt(1.0, QColor('#241a3c'))
    else:
        g.setColorAt(0.0, QColor('#fdf1e8')); g.setColorAt(0.5, QColor('#f6e6ee')); g.setColorAt(1.0, QColor('#eae3fa'))
    p.fillRect(0, 0, w, h, g)
    r = QRadialGradient(w * 0.78, h * 0.12, max(w, h) * 0.55)
    r.setColorAt(0.0, QColor(70, 120, 220, 95) if dark else QColor(255, 227, 203, 150))
    r.setColorAt(1.0, QColor(70, 120, 220, 0) if dark else QColor(255, 227, 203, 0))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(r); p.drawEllipse(QPointF(w * 0.78, h * 0.12), max(w, h) * 0.55, max(w, h) * 0.55)
    # полупрозрачные окна на фоне, чтобы было видно стекло
    for i, (x, y, ww, hh) in enumerate(((0.04, 0.10, 0.30, 0.32), (0.64, 0.55, 0.30, 0.30), (0.36, 0.78, 0.28, 0.20))):
        p.setBrush(QColor(22, 34, 64, 110) if dark else QColor(255, 250, 245, 150))
        p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(QRectF(x * w, y * h, ww * w, hh * h), 18, 18)
    p.end(); return im

# Выбор темы отключён: окно настроек всегда в классике 1.16.
for theme, name in (('classic', 'settings.png'),):
    # Для скриншотов — чистые настройки по умолчанию, без личных данных.
    settings = dict(DEFAULTS)
    settings.update({'ui_theme': theme, 'autostart': False, 'sounds_on': True, 'music_on': True})
    d = SettingsDialog(settings, ['Буся'])
    d.adjustSize(); d.show(); app.processEvents()

    def save_current(filename):
        app.processEvents()
        shot = d.grab()
        W, H = d.width() + 120, d.height() + 110
        bg = backdrop(W, H, False)
        p = QPainter(bg); p.drawPixmap(60, 55, shot); p.end()
        bg.save(os.path.join(ROOT, 'screenshots', filename))
        print(theme, filename, 'saved', d.size().toTuple())

    save_current(name)
    # Вторая страница — звук и громкости: отдельный скриншот для README.
    d._show_page(1)
    save_current('settings_sound.png')
    d.close()
