import os,sys
os.environ['QT_QPA_PLATFORM']='offscreen'; os.environ.setdefault('QT_QPA_FONTDIR',r'C:\Windows\Fonts'); sys.path.insert(0,'.')
from PySide6.QtWidgets import QApplication
from malyshata.gift_dialog import GiftDialog
app=QApplication([]); d=GiftDialog(); d.show(); app.processEvents(); print('gift size',d.size().toTuple()); d.grab().save('screenshots/gift_dialog.png'); d.close()