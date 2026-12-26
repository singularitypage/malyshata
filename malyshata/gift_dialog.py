"""Тёплое новогоднее письмо от Артура — окно «Подарочек от Артура»."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout)

from .config import asset_path
from .settings_dialog import STYLE
from .theme import font, handwritten

GIFT_TITLE = 'Подарочек от Артура'
GIFT_TEXT = (
    'Дорогая Татьяна и моя любимая семья.\n\n'
    'Хочу поздравить вас от всей души с великим праздником - наступающим новым годом. '
    'Пожелать всего самого наилучшего, сказать, что я очень сильно их люблю и мне дико их не хватает. '
    'Сашку (ее младшую сестру), Мишу (их отчима) и маму.'
)


class GiftDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(GIFT_TITLE)
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumWidth(860)
        self.setFont(font(14))
        self.setStyleSheet(STYLE + GIFT_QSS)
        self._build()
        self.adjustSize()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        icon = QLabel(self)
        icon.setFixedSize(62, 62)
        icon.setPixmap(QPixmap(str(asset_path('app_icon.png'))).scaled(
            62, 62, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        head.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(GIFT_TITLE, self)
        title.setObjectName('GiftTitle')
        titles.addWidget(title)
        sub = QLabel('самое тёплое письмо для тебя и всей семьи', self)
        sub.setObjectName('GiftSub')
        titles.addWidget(sub)
        head.addLayout(titles, 1)
        snow = QLabel('❄  ♥  ❄', self)
        snow.setObjectName('GiftSnow')
        head.addWidget(snow, 0, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        root.addLayout(head)

        card = QFrame(self)
        card.setObjectName('GiftCard')
        cv = QVBoxLayout(card)
        cv.setContentsMargins(34, 22, 34, 24)
        cv.setSpacing(10)
        kicker = QLabel('♥   для самых любимых   ♥', card)
        kicker.setObjectName('GiftKicker')
        kicker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cv.addWidget(kicker)
        hello = QLabel('Дорогая Татьяна и моя любимая семья.', card)
        hello.setObjectName('GiftGreeting')
        hello.setWordWrap(True)
        hello.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cv.addWidget(hello)
        line = QFrame(card)
        line.setObjectName('GiftLine')
        line.setFixedHeight(1)
        cv.addWidget(line)
        body = QLabel('Хочу поздравить вас от всей души с великим праздником - наступающим новым годом. '
                      'Пожелать всего самого наилучшего, сказать, что я очень сильно их люблю и мне дико их не хватает.', card)
        body.setObjectName('GiftBody')
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.PlainText)
        cv.addWidget(body)
        names = QLabel('Сашку (ее младшую сестру), Мишу (их отчима) и маму.', card)
        names.setObjectName('GiftNames')
        names.setWordWrap(True)
        cv.addWidget(names)
        sign = QLabel('с любовью, Артур ♥', card)
        sign.setObjectName('GiftSign')
        sign.setAlignment(Qt.AlignmentFlag.AlignRight)
        cv.addWidget(sign)
        root.addWidget(card)

        foot = QHBoxLayout()
        note = QLabel('Пусть новый год будет самым тёплым и счастливым', self)
        note.setObjectName('TinyLabel')
        foot.addWidget(note)
        foot.addStretch(1)
        ok = QPushButton('Спасибо ♥', self)
        ok.setObjectName('PrimaryButton')
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        foot.addWidget(ok)
        root.addLayout(foot)


GIFT_QSS = """
QDialog { background-color: #fff6ef; }
QLabel#GiftTitle { color: #4b3045; font-family: Georgia; font-size: 32px; font-weight: 700; }
QLabel#GiftSub { color: #a18492; font-size: 13px; font-family: 'Segoe UI'; }
QLabel#GiftSnow { color: #ee9ab3; font-size: 24px; }
QFrame#GiftCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fff9ef, stop:0.55 #ffecef, stop:1 #f5e9fb); border: 2px solid #efccd8; border-radius: 26px; }
QLabel#GiftKicker { color: #c6869d; font-size: 12px; letter-spacing: 2px; }
QLabel#GiftGreeting { color: #53354b; font-family: Georgia; font-size: 26px; font-weight: 700; }
QFrame#GiftLine { background-color: #ecc8d4; border: none; }
QLabel#GiftBody { color: #5d3d52; font-family: Georgia; font-size: 19px; }
QLabel#GiftNames { color: #5d3d52; font-family: Georgia; font-size: 19px; font-weight: 700; }
QLabel#GiftSign { color: #bf6587; font-family: 'Segoe Print'; font-size: 20px; }
"""
