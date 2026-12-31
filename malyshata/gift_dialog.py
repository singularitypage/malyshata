"""Тёплое новогоднее письмо от Артура — окно «Подарочек от Артура»."""
from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QTextBrowser, QVBoxLayout)

from .config import asset_path
from .gift_poem import GIFT_POEM, GIFT_POEM_INTRO, GIFT_POEM_TITLE
from .settings_dialog import STYLE
from .theme import font, handwritten, localize_stylesheet

GIFT_TITLE = 'Подарочек от Артура'
GIFT_GREETING = 'Дорогая Татьяна.'
GIFT_LETTER = (
    'Хочу поздравить тебя от всей души с великим праздником - наступающим новым годом. '
    'Пожелать всего самого наилучшего, сказать, что я очень сильно тебя люблю и мне дико тебя не хватает.'
)
GIFT_CLOSING = 'Я тебя очень-очень сильно люблю!'
GIFT_TEXT = GIFT_GREETING + '\n\n' + GIFT_LETTER + '\n\n' + GIFT_CLOSING

# Подарок: ПК-версия Artisha Connect и доступ Artisha СБП по уже активному ключу Артура.
GIFT_PC_URL = ('https://github.com/singularitypage/ArtishaConnect-Desktop/releases/download/'
               'v1.3.5-beta/ArtishaConnect-Setup-1.3.5-beta.exe')
GIFT_SITE_URL = 'https://artishavpn.hopto.org/'
GIFT_CABINET_URL = 'https://artishavpn.hopto.org/cabinet'
# Ключ подписки администратора Артура. Отдельный подарочный аккаунт не нужен.
GIFT_SUBSCRIPTION_URL = "https://artishavpn.hopto.org:1488/JXYvYrDi/abb6644a-2fbd-442c-ae08-e77aefb6eea2?format=json"


def poem_document_html() -> str:
    """HTML для читального окна: вступление и стихотворение с сохранением строф."""
    parts = [
        '<html><body style="font-family: Georgia; font-size: 16px; color: #5d3d52;">',
        ('<p align="center" style="font-family: Georgia; font-size: 16px; font-style: italic; '
         'color: #7e5c6e; margin-top: 0px; margin-bottom: 26px;">' + html.escape(GIFT_POEM_INTRO) + '</p>'),
    ]
    for block in re.split(r'\n\s*\n', GIFT_POEM.strip()):
        text = block.strip('\n')
        if not text.strip():
            continue
        if text.strip() == '* * *':
            parts.append('<p align="center" style="color: #c6869d; margin-top: 18px; '
                         'margin-bottom: 18px;">* * *</p>')
            continue
        escaped = html.escape(text)
        escaped = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escaped, flags=re.S)
        escaped = escaped.replace('\n', '<br>')
        parts.append('<p style="margin-top: 0px; margin-bottom: 14px;">' + escaped + '</p>')
    parts.append('</body></html>')
    return ''.join(parts)


class GiftDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(GIFT_TITLE)
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumSize(900, 640)
        self.setFont(font(14))
        self.setStyleSheet(localize_stylesheet(STYLE + GIFT_QSS))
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

    def _copy_subscription_key(self) -> None:
        QApplication.clipboard().setText(GIFT_SUBSCRIPTION_URL)
        self.copy_key_button.setText('Скопировано ♥')

    def _open_poem(self) -> None:
        dlg = GiftPoemDialog(self)
        dlg.exec()
        dlg.deleteLater()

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
        sub = QLabel('самое тёплое письмо для тебя', self)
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

        # ── Стихотворение: открывается в отдельном читальном окне ─────
        poem_box = QFrame(self)
        poem_box.setObjectName('GiftPoemBox')
        pv = QHBoxLayout(poem_box)
        pv.setContentsMargins(24, 12, 18, 12)
        pv.setSpacing(14)
        ptext = QVBoxLayout()
        ptext.setSpacing(1)
        poem_kicker = QLabel('♥   СТИХОТВОРЕНИЕ ДЛЯ ТЕБЯ   ♥', poem_box)
        poem_kicker.setObjectName('GiftPoemKicker')
        ptext.addWidget(poem_kicker)
        poem_title = QLabel(GIFT_POEM_TITLE, poem_box)
        poem_title.setObjectName('GiftPoemTitle')
        poem_title.setWordWrap(True)
        ptext.addWidget(poem_title)
        pv.addLayout(ptext, 1)
        self.btn_poem = QPushButton('Читать стихотворение', poem_box)
        self.btn_poem.setObjectName('GiftPoemButton')
        self.btn_poem.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_poem.setToolTip('Открыть стихотворение «Мой малышонок. Я всё ещё жду…»')
        self.btn_poem.clicked.connect(self._open_poem)
        pv.addWidget(self.btn_poem, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addWidget(poem_box)

        # ── Подарок: ПК-приложение и год Artisha СБП ──────────────────
        present = QFrame(self)
        present.setObjectName('GiftPresent')
        pv = QVBoxLayout(present)
        pv.setContentsMargins(24, 16, 24, 16)
        pv.setSpacing(5)
        pk = QLabel('♥   ТВОЙ ПОДАРОК   ♥', present)
        pk.setObjectName('GiftPresentKicker')
        pv.addWidget(pk)
        pt = QLabel('Artisha Connect для ПК  +  доступ Artisha СБП', present)
        pt.setObjectName('GiftPresentTitle')
        pt.setWordWrap(True)
        pv.addWidget(pt)
        ps = QLabel('Ключ Артура уже активен — открой Artisha Connect и скопируй его из подарка.', present)
        ps.setObjectName('GiftPresentSub')
        ps.setWordWrap(True)
        pv.addWidget(ps)
        key_box = QFrame(present)
        key_box.setObjectName('GiftKeyBox')
        kb = QHBoxLayout(key_box)
        kb.setContentsMargins(12, 7, 10, 7)
        kb.setSpacing(10)
        self.key_label = QLabel(f'Ключ подписки — уже активен: {GIFT_SUBSCRIPTION_URL}', key_box)
        self.key_label.setObjectName('GiftSubscriptionKey')
        self.key_label.setWordWrap(True)
        self.key_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.key_label.setToolTip('Ключ подписки Артура для Artisha Connect. Скопируй его в приложение.')
        kb.addWidget(self.key_label, 1)
        self.copy_key_button = QPushButton('Скопировать ключ', key_box)
        self.copy_key_button.setObjectName('GiftCopyButton')
        self.copy_key_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_key_button.clicked.connect(self._copy_subscription_key)
        kb.addWidget(self.copy_key_button)
        pv.addWidget(key_box)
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


class GiftPoemDialog(QDialog):
    """Читальное окно со стихотворением Артура: вступление и полный текст."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Стихотворение для тебя')
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumSize(820, 640)
        self.resize(900, 800)
        self.setFont(font(14))
        self.setStyleSheet(localize_stylesheet(STYLE + GIFT_QSS))
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(14)
        icon = QLabel(self)
        icon.setFixedSize(56, 56)
        icon.setPixmap(QPixmap(str(asset_path('app_icon.png'))).scaled(
            56, 56, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        head.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        kicker = QLabel('♥   СТИХОТВОРЕНИЕ ДЛЯ ТЕБЯ   ♥', self)
        kicker.setObjectName('GiftPoemKicker')
        titles.addWidget(kicker)
        title = QLabel(GIFT_POEM_TITLE, self)
        title.setObjectName('GiftPoemDialogTitle')
        title.setWordWrap(True)
        titles.addWidget(title)
        head.addLayout(titles, 1)
        root.addLayout(head)

        card = QFrame(self)
        card.setObjectName('GiftPoemCard')
        cv = QVBoxLayout(card)
        cv.setContentsMargins(8, 8, 8, 8)
        cv.setSpacing(0)
        self.poem_browser = QTextBrowser(card)
        self.poem_browser.setObjectName('GiftPoemText')
        self.poem_browser.setFrameShape(QFrame.Shape.NoFrame)
        self.poem_browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.poem_browser.setOpenExternalLinks(False)
        self.poem_browser.setFont(font(16))
        self.poem_browser.setHtml(poem_document_html())
        self.poem_browser.document().setDocumentMargin(30)
        cv.addWidget(self.poem_browser, 1)
        root.addWidget(card, 1)

        foot = QHBoxLayout()
        foot.addStretch(1)
        back = QPushButton('Назад к подарку', self)
        back.setObjectName('SoftButton')
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.accept)
        foot.addWidget(back)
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
QFrame#GiftKeyBox { background-color: #fffaf5; border: 1px solid #e6b8ca; border-radius: 14px; }
QLabel#GiftSubscriptionKey { color: #5a3a50; font-family: 'Consolas'; font-size: 12px; }
QPushButton#GiftCopyButton { background-color: #a43f65; color: #fffaf5; border: none; border-radius: 13px; padding: 7px 12px; font-size: 12px; font-weight: 600; }
QPushButton#GiftCopyButton:hover { background-color: #8e3257; }
QFrame#GiftPoemBox { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #f6ecff, stop:0.55 #ffe9f2, stop:1 #fff0df); border: 2px solid #e7c0d7; border-radius: 20px; }
QLabel#GiftPoemKicker { color: #ad6f9e; font-size: 12px; letter-spacing: 2px; font-weight: 600; }
QLabel#GiftPoemTitle { color: #4b3045; font-family: Georgia; font-size: 22px; font-weight: 700; }
QLabel#GiftPoemDialogTitle { color: #4b3045; font-family: Georgia; font-size: 28px; font-weight: 700; }
QPushButton#GiftPoemButton { background-color: #a43f65; color: #fffaf5; border: none; border-radius: 15px; padding: 10px 18px; font-size: 13px; font-weight: 600; }
QPushButton#GiftPoemButton:hover { background-color: #8e3257; }
QFrame#GiftPoemCard { background-color: #fffaf5; border: 2px solid #efccd8; border-radius: 22px; }
QTextBrowser#GiftPoemText { background: transparent; border: none; color: #5d3d52; }
QScrollBar:vertical { background: transparent; width: 14px; margin: 6px 2px 6px 2px; }
QScrollBar::handle:vertical { background: #e2b6c9; min-height: 36px; border-radius: 5px; }
QScrollBar::handle:vertical:hover { background: #d39ab3; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; border: none; background: transparent; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""
