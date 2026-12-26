"""Тёплое новогоднее письмо от Артура — окно «Подарочек от Артура»."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout)

from .config import asset_path
from .settings_dialog import STYLE
from .theme import font, handwritten

GIFT_TITLE = 'Подарочек от Артура'
GIFT_GREETING = 'Дорогая Татьяна и моя любимая семья.'
GIFT_LETTER = (
    'Хочу поздравить вас от всей души с великим праздником - наступающим новым годом. '
    'Пожелать всего самого наилучшего, сказать, что я очень сильно их люблю и мне дико их не хватает. '
    'Сашку (ее младшую сестру), Мишу (их отчима) и маму.'
)
GIFT_CLOSING = 'Я вас очень-очень сильно люблю!'
GIFT_TEXT = GIFT_GREETING + '\n\n' + GIFT_LETTER + '\n\n' + GIFT_CLOSING

# Подарок: ПК-версия Artisha Connect и годовой подарочный аккаунт Artisha СБП.
GIFT_PC_URL = ('https://github.com/singularitypage/ArtishaConnect-Desktop/releases/download/'
               'v1.3.1-beta/ArtishaConnect-Setup-1.3.1-beta.exe')
GIFT_SITE_URL = 'https://artishavpn.hopto.org/'
GIFT_CABINET_URL = 'https://artishavpn.hopto.org/cabinet'
GIFT_ACCOUNT_EMAIL = 'tatyana.gift.artisha@gmail.com'
GIFT_PLAN_UNTIL = '26 декабря 2027 года'


class GiftDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(GIFT_TITLE)
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumSize(900, 700)
        self.setFont(font(14))
        self.setStyleSheet(STYLE + GIFT_QSS)
        self._build()
        self.adjustSize()

    @staticmethod
    def _link(href: str, caption: str, parent) -> QLabel:
        label = QLabel(parent)
        label.setObjectName('GiftLink')
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setText(f'<a href="{href}" style="color:#a43f65; text-decoration:none;">{caption}</a>')
        label.setOpenExternalLinks(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        label.setCursor(Qt.CursorShape.PointingHandCursor)
        label.setToolTip(href)
        return label

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(12)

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
        hello = QLabel(GIFT_GREETING, card)
        hello.setObjectName('GiftGreeting')
        hello.setWordWrap(True)
        hello.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cv.addWidget(hello)
        line = QFrame(card)
        line.setObjectName('GiftLine')
        line.setFixedHeight(1)
        cv.addWidget(line)
        body = QLabel(GIFT_LETTER, card)
        body.setObjectName('GiftBody')
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.PlainText)
        cv.addWidget(body)
        love = QLabel(GIFT_CLOSING, card)
        love.setObjectName('GiftLove')
        cv.addWidget(love)
        sign = QLabel('с любовью, Артур ♥', card)
        sign.setObjectName('GiftSign')
        sign.setAlignment(Qt.AlignmentFlag.AlignRight)
        cv.addWidget(sign)
        root.addWidget(card)

        # ── Подарок: ПК-приложение и год Artisha СБП ──────────────────
        present = QFrame(self)
        present.setObjectName('GiftPresent')
        pv = QVBoxLayout(present)
        pv.setContentsMargins(24, 16, 24, 16)
        pv.setSpacing(5)
        pk = QLabel('♥   ТВОЙ ПОДАРОК   ♥', present)
        pk.setObjectName('GiftPresentKicker')
        pv.addWidget(pk)
        pt = QLabel('Artisha Connect для ПК  +  целый год Artisha СБП', present)
        pt.setObjectName('GiftPresentTitle')
        pt.setWordWrap(True)
        pv.addWidget(pt)
        ps = QLabel(f'Подарочный аккаунт уже активен · безлимитный трафик · до {GIFT_PLAN_UNTIL}', present)
        ps.setObjectName('GiftPresentSub')
        ps.setWordWrap(True)
        pv.addWidget(ps)
        pa = QLabel(f'Подарочный аккаунт: {GIFT_ACCOUNT_EMAIL}', present)
        pa.setObjectName('GiftPresentAccount')
        pa.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        pv.addWidget(pa)
        links = QHBoxLayout()
        links.setSpacing(16)
        pc = self._link(GIFT_PC_URL, '↓  Скачать Artisha Connect для ПК', present)
        pc.setObjectName('GiftLink')
        pc.setStyleSheet('font-size: 15px; font-weight: 600;')
        links.addWidget(pc)
        site = self._link(GIFT_SITE_URL, 'Сайт Artisha СБП ↗', present)
        links.addWidget(site)
        cab = self._link(GIFT_CABINET_URL, 'Личный кабинет ↗', present)
        links.addWidget(cab)
        links.addStretch(1)
        pv.addLayout(links)
        root.addWidget(present)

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
QLabel#GiftLove { color: #a23e63; font-family: Georgia; font-size: 20px; font-weight: 700; }
QLabel#GiftSign { color: #bf6587; font-family: 'Segoe Print'; font-size: 20px; }
QFrame#GiftPresent { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #fff0d9, stop:0.52 #ffe3e6, stop:1 #eee6ff); border: 2px solid #f0cbbb; border-radius: 22px; }
QLabel#GiftPresentKicker { color: #b67a53; font-size: 12px; letter-spacing: 2px; font-weight: 600; }
QLabel#GiftPresentTitle { color: #4b3045; font-family: Georgia; font-size: 22px; font-weight: 700; }
QLabel#GiftPresentSub { color: #7e5c6e; font-size: 13px; }
QLabel#GiftPresentAccount { color: #8d7181; font-size: 12px; }
QLabel#GiftLink { color: #a43f65; font-size: 14px; }
"""
