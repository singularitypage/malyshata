"""Стихотворение в «Подарочке от Артура»: полный текст и читальное окно."""
from __future__ import annotations

import hashlib

from PySide6.QtWidgets import QLabel, QPushButton

from malyshata.gift_dialog import GiftDialog, GiftPoemDialog, poem_document_html
from malyshata.gift_poem import GIFT_POEM, GIFT_POEM_INTRO, GIFT_POEM_TITLE


def test_gift_poem_text_is_preserved_verbatim():
    assert GIFT_POEM_TITLE == 'Мой малышонок. Я всё ещё жду…'
    assert GIFT_POEM_INTRO.startswith('Я хотел озвучить это стихотворение при встрече.')
    assert GIFT_POEM_INTRO.endswith('Надеюсь, оно тебе понравится')
    assert GIFT_POEM.startswith('Уже который день встречаю я рассвет,')
    assert GIFT_POEM.endswith('**Потому что я тебя люблю.\nПотому что сам я так хочу.**')
    assert 'Под версию под Винды' not in GIFT_POEM
    assert 'озвучить это стихотворение' not in GIFT_POEM
    # Хэши фиксируют полный текст; при осознанной правке их нужно обновить.
    assert hashlib.sha256(GIFT_POEM_INTRO.encode('utf-8')).hexdigest() == '30057961ae28066e5cc60ed5c177b1dda2a8cd89a55ad60781ebe8be8a578453'
    assert hashlib.sha256(GIFT_POEM.encode('utf-8')).hexdigest() == 'b51c10f64187a52bb09bc17e9e65b852862c797e6fcfcf04df607a012bbe9661'
    assert len(GIFT_POEM.splitlines()) == 427
    assert sum(1 for line in GIFT_POEM.splitlines() if line.strip()) == 339
    assert GIFT_POEM.count('* * *') == 5


def test_gift_poem_document_keeps_stanzas_bold_and_separators():
    html = poem_document_html()
    assert html.count('<b>') == 7 and html.count('</b>') == 7
    assert '**' not in html
    assert html.count('* * *') == 5
    assert 'Я хотел озвучить это стихотворение' in html
    assert 'Потому что сам я так хочу.' in html
    assert 'Уже который день встречаю я рассвет,<br>И третий месяц длится наша пауза с тобою.' in html


def test_poem_reading_dialog_has_full_text_and_controls(qt_app):
    dlg = GiftPoemDialog()
    text = dlg.poem_browser.toPlainText()
    assert text.startswith(GIFT_POEM_INTRO)
    assert '**' not in text
    assert 'Уже который день встречаю я рассвет,' in text
    assert 'Потому что сам я так хочу.' in text
    assert dlg.poem_browser.isReadOnly()
    labels = [w.text() for w in dlg.findChildren(QLabel)]
    buttons = [w.text() for w in dlg.findChildren(QPushButton)]
    assert GIFT_POEM_TITLE in labels
    assert 'Назад к подарку' in buttons
    dlg.close()


def test_gift_dialog_has_poem_button_and_opens_reader(qt_app, monkeypatch):
    opened = {}

    def fake_exec(self):
        opened['dialog'] = self
        return 0

    monkeypatch.setattr(GiftPoemDialog, 'exec', fake_exec)
    dlg = GiftDialog()
    assert dlg.btn_poem.text() == 'Читать стихотворение'
    assert 'стихотворение' in dlg.btn_poem.toolTip().lower()
    dlg.btn_poem.click()
    assert 'dialog' in opened
    reader = opened['dialog']
    assert 'Потому что сам я так хочу.' in reader.poem_browser.toPlainText()
    dlg.close()
