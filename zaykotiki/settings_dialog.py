from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
import os
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from .card_art import prepare_photo_cover
from .config import (asset_path, default_photo_path, is_autostart_enabled, photo_path_for)
from .theme import INK, INK_SOFT, font, handwritten


class CountStepper(QWidget):
    """Аккуратный счётчик с кнопками «−» и «+»."""

    valueChanged = Signal(int)

    def __init__(self, value: int = 3, minimum: int = 1, maximum: int = 6, parent=None):
        super().__init__(parent)
        self._minimum = minimum
        self._maximum = maximum
        self._value = max(minimum, min(maximum, int(value)))
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.minus = QPushButton('−', self)
        self.minus.setObjectName('StepButton')
        self.minus.setFixedSize(38, 38)
        self.minus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.minus.setAccessibleName('Уменьшить количество котиков')
        self.minus.clicked.connect(lambda: self._step(-1))
        self.value_label = QLabel(str(self._value), self)
        self.value_label.setObjectName('StepValue')
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_label.setFixedSize(52, 38)
        self.plus = QPushButton('+', self)
        self.plus.setObjectName('StepButton')
        self.plus.setFixedSize(38, 38)
        self.plus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.plus.setAccessibleName('Увеличить количество котиков')
        self.plus.clicked.connect(lambda: self._step(1))
        layout.addWidget(self.minus)
        layout.addWidget(self.value_label)
        layout.addWidget(self.plus)
        self._refresh()

    def _step(self, delta: int) -> None:
        new = max(self._minimum, min(self._maximum, self._value + delta))
        if new != self._value:
            self._value = new
            self._refresh()
            self.valueChanged.emit(new)

    def _refresh(self) -> None:
        self.value_label.setText(str(self._value))
        self.minus.setEnabled(self._value > self._minimum)
        self.plus.setEnabled(self._value < self._maximum)

    def value(self) -> int:
        return self._value


class PhotoPreview(QWidget):
    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.setFixedSize(132, 124)
        self._pix = None
        self._error = False
        self.set_path(path)

    def set_path(self, path: str) -> None:
        self._pix = prepare_photo_cover(path, width=132, height=124, dpr=1.6)
        self._error = self._pix is None or self._pix.isNull()
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        clip = QPainterPath()
        clip.addRoundedRect(r, 22, 22)
        p.setClipPath(clip)
        if self._pix is not None and not self._pix.isNull():
            p.drawPixmap(r, self._pix, QRectF(0, 0, self._pix.width(), self._pix.height()))
        else:
            p.fillRect(r, QColor('#f5d6df'))
            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(QColor('#8f657b'))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "Фото не\nзагрузилось")
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor('#e4becd'), 2.2))
        p.drawRoundedRect(r, 22, 22)
        p.end()


class SettingsDialog(QDialog):
    """Аккуратное окно настроек. Не меняет файлы, пока пользователь не нажал «Сохранить»."""

    def __init__(self, settings: dict, cat_names: list[str], parent=None):
        super().__init__(parent)
        self._settings = dict(settings)
        self._initial_photo = photo_path_for(settings) if settings.get('photo') else str(default_photo_path())
        self._preview_path = photo_path_for(settings)
        self.photo_changed = False
        self.new_photo_source: str | None = None  # None = сбросить на встроенный портрет
        self.setWindowTitle('Настройки Зайкотиков')
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumWidth(820)
        self.setFont(font(14))
        self.setStyleSheet(STYLE)
        self._build(cat_names)
        self.adjustSize()
        # не выше экрана
        self.setMaximumHeight(760)

    def _card(self) -> QFrame:
        f = QFrame(self)
        f.setObjectName('Card')
        return f

    def _label(self, text: str, *, muted: bool = False, size: float | None = None,
               weight: QFont.Weight | None = None, wrap: bool = True) -> QLabel:
        lab = QLabel(text, self)
        if muted:
            lab.setObjectName('MutedLabel')
        if size is not None or weight is not None:
            f = lab.font()
            if size is not None: f.setPixelSize(int(size))
            if weight is not None: f.setWeight(weight)
            lab.setFont(f)
        lab.setWordWrap(wrap)
        return lab

    def _build(self, cat_names: list[str]) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(30, 24, 30, 24)
        root.setSpacing(14)

        # ---- шапка
        head = QHBoxLayout()
        head.setSpacing(14)
        icon_label = QLabel(self)
        icon_label.setFixedSize(62, 62)
        icon_label.setPixmap(QPixmap(str(asset_path('app_icon.png'))).scaled(
            62, 62, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        head.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        t = self._label('Настройки Зайкотиков', size=27, weight=QFont.Weight.Bold, wrap=False)
        t.setObjectName('Title')
        titles.addWidget(t)
        titles.addWidget(self._label('Маленькие радости для рабочего стола — по-твоему вкусу', muted=True, size=14, wrap=False))
        head.addLayout(titles, 1)
        root.addLayout(head)

        # ---- фото
        photo_card = self._card()
        pc = QHBoxLayout(photo_card)
        pc.setContentsMargins(20, 18, 20, 18)
        pc.setSpacing(18)
        self.photo_preview = PhotoPreview(self._preview_path, photo_card)
        pc.addWidget(self.photo_preview, 0, Qt.AlignmentFlag.AlignVCenter)
        pv = QVBoxLayout()
        pv.setSpacing(6)
        pv.addWidget(self._label('Фото для романтической открытки', size=17, weight=QFont.Weight.DemiBold))
        pv.addWidget(self._label('Встроенная галерея: 6 личных фотографий с тёплыми подписями. Своё фото заменит их во всех открытках.', muted=True, size=13))
        self.photo_name_label = self._label('', muted=True, size=12, wrap=False)
        self.photo_name_label.setStyleSheet('color: #b394a5;')
        pv.addWidget(self.photo_name_label)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_choose = QPushButton('Выбрать своё фото…', photo_card)
        self.btn_choose.setObjectName('SoftButton')
        self.btn_choose.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_choose.clicked.connect(self._choose_photo)
        self.btn_reset = QPushButton('Вернуть галерею', photo_card)
        self.btn_reset.setObjectName('SoftButton')
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self._reset_photo)
        row.addWidget(self.btn_choose)
        row.addWidget(self.btn_reset)
        row.addStretch(1)
        pv.addLayout(row)
        pc.addLayout(pv, 1)
        root.addWidget(photo_card)
        self._update_photo_name()

        # ---- характер и котики
        cat_card = self._card()
        cc = QVBoxLayout(cat_card)
        cc.setContentsMargins(22, 16, 22, 16)
        cc.setSpacing(8)
        crow = QHBoxLayout()
        crow.setSpacing(12)
        cl = QVBoxLayout()
        cl.setSpacing(0)
        cl.addWidget(self._label('Котиков на прогулке', size=16, weight=QFont.Weight.DemiBold, wrap=False))
        cl.addWidget(self._label('От 1 до 6. Сейчас: ' + ', '.join(cat_names), muted=True, size=12.5, wrap=False))
        crow.addLayout(cl, 1)
        self.count_stepper = CountStepper(int(self._settings.get('cat_count', 3)), 1, 6, cat_card)
        crow.addWidget(self.count_stepper, 0, Qt.AlignmentFlag.AlignVCenter)
        cc.addLayout(crow)
        line = QFrame(cat_card)
        line.setObjectName('Line')
        line.setFixedHeight(1)
        cc.addWidget(line)
        self.chk_chase = QCheckBox('Иногда бегать за курсором мышки', cat_card)
        self.chk_chase.setChecked(bool(self._settings.get('cursor_chase', True)))
        self.chk_chase.setToolTip('Если двигать мышкой, один из котиков может начать охотиться. Отключи, если это мешает работе.')
        cc.addWidget(self.chk_chase)
        self.chk_cards = QCheckBox('Иногда приносить романтическую открытку', cat_card)
        self.chk_cards.setChecked(bool(self._settings.get('auto_cards', True)))
        self.chk_cards.setToolTip('Раз в несколько минут котики сами принесут открытку с тёплыми словами.')
        cc.addWidget(self.chk_cards)
        self.chk_autostart = QCheckBox('Запускать Зайкотиков вместе с Windows', cat_card)
        self.chk_autostart.setChecked(is_autostart_enabled())
        self.chk_autostart.setToolTip('Добавит ярлык в автозагрузку текущего пользователя. Изменение применится после «Сохранить».')
        cc.addWidget(self.chk_autostart)
        root.addWidget(cat_card)

        # ---- подсказка
        hint_card = self._card()
        hint_card.setStyleSheet('QFrame#Card { background-color: #fff3ef; }')
        hc = QVBoxLayout(hint_card)
        hc.setContentsMargins(22, 13, 22, 13)
        hc.setSpacing(2)
        h_title = self._label('Как играть', size=14, weight=QFont.Weight.DemiBold)
        h_title.setStyleSheet('color: #8c5e7a;')
        hc.addWidget(h_title)
        h_text = self._label('Клик по сонному котику — он проснётся и убежит. Клик по проснувшемуся — погладить. Клик по миске — досыпать. Esc отменяет режим удочки или расстановки.', muted=True, size=12.5)
        hc.addWidget(h_text)
        root.addWidget(hint_card)

        # ---- кнопки
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        cancel = QPushButton('Отмена', self)
        cancel.setObjectName('GhostButton')
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton('Сохранить', self)
        ok.setObjectName('PrimaryButton')
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self._accept)
        bottom.addWidget(cancel)
        bottom.addWidget(ok)
        root.addLayout(bottom)

    def _update_photo_name(self) -> None:
        default = os.path.normcase(os.path.abspath(str(default_photo_path())))
        current = os.path.normcase(os.path.abspath(self._preview_path)) if self._preview_path else ''
        if current == default or not self._preview_path:
            self.photo_name_label.setText('Сейчас: встроенная галерея из 6 фотографий')
        else:
            name = os.path.basename(self._preview_path)
            self.photo_name_label.setText(f'Сейчас: {name}')

    def _choose_photo(self) -> None:
        start = os.path.dirname(self._preview_path) if self._preview_path else ''
        path, _ = QFileDialog.getOpenFileName(
            self, 'Выбери своё фото для открыток', start,
            'Изображения (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff);;Все файлы (*.*)')
        if not path:
            return
        test = prepare_photo_cover(path, width=132, height=124, dpr=1.0)
        if test is None or test.isNull():
            QMessageBox.warning(self, 'Не получилось', 'Не удалось открыть это изображение. Попробуй PNG или JPG.')
            return
        self._preview_path = path
        self.photo_preview.set_path(path)
        self.photo_changed = True
        try:
            self.new_photo_source = path
        except Exception:
            pass
        self._update_photo_name()

    def _reset_photo(self) -> None:
        default = str(default_photo_path())
        self._preview_path = default
        self.photo_preview.set_path(default)
        self.photo_changed = True
        self.new_photo_source = None
        self._update_photo_name()

    def _accept(self) -> None:
        # Проверяем, что выбранное фото всё ещё читается.
        if self.photo_changed and self.new_photo_source:
            test = prepare_photo_cover(self.new_photo_source, width=64, height=64, dpr=1.0)
            if test is None or test.isNull():
                QMessageBox.warning(self, 'Не получилось', 'Выбранное фото больше не читается. Выбери другое изображение.')
                return
        self.accept()

    def result_values(self) -> dict:
        return {
            'cursor_chase': self.chk_chase.isChecked(),
            'auto_cards': self.chk_cards.isChecked(),
            'cat_count': int(self.count_stepper.value()),
            'autostart': self.chk_autostart.isChecked(),
            'photo_changed': bool(self.photo_changed),
            'new_photo_source': self.new_photo_source,
        }


STYLE = """
QDialog { background-color: #fff8f0; color: #4b3346; }
QLabel { color: #4b3346; background: transparent; }
QLabel#Title { color: #4b3346; }
QLabel#MutedLabel { color: #91788a; }
QFrame#Card { background-color: #fffcf7; border: 1.5px solid #eed9df; border-radius: 20px; }
QFrame#line, QFrame#Line { background-color: #f1dfe5; border: none; max-height: 1px; min-height: 1px; }
QPushButton { font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; padding: 9px 18px; border-radius: 14px; }
QPushButton#PrimaryButton { background-color: #ff8fa9; color: #fffdf9; border: 1.5px solid #e27794; padding: 10px 26px; }
QPushButton#PrimaryButton:hover { background-color: #ff9fb6; }
QPushButton#PrimaryButton:pressed { background-color: #ef7c99; }
QPushButton#SoftButton { background-color: #fff3f1; color: #6e4a60; border: 1.5px solid #e7c4ce; }
QPushButton#SoftButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#StepButton { background-color: #fff3f1; color: #6e4a60; border: 1.5px solid #e7c4ce; border-radius: 19px; padding: 0; font-size: 21px; font-weight: 600; }
QPushButton#StepButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#StepButton:disabled { color: #d3bdc8; background-color: #fbf4f1; border-color: #f0e1e5; }
QLabel#StepValue { background-color: #fffdf8; color: #4b3346; border: 1.5px solid #e4c5d0; border-radius: 12px; font-size: 18px; font-weight: 600; }
QPushButton#GhostButton { background-color: transparent; color: #866579; border: 1.5px solid transparent; }
QPushButton#GhostButton:hover { background-color: #fff0eb; border-color: #efd5dc; }
QCheckBox { color: #5a3d52; font-size: 14.5px; spacing: 10px; padding: 4px 0; }
QCheckBox::indicator { width: 20px; height: 20px; }
QToolTip { background-color: #fffaf3; color: #4b3346; border: 1px solid #e5c7d2; padding: 6px 8px; }
"""
