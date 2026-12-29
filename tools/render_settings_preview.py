import os, sys
os.environ['QT_QPA_PLATFORM']='offscreen'; os.environ.setdefault('QT_QPA_FONTDIR', r'C:\Windows\Fonts')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from PySide6.QtWidgets import QApplication
from malyshata.settings_dialog import SettingsDialog
from malyshata.config import load_settings
app=QApplication([]); app.setStyle('Fusion'); app.setFont(__import__('malyshata.theme',fromlist=['font']).font(14))
d=SettingsDialog(load_settings(),['Мия','Луна','Барсик']); d.show(); app.processEvents(); d.grab().save(os.path.join(ROOT,'screenshots','settings.png')); print('settings saved', d.size().toTuple())