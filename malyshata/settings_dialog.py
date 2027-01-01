from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget)

from . import __version__
from .cat_style import ALL_STYLES, MAX_CATS
from .changelog_dialog import ChangelogDialog
from .config import IS_WINDOWS, asset_path
from .theme import font, localize_stylesheet
from .ui_theme import DEFAULT_UI_THEME, normalize_ui_theme
from .win_effects import apply_acrylic


def _count_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        word = 'котик'
    elif 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        word = 'котика'
    else:
        word = 'котиков'
    return f'{n} {word}'


def _curiosity_word(v: int) -> str:
    if v <= 0:
        return 'не смотрят'
    if v <= 25:
        return 'чуть-чуть'
    if v <= 60:
        return 'иногда'
    if v <= 85:
        return 'часто'
    return 'очень часто'


def _mischief_word(v: int) -> str:
    if v <= 0:
        return 'никогда'
    if v <= 8:
        return 'очень редко'
    if v <= 30:
        return 'редко'
    if v <= 65:
        return 'иногда'
    return 'часто'


class LozengeCheckBox(QCheckBox):
    """Мягкий переключатель-пилюля вместо системного квадратика."""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFont(font(14.5, QFont.Weight.Medium))
        self._theme = DEFAULT_UI_THEME
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_theme(self, theme: str) -> None:
        self._theme = normalize_ui_theme(theme)
        self.update()

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        return QSize(fm.horizontalAdvance(self.text()) + 72, 36)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        checked = self.isChecked()
        hover = self.underMouse()
        track = QRectF(1.0, (self.height() - 25.0) / 2.0, 47.0, 25.0)
        dark = self._theme == 'experimental'
        if dark:
            if checked:
                p.setBrush(QColor('#4f8cff') if not hover else QColor('#69a1ff'))
                p.setPen(QPen(QColor('#7aaeff'), 1.4))
            else:
                p.setBrush(QColor(22, 32, 56, 230) if not hover else QColor(30, 43, 73, 235))
                p.setPen(QPen(QColor(86, 111, 166, 180), 1.4))
        elif checked:
            p.setBrush(QColor('#ff8fa9') if not hover else QColor('#ff9fb6'))
            p.setPen(QPen(QColor('#de6f8e'), 1.6))
        else:
            p.setBrush(QColor('#f7e6ec') if not hover else QColor('#f9dce6'))
            p.setPen(QPen(QColor('#e6bfd0'), 1.6))
        p.drawRoundedRect(track, 12.5, 12.5)
        kx = track.right() - 12.8 if checked else track.left() + 12.8
        p.setBrush(QColor('#f6f9ff') if dark else QColor('#fffdf9'))
        p.setPen(QPen(QColor('#9cb9e8') if dark else QColor('#e8b8c8'), 1.3))
        p.drawEllipse(QRectF(kx - 9.2, track.center().y() - 9.2, 18.4, 18.4))
        p.setFont(self.font())
        p.setPen(QColor('#e8eeff') if dark else QColor('#5a3a50'))
        p.drawText(QRectF(59.0, 0, self.width() - 60.0, self.height()),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
        p.end()


class SliderRow(QWidget):
    """Заголовок, нежная подсказка, значение-облачко и ползунок."""

    def __init__(self, title: str, subtitle: str, minimum: int, maximum: int, value: int,
                 formatter, ends: tuple[str, str], parent=None):
        super().__init__(parent)
        self._formatter = formatter
        self._minimum = minimum
        self._maximum = maximum
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(8)
        title_label = QLabel(title, self)
        title_label.setFont(font(16.0, QFont.Weight.DemiBold))
        title_label.setObjectName('RowTitle')
        head.addWidget(title_label)
        head.addStretch(1)
        self.badge = QLabel(self)
        self.badge.setObjectName('ValueBadge')
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setMinimumHeight(28)
        head.addWidget(self.badge)
        lay.addLayout(head)
        if subtitle:
            sub = QLabel(subtitle, self)
            sub.setObjectName('MutedLabel')
            sub.setFont(font(12.8))
            sub.setWordWrap(True)
            lay.addWidget(sub)
        self.slider = QSlider(Qt.Orientation.Horizontal, self)
        self.slider.setObjectName('RomanticSlider')
        self.slider.setRange(minimum, maximum)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(max(1, (maximum - minimum) // 6 or 1))
        self.slider.setValue(value)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.valueChanged.connect(self._changed)
        lay.addWidget(self.slider)
        ends_row = QHBoxLayout()
        self.start_label = QLabel(ends[0] if ends else '', self)
        self.end_label = QLabel(ends[1] if len(ends) > 1 else '', self)
        for lab in (self.start_label, self.end_label):
            lab.setObjectName('TinyLabel')
        ends_row.addWidget(self.start_label)
        ends_row.addStretch(1)
        ends_row.addWidget(self.end_label)
        lay.addLayout(ends_row)
        self._changed(value)

    def _changed(self, value: int) -> None:
        self.badge.setText(self._formatter(int(value)))

    def value(self) -> int:
        return int(self.slider.value())


class VolumeCell(QWidget):
    """Компактный ползунок громкости: название, процент и шкала."""

    def __init__(self, title: str, value: int, tooltip: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        head = QHBoxLayout()
        head.setSpacing(4)
        title_label = QLabel(title, self)
        title_label.setObjectName('RowTitle')
        title_label.setFont(font(12.8, QFont.Weight.DemiBold))
        head.addWidget(title_label)
        head.addStretch(1)
        self.badge = QLabel(self)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFont(font(11.2, QFont.Weight.DemiBold))
        self.badge.setStyleSheet(
            'color: #71475d; background-color: #fff0f4; border: 1.2px solid #f0c8d5; '
            'border-radius: 10px; padding: 1px 6px;')
        head.addWidget(self.badge)
        lay.addLayout(head)
        self.slider = QSlider(Qt.Orientation.Horizontal, self)
        self.slider.setObjectName('RomanticSlider')
        self.slider.setRange(0, 200)
        self.slider.setSingleStep(5)
        self.slider.setPageStep(25)
        self.slider.setValue(max(0, min(200, int(value))))
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.setToolTip(tooltip)
        self.slider.valueChanged.connect(self._changed)
        lay.addWidget(self.slider)
        self._changed(self.slider.value())

    def _changed(self, value: int) -> None:
        self.badge.setText(f'{int(value)}%')

    def value(self) -> int:
        return int(self.slider.value())


class SettingsDialog(QDialog):
    """Романтичное окно настроек: ползунки, мягкие переключатели, без лишнего."""

    def __init__(self, settings: dict, cat_names: list[str] | None = None, parent=None,
                 restore_callback=None, developer_callback=None, spawn_cats_callback=None,
                 items_callback=None, icons_supported: bool = True):
        super().__init__(parent)
        self._settings = dict(settings)
        self._restore_callback = restore_callback
        self._developer_callback = developer_callback
        self._spawn_cats_callback = spawn_cats_callback
        self._items_callback = items_callback
        self._icons_supported = bool(icons_supported)
        self.setWindowTitle('Настройки Малышат')
        self.setWindowIcon(QIcon(str(asset_path('app_icon.ico'))))
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.setModal(True)
        self.setMinimumWidth(960)
        self.setFont(font(14))
        self._theme = normalize_ui_theme(self._settings.get('ui_theme', DEFAULT_UI_THEME))
        self._glass = self._theme == 'experimental'
        if self._glass:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(stylesheet_for_theme(self._theme))
        self._build()
        self.adjustSize()
        self.setMaximumHeight(980)
        # Высокие карточки с переносами текста иногда не помещаются в размер,
        # который QDialog выбирает при показе. Не даём окну сжаться ниже контента.
        needed = min(self.sizeHint().height(), 980)
        if needed > self.height():
            self.setMinimumHeight(needed)
            self.adjustSize()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._glass:
            try:
                apply_acrylic(int(self.winId()), (10, 16, 32, 176))
            except Exception:
                pass
            QTimer.singleShot(120, self._apply_glass)

    def _apply_glass(self) -> None:
        if self._glass:
            try:
                apply_acrylic(int(self.winId()), (10, 16, 32, 176))
            except Exception:
                pass

    def paintEvent(self, event) -> None:
        if not self._glass:
            super().paintEvent(event)
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 22, 22)
        p.fillPath(path, QColor(13, 19, 36, 208))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(118, 146, 224, 95), 1.2))
        p.drawPath(path)
        p.end()

    def _label(self, text: str, *, object_name: str | None = None, size: float | None = None,
               weight: QFont.Weight | None = None, wrap: bool = True) -> QLabel:
        lab = QLabel(text, self)
        if object_name:
            lab.setObjectName(object_name)
        if size is not None or weight is not None:
            f = font(size or 14, weight or QFont.Weight.Normal)
            lab.setFont(f)
        lab.setWordWrap(wrap)
        return lab

    def _card(self, parent=None) -> QFrame:
        frame = QFrame(parent or self)
        frame.setObjectName('Card')
        return frame

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        # ---- шапка
        hero = QFrame(self)
        hero.setObjectName('Hero')
        hh = QHBoxLayout(hero)
        hh.setContentsMargins(22, 14, 24, 14)
        hh.setSpacing(16)
        icon_label = QLabel(hero)
        icon_label.setFixedSize(64, 64)
        icon_label.setPixmap(QPixmap(str(asset_path('app_icon.png'))).scaled(
            64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        hh.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel('Настройки Малышат', hero)
        title.setObjectName('Title')
        titles.addWidget(title)
        if self._icons_supported:
            sub_text = 'Котики, графика, значки и забота · изменения применяются после «Сохранить»'
        else:
            sub_text = 'Котики, графика и забота · изменения применяются после «Сохранить»'
        sub = QLabel(sub_text, hero)
        sub.setObjectName('HeroSub')
        sub.setWordWrap(True)
        titles.addWidget(sub)
        hh.addLayout(titles, 1)
        ver = QLabel(f'Малышата · {__version__}', hero)
        ver.setObjectName('VersionPill')
        hh.addWidget(ver, 0, Qt.AlignmentFlag.AlignBottom)
        root.addWidget(hero)

        # Две смысловые колонки: слева — кто живёт и как выглядит, справа — характер.
        columns = QHBoxLayout()
        columns.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)

        # ---- котики
        company = self._card()
        cv = QVBoxLayout(company)
        cv.setContentsMargins(20, 14, 20, 14)
        cv.setSpacing(6)
        cv.addWidget(self._label('Кошачья компания', object_name='CardTitle', size=18.0, weight=QFont.Weight.Bold))
        names = ' · '.join(style.name for style in ALL_STYLES)
        cv.addWidget(self._label('Семь окрасов, десять имён: ' + names, object_name='MutedLabel', size=12.2))
        count = max(1, int(self._settings.get('cat_count', 3)))
        normal_limit = MAX_CATS
        if bool(self._settings.get('dev_unlimited_cats', False)):
            count_max = max(normal_limit, count)
        else:
            count_max = normal_limit
            count = min(count, normal_limit)
        self.count_row = SliderRow('Сколько котиков гуляет?',
                                   'Первым всегда появляется Буся, за ним — Барсик, потом остальные',
                                   1, count_max, count, _count_word, ('1', str(count_max)), company)
        cv.addWidget(self.count_row)
        left.addWidget(company)

        # ---- графика
        graphics = self._card()
        gv = QVBoxLayout(graphics)
        gv.setContentsMargins(20, 14, 20, 14)
        gv.setSpacing(3)
        gv.addWidget(self._label('Графика и оптимизация', object_name='CardTitle', size=18.0, weight=QFont.Weight.Bold))
        self.chk_pixel = LozengeCheckBox('Пиксельный ретро-фильтр', graphics)
        self.chk_pixel.setChecked(bool(self._settings.get('pixel_filter', False)))
        self.chk_pixel.setToolTip('Крупные пиксели вместо плавных линий. Кадры готовятся один раз и кэшируются')
        gv.addWidget(self.chk_pixel)
        self.chk_power = LozengeCheckBox('Режим экономии', graphics)
        self.chk_power.setChecked(bool(self._settings.get('power_saving', False)))
        self.chk_power.setToolTip('Реже обновляет картинку и отключает искры — меньше нагрузки на слабый компьютер')
        gv.addWidget(self.chk_power)
        gv.addWidget(self._label('Для слабых компьютеров и ноутбуков. Если выключить — максимальная плавность и эффекты.',
                                 object_name='MutedLabel', size=12.2))
        left.addWidget(graphics)

        # ---- громкость звуков и основной музыки
        volume = self._card()
        vv = QVBoxLayout(volume)
        vv.setContentsMargins(20, 10, 20, 10)
        vv.setSpacing(4)
        vh = QHBoxLayout()
        vh.setSpacing(8)
        vh.addWidget(self._label('Громкость звука', object_name='CardTitle', size=18.0,
                                 weight=QFont.Weight.Bold, wrap=False))
        vh.addStretch(1)
        vh.addWidget(self._label('100% — как сейчас', object_name='MutedLabel',
                                 size=11.0, wrap=False))
        self.chk_music = LozengeCheckBox('Музыка', volume)
        self.chk_music.setChecked(bool(self._settings.get('music_on', False)))
        self.chk_music.setToolTip('Включить или выключить фоновую музыку. '
                                  'Громкость — ползунком «Музыка» ниже')
        vh.addWidget(self.chk_music)
        vv.addLayout(vh)
        volume_cells = QHBoxLayout()
        volume_cells.setSpacing(14)
        self.meow_volume_row = VolumeCell(
            'Мяуканье', int(self._settings.get('meow_volume', 100)),
            'Громкость мяуканья: 100% — как сейчас, 200% — вдвое громче', volume)
        self.step_volume_row = VolumeCell(
            'Лапки', int(self._settings.get('step_volume', 100)),
            'Громкость шагов лапок: 100% — как сейчас, 200% — вдвое громче', volume)
        self.music_volume_row = VolumeCell(
            'Музыка', int(self._settings.get('music_volume', 100)),
            'Громкость основной музыки: 100% — как сейчас, 200% — максимум', volume)
        for cell in (self.meow_volume_row, self.step_volume_row, self.music_volume_row):
            volume_cells.addWidget(cell, 1)
        vv.addLayout(volume_cells)
        left.addWidget(volume)

        # ---- предметы на рабочем столе: перетаскивание, удаление и возврат монет
        things = self._card()
        tv = QVBoxLayout(things)
        tv.setContentsMargins(20, 14, 20, 14)
        tv.setSpacing(5)
        tv.addWidget(self._label('Предметы на столе', object_name='CardTitle', size=18.0,
                                  weight=QFont.Weight.Bold))
        tv.addWidget(self._label('Миски, лежанки и ТВ-кровати можно перетаскивать, а ПКМ по предмету — убрать. Кнопка ниже убирает всё сразу; за ТВ-кровати малышарики вернутся.',
                                 object_name='MutedLabel', size=12.2))
        items_row = QHBoxLayout()
        items_row.setSpacing(12)
        self.btn_clear_items = QPushButton('Убрать все предметы', things)
        self.btn_clear_items.setObjectName('SoftButton')
        self.btn_clear_items.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_items.setToolTip('Убрать все миски, лежанки и ТВ-кровати; потраченные на ТВ-кровати малышарики вернутся')
        self.btn_clear_items.clicked.connect(self._clear_items)
        items_row.addWidget(self.btn_clear_items)
        self.items_status = QLabel('', things)
        self.items_status.setObjectName('MutedLabel')
        self.items_status.setWordWrap(True)
        items_row.addWidget(self.items_status, 1)
        tv.addLayout(items_row)
        left.addWidget(things)
        # Выбор темы отключён: используется только классика 1.16.
        left.addStretch(1)

        # ---- характер и забота
        character = self._card()
        chv = QVBoxLayout(character)
        chv.setContentsMargins(20, 14, 20, 14)
        chv.setSpacing(2)
        chv.addWidget(self._label('Характер и забота', object_name='CardTitle', size=18.0, weight=QFont.Weight.Bold))
        self.chk_chase = LozengeCheckBox('Иногда бегать за курсором', character)
        self.chk_chase.setChecked(bool(self._settings.get('cursor_chase', True)))
        self.chk_chase.setToolTip('Если двигать мышкой, один из котиков иногда начинает охоту')
        chv.addWidget(self.chk_chase)
        self.chk_sounds = LozengeCheckBox('Звуки: мурлыканье, мяу и лапки', character)
        self.chk_sounds.setChecked(bool(self._settings.get('sounds_on', True)))
        self.chk_sounds.setToolTip('Звуки малышат: мурлыканье, мяу и мягкое топанье лапками. '
                                   'Громкость мяуканья и лапок — в карточке «Громкость звука»')
        chv.addWidget(self.chk_sounds)
        self.chk_cards = LozengeCheckBox('Котик сам приносит фото из галереи', character)
        self.chk_cards.setChecked(bool(self._settings.get('auto_cards', True)))
        self.chk_cards.setToolTip('Иногда котик сам вытягивает открытку с тёплыми словами и фото. Выключено — только по кнопке «Сюрприз»')
        chv.addWidget(self.chk_cards)
        if IS_WINDOWS:
            autostart_label = 'Запускать Малышат вместе с Windows'
            autostart_tip = 'Добавляет приложение в автозагрузку текущего пользователя'
        else:
            autostart_label = 'Запускать Малышат при входе в систему'
            autostart_tip = 'Создаёт ярлык автозапуска в ~/.config/autostart'
        self.chk_autostart = LozengeCheckBox(autostart_label, character)
        self.chk_autostart.setChecked(bool(self._settings.get('autostart', False)))
        self.chk_autostart.setToolTip(autostart_tip)
        chv.addWidget(self.chk_autostart)
        self.chk_night = LozengeCheckBox('Ночной сон с 01:00 до 09:00 (МСК)', character)
        self.chk_night.setChecked(bool(self._settings.get('night_schedule', True)))
        self.chk_night.setToolTip('С часу ночи до девяти утра котики в основном спят. Выключено — расписание сна не действует')
        chv.addWidget(self.chk_night)
        self.chk_rod_sleep = LozengeCheckBox('Удочка не будит спящих котиков', character)
        self.chk_rod_sleep.setChecked(bool(self._settings.get('fishing_spares_sleeping', True)))
        self.chk_rod_sleep.setToolTip('Если включено, соня на лежанке или значке не проснётся от удочки и присоединится к игре, когда выспится. Выключено — рыбка будит всех')
        chv.addWidget(self.chk_rod_sleep)
        right.addWidget(character)

        # ---- значки рабочего стола
        curious = self._card()
        qv = QVBoxLayout(curious)
        qv.setContentsMargins(20, 14, 20, 14)
        qv.setSpacing(6)
        qv.addWidget(self._label('Значки рабочего стола', object_name='CardTitle', size=18.0, weight=QFont.Weight.Bold))
        self.chk_steal = LozengeCheckBox('Котики могут воровать значки за верёвку', curious)
        self.chk_steal.setChecked(bool(self._settings.get('icon_stealing', True)))
        self.chk_steal.setToolTip('Котики привязывают верёвку к ярлыку и перетаскивают его по столу. Кликни по котику или украденному значку — вернёт его на место')
        qv.addWidget(self.chk_steal)
        qv.addWidget(self._label('Привяжут верёвочку к ярлыку и потянут его по столу. Заметила шалость — кликни по котику или украденному значку: он потянет значок обратно на родное место. После выхода всё вернётся само.',
                                 object_name='MutedLabel', size=12.2))
        self.curiosity_row = SliderRow('Любопытство',
                                       'Как часто разглядывают значки',
                                       0, 100, max(0, min(100, int(self._settings.get('icon_curiosity', 55)))),
                                       _curiosity_word, ('0', '100'), curious)
        qv.addWidget(self.curiosity_row)
        self.mischief_row = SliderRow('Озорство',
                                      'Как часто пробуют утащить значок за верёвку',
                                      0, 100, max(0, min(100, int(self._settings.get('icon_mischief', 4)))),
                                      _mischief_word, ('0', '100'), curious)
        qv.addWidget(self.mischief_row)
        rr = QHBoxLayout()
        rr.setSpacing(12)
        self.btn_restore = QPushButton('↩  Вернуть значки на место', curious)
        self.btn_restore.setObjectName('SoftButton')
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.setToolTip('Мгновенно вернуть все значки, которые трогали котики')
        self.btn_restore.clicked.connect(self._restore_icons)
        rr.addWidget(self.btn_restore)
        self.restore_status = QLabel('', curious)
        self.restore_status.setObjectName('MutedLabel')
        self.restore_status.setWordWrap(True)
        rr.addWidget(self.restore_status, 1)
        qv.addLayout(rr)
        right.addWidget(curious)
        self.icons_card = curious
        # В Linux нет доступа к значкам рабочего стола — карточка не показывается.
        curious.setVisible(self._icons_supported)
        if not self._icons_supported:
            linux_card = self._card()
            lv = QVBoxLayout(linux_card)
            lv.setContentsMargins(20, 14, 20, 14)
            lv.setSpacing(4)
            lv.addWidget(self._label('Linux-версия', object_name='CardTitle', size=18.0,
                                     weight=QFont.Weight.Bold))
            lv.addWidget(self._label(
                'Котики не перетаскивают значки рабочего стола: в Linux это ненадёжно. '
                'Корм, удочка, лежанки, ТВ-кровати, музыка и настройки работают как обычно ♥',
                object_name='MutedLabel', size=12.2))
            lv.addWidget(self._label(
                'Новые сборки — на странице релизов GitHub: github.com/singularitypage/malyshata',
                object_name='TinyLabel', size=11.2))
            right.addWidget(linux_card)
        right.addStretch(1)

        columns.addLayout(left, 1)
        columns.addLayout(right, 1)
        root.addLayout(columns)

        # ---- коды разработчика
        developer = self._card()
        dv = QVBoxLayout(developer)
        dv.setContentsMargins(20, 12, 20, 12)
        dv.setSpacing(6)
        dv.addWidget(self._label('Код разработчика', object_name='CardTitle', size=18.0,
                                 weight=QFont.Weight.Bold))
        dv.addWidget(self._label('Секретные коды для тестирования игры. Введи код и нажми «Применить».',
                                 object_name='MutedLabel', size=12.4))
        code_row = QHBoxLayout()
        code_row.setSpacing(10)
        self.dev_code_edit = QLineEdit(developer)
        self.dev_code_edit.setObjectName('DeveloperCodeEdit')
        self.dev_code_edit.setPlaceholderText('Код разработчика…')
        self.dev_code_edit.setMaxLength(32)
        self.dev_code_edit.setClearButtonEnabled(True)
        self.dev_code_edit.returnPressed.connect(self._apply_dev_code)
        code_row.addWidget(self.dev_code_edit, 1)
        self.btn_dev_apply = QPushButton('Применить', developer)
        self.btn_dev_apply.setObjectName('SoftButton')
        self.btn_dev_apply.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dev_apply.clicked.connect(self._apply_dev_code)
        code_row.addWidget(self.btn_dev_apply)
        dv.addLayout(code_row)
        self.dev_status = QLabel('', developer)
        self.dev_status.setObjectName('MutedLabel')
        self.dev_status.setWordWrap(True)
        dv.addWidget(self.dev_status)
        self.btn_dev_cats = QPushButton('＋ Подселить 10 котиков', developer)
        self.btn_dev_cats.setObjectName('SoftButton')
        self.btn_dev_cats.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dev_cats.setToolTip('Добавляет 10 котиков. Нажми ещё раз, чтобы подселить ещё. '
                                     f'Обычный лимит в {MAX_CATS} котиков больше не действует.')
        self.btn_dev_cats.clicked.connect(self._spawn_dev_cats)
        self.btn_dev_cats.setVisible(bool(self._settings.get('dev_unlimited_cats', False)))
        dv.addWidget(self.btn_dev_cats, 0, Qt.AlignmentFlag.AlignLeft)
        root.addWidget(developer)

        # ---- нижняя строка
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        sign = QLabel('с любовью для Сашки и Тани · Artisha Studio', self)
        sign.setObjectName('TinyLabel')
        bottom.addWidget(sign)
        self.btn_changelog = QPushButton('История обновлений', self)
        self.btn_changelog.setObjectName('SoftButton')
        self.btn_changelog.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_changelog.setToolTip('Показать все версии Малышат — от первой до последней')
        self.btn_changelog.clicked.connect(self._open_changelog)
        bottom.addWidget(self.btn_changelog)
        bottom.addStretch(1)
        cancel = QPushButton('Отмена', self)
        cancel.setObjectName('GhostButton')
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton('Сохранить ♥', self)
        ok.setObjectName('PrimaryButton')
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        bottom.addWidget(cancel)
        bottom.addWidget(ok)
        root.addLayout(bottom)
        for box in self.findChildren(LozengeCheckBox):
            box.set_theme(self._theme)

    def _open_changelog(self) -> None:
        dlg = ChangelogDialog(self, self._theme)
        self._changelog_dialog = dlg
        dlg.exec()
        dlg.deleteLater()

    def _apply_dev_code(self) -> None:
        code = self.dev_code_edit.text().strip()
        if not code:
            self.dev_status.setText('Введи код разработчика.')
            return
        if self._developer_callback is None:
            self.dev_status.setText('Коды работают только в самом приложении.')
            return
        try:
            result = self._developer_callback(code)
        except Exception as exc:
            result = {'ok': False, 'message': f'Не удалось применить код: {exc}'}
        if isinstance(result, str):
            result = {'ok': True, 'message': result}
        if not isinstance(result, dict):
            result = {'ok': False, 'message': 'Не удалось применить код.'}
        ok = bool(result.get('ok', True))
        self.dev_status.setText(str(result.get('message') or ''))
        if ok:
            self.dev_code_edit.clear()
            if result.get('unlock_cats'):
                self._settings['dev_unlimited_cats'] = True
                self.btn_dev_cats.show()
                self.adjustSize()

    def _spawn_dev_cats(self) -> None:
        if self._spawn_cats_callback is None:
            self.dev_status.setText('Кнопка доступна только в приложении.')
            return
        try:
            new_count = int(self._spawn_cats_callback())
        except Exception as exc:
            self.dev_status.setText(f'Не удалось подселить котиков: {exc}')
            return
        slider = self.count_row.slider
        if new_count > slider.maximum():
            self.count_row._maximum = new_count
            slider.setMaximum(new_count)
            slider.setPageStep(max(1, (new_count - 1) // 6 or 1))
            self.count_row.end_label.setText(str(new_count))
        slider.setValue(new_count)
        self.dev_status.setText(
            f'Готово: теперь {_count_word(new_count)}. Нажми ещё раз, чтобы подселить ещё ♥')
        self.adjustSize()

    def _restore_icons(self) -> None:
        if self._restore_callback is None:
            self.restore_status.setText('Кнопка доступна в приложении')
            return
        try:
            n = int(self._restore_callback(False))
        except Exception:
            n = 0
        self.restore_status.setText('Готово: значки снова на своих местах ♥' if n
                                    else 'Все значки уже на своих местах ♥')

    def _clear_items(self) -> None:
        if self._items_callback is None:
            self.items_status.setText('Кнопка доступна в приложении')
            return
        try:
            removed, refund = self._items_callback(False)
        except Exception:
            self.items_status.setText('Не удалось убрать предметы')
            return
        if removed:
            text = f'Убрано предметов: {removed}'
            if refund:
                text += f' · вернулось {refund} малышариков ♥'
            self.items_status.setText(text + ' ♥')
        else:
            self.items_status.setText('На столе пока нет предметов ♥')

    def result_values(self) -> dict:
        return {
            'cursor_chase': self.chk_chase.isChecked(),
            'auto_cards': self.chk_cards.isChecked(),
            'cat_count': self.count_row.value(),
            'autostart': self.chk_autostart.isChecked(),
            'icon_curiosity': self.curiosity_row.value(),
            'icon_mischief': self.mischief_row.value(),
            'sounds_on': self.chk_sounds.isChecked(),
            'music_on': self.chk_music.isChecked(),
            'meow_volume': self.meow_volume_row.value(),
            'step_volume': self.step_volume_row.value(),
            'music_volume': self.music_volume_row.value(),
            'icon_stealing': self.chk_steal.isChecked() and self._icons_supported,
            'pixel_filter': self.chk_pixel.isChecked(),
            'power_saving': self.chk_power.isChecked(),
            'ui_theme': 'classic',
            'night_schedule': self.chk_night.isChecked(),
            'fishing_spares_sleeping': self.chk_rod_sleep.isChecked(),
        }


LIGHT_STYLE = """
QDialog { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fdf3ec, stop:0.5 #f9edf2, stop:1 #efe9fa); color: #4b3346; }
QLabel { color: #4b3346; background: transparent; }
QLabel#Title { color: #493045; font-size: 30px; font-weight: 700; }
QLabel#MutedLabel { color: #8e7688; }
QLabel#TinyLabel { color: #ad91a1; font-size: 12px; }
QLabel#HeroSub { color: #8e6d83; font-size: 13.5px; }
QLabel#VersionPill { color: #866078; background-color: rgba(255,250,245,220); border: 1.2px solid #ecd2dc; border-radius: 13px; padding: 5px 12px; font-size: 12px; }
QLabel#ValueBadge { color: #71475d; background-color: #fff0f4; border: 1.3px solid #f0c8d5; border-radius: 13px; padding: 2px 12px; font-size: 13px; font-weight: 600; }
QLabel#RowTitle { color: #54354a; }
QLabel#CardTitle { color: #4a3246; }
QFrame#Hero { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fff0e1, stop:0.55 #ffe3e9, stop:1 #f0e7fb); border: 1.3px solid #edcbd7; border-radius: 24px; }
QFrame#Card { background-color: rgba(255,252,248,238); border: 1.2px solid #ead7e2; border-radius: 20px; }
QPushButton { font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; padding: 9px 18px; border-radius: 14px; }
QPushButton#PrimaryButton { background-color: #ff8fa9; color: #fffdf9; border: 1.5px solid #e27794; padding: 10px 26px; }
QPushButton#PrimaryButton:hover { background-color: #ff9fb6; }
QPushButton#PrimaryButton:pressed { background-color: #ef7c99; }
QPushButton#SoftButton { background-color: rgba(255,243,241,235); color: #6e4a60; border: 1.4px solid #e3c2ce; }
QPushButton#SoftButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#GhostButton { background-color: transparent; color: #866579; border: 1.5px solid transparent; }
QPushButton#GhostButton:hover { background-color: rgba(255,240,240,180); border-color: #f0d2dc; }
QPushButton#ChoiceButton { padding: 8px 10px; font-size: 13px; font-weight: 600; border-radius: 12px; background-color: #fff3f1; color: #6e4a60; border: 1.3px solid #e3c2ce; }
QPushButton#ChoiceButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#ChoiceButton:checked { background-color: #ff8fa9; color: #fffdf9; border-color: #e27794; }
QLineEdit#DeveloperCodeEdit { background-color: rgba(255,250,243,240); border: 1.4px solid #e3cbd4; border-radius: 12px; padding: 8px 12px; color: #5a3a50; font-size: 15px; selection-background-color: #ffb9c8; }
QLineEdit#DeveloperCodeEdit:focus { border-color: #e79ab4; background-color: #fffdf8; }
QSlider#RomanticSlider::groove:horizontal { height: 9px; border-radius: 4.5px; background-color: #f0dfe8; }
QSlider#RomanticSlider::sub-page:horizontal { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffb9c8, stop:1 #f18fa9); border-radius: 4.5px; }
QSlider#RomanticSlider::add-page:horizontal { background-color: #f2e2ea; border-radius: 4.5px; }
QSlider#RomanticSlider::handle:horizontal { width: 22px; height: 22px; margin: -8.5px 0; border-radius: 11px; border: 2.2px solid #e9809c; background-color: #fffdf9; }
QSlider#RomanticSlider::handle:horizontal:hover { border-color: #df6388; background-color: #fff3f7; }
QSlider#RomanticSlider::handle:horizontal:pressed { background-color: #ffe5ee; }
"""

DARK_STYLE = """
QDialog { background: transparent; color: #eaf0ff; }
QLabel { color: #e6edff; background: transparent; }
QLabel#Title { color: #ffffff; font-size: 30px; font-weight: 700; }
QLabel#MutedLabel { color: #9fb0d0; }
QLabel#TinyLabel { color: #8090b3; font-size: 12px; }
QLabel#HeroSub { color: #a9b8d9; font-size: 13.5px; }
QLabel#VersionPill { color: #bcd0ff; background-color: rgba(34, 49, 84, 190); border: 1.2px solid rgba(130,160,235,80); border-radius: 13px; padding: 5px 12px; font-size: 12px; }
QLabel#ValueBadge { color: #dbe8ff; background-color: rgba(58, 92, 160, 140); border: 1.3px solid rgba(120,158,236,120); border-radius: 13px; padding: 2px 12px; font-size: 13px; font-weight: 600; }
QLabel#RowTitle { color: #eef3ff; }
QLabel#CardTitle { color: #f5f8ff; }
QFrame#Hero { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #263657, stop:0.55 #1d2b4b, stop:1 #2b2447); border: 1.3px solid rgba(120,150,235,90); border-radius: 24px; }
QFrame#Card { background-color: rgba(18, 26, 48, 205); border: 1.2px solid rgba(100,130,205,70); border-radius: 20px; }
QPushButton { font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; padding: 9px 18px; border-radius: 14px; }
QPushButton#PrimaryButton { background-color: #4f8cff; color: #ffffff; border: 1.5px solid #74a6ff; padding: 10px 26px; }
QPushButton#PrimaryButton:hover { background-color: #69a1ff; }
QPushButton#PrimaryButton:pressed { background-color: #3f7bec; }
QPushButton#SoftButton { background-color: rgba(62, 88, 148, 150); color: #e3ecff; border: 1.3px solid rgba(120,155,230,120); }
QPushButton#SoftButton:hover { background-color: rgba(84, 118, 190, 170); border-color: rgba(150,186,255,150); }
QPushButton#GhostButton { background-color: transparent; color: #b6c6e6; border: 1.5px solid transparent; }
QPushButton#GhostButton:hover { background-color: rgba(80,110,175,100); border-color: rgba(120,155,230,90); }
QPushButton#ChoiceButton { padding: 8px 10px; font-size: 13px; font-weight: 600; border-radius: 12px; background-color: rgba(24, 35, 61, 210); color: #c3d2ee; border: 1.2px solid rgba(90, 115, 172, 130); }
QPushButton#ChoiceButton:hover { background-color: rgba(36, 52, 86, 230); border-color: rgba(130,165,240,140); }
QPushButton#ChoiceButton:checked { background-color: #4f8cff; color: #ffffff; border-color: #8ab4ff; }
QLineEdit#DeveloperCodeEdit { background-color: rgba(12, 19, 36, 220); border: 1.3px solid rgba(90,115,172,160); border-radius: 12px; padding: 8px 12px; color: #e8efff; font-size: 15px; selection-background-color: #4f8cff; }
QLineEdit#DeveloperCodeEdit:focus { border-color: #7aa8ff; background-color: rgba(15, 23, 43, 235); }
QSlider#RomanticSlider::groove:horizontal { height: 9px; border-radius: 4.5px; background-color: rgba(52, 70, 110, 190); }
QSlider#RomanticSlider::sub-page:horizontal { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4f8cff, stop:1 #59a0ff); border-radius: 4.5px; }
QSlider#RomanticSlider::add-page:horizontal { background-color: rgba(45, 60, 95, 180); border-radius: 4.5px; }
QSlider#RomanticSlider::handle:horizontal { width: 22px; height: 22px; margin: -8.5px 0; border-radius: 11px; border: 2.2px solid #5c9bff; background-color: #f4f8ff; }
QSlider#RomanticSlider::handle:horizontal:hover { border-color: #8ab8ff; background-color: #ffffff; }
QSlider#RomanticSlider::handle:horizontal:pressed { background-color: #dfeaff; }
"""


def stylesheet_for_theme(theme: str) -> str:
    """CSS для светлой классики 1.16 и тёмного экспериментального стекла."""
    return localize_stylesheet(DARK_STYLE if normalize_ui_theme(theme) == "experimental" else LIGHT_STYLE)


STYLE = LIGHT_STYLE
