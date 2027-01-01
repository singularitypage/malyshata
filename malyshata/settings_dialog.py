from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTime, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QIcon, QPainter, QPainterPath,
                           QPen, QPixmap)
from PySide6.QtWidgets import (QAbstractSpinBox, QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QStackedWidget, QTimeEdit,
                               QVBoxLayout, QWidget)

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
    """Ползунок громкости: название, процент и шкала."""

    def __init__(self, title: str, value: int, tooltip: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        title_label = QLabel(title, self)
        title_label.setObjectName('RowTitle')
        title_label.setFont(font(14.0, QFont.Weight.DemiBold))
        head.addWidget(title_label)
        head.addStretch(1)
        self.badge = QLabel(self)
        self.badge.setObjectName('VolumeBadge')
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFont(font(12.0, QFont.Weight.DemiBold))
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
        self.setMinimumSize(940, 620)
        self.setFont(font(14))
        self._theme = normalize_ui_theme(self._settings.get('ui_theme', DEFAULT_UI_THEME))
        self._glass = self._theme == 'experimental'
        if self._glass:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(stylesheet_for_theme(self._theme))
        self._build()
        self._set_initial_size()

    def _set_initial_size(self) -> None:
        """Удобный стартовый размер с запасом под любой экран."""
        width, height = 1140, 840
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            width = min(width, max(self.minimumWidth(), avail.width() - 60))
            height = min(height, max(self.minimumHeight(), avail.height() - 110))
        self.resize(width, height)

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

    def _section_card(self, title: str, subtitle: str | None = None):
        # Карточка раздела с ровными отступами и заголовком.
        card = self._card()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(10)
        lay.addWidget(self._label(title, object_name='CardTitle', size=18.0, weight=QFont.Weight.Bold))
        if subtitle:
            lay.addWidget(self._label(subtitle, object_name='MutedLabel', size=12.6))
        return card, lay

    def _divider(self, parent=None) -> QFrame:
        line = QFrame(parent or self)
        line.setObjectName('CardDivider')
        line.setFixedHeight(1)
        return line

    def _time_edit(self, parent, minutes: int) -> QTimeEdit:
        edit = QTimeEdit(parent)
        edit.setObjectName('TimeEdit')
        edit.setDisplayFormat('HH:mm')
        edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        minutes = max(0, min(1439, int(minutes)))
        edit.setTime(QTime(minutes // 60, minutes % 60))
        edit.setFixedWidth(88)
        edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        edit.setFont(font(15.0, QFont.Weight.DemiBold))
        edit.setCursor(Qt.CursorShape.PointingHandCursor)
        edit.setToolTip('Время по Москве')
        return edit

    @staticmethod
    def _time_minutes(value: QTime) -> int:
        return (value.hour() % 24) * 60 + value.minute()

    def _sync_sleep_time_edits(self, enabled: bool) -> None:
        if not hasattr(self, 'sleep_start_edit'):
            return
        self.sleep_start_edit.setEnabled(bool(enabled))
        self.sleep_end_edit.setEnabled(bool(enabled))

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(14)

        # ---- боковое меню
        sidebar = QFrame(self)
        sidebar.setObjectName('SettingsSidebar')
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 22, 18, 16)
        side.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        icon_label = QLabel(sidebar)
        icon_label.setFixedSize(58, 58)
        icon_label.setPixmap(QPixmap(str(asset_path('app_icon.png'))).scaled(
            58, 58, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand_row.addWidget(icon_label)
        brand_titles = QVBoxLayout()
        brand_titles.setSpacing(0)
        brand = QLabel('Малышата', sidebar)
        brand.setObjectName('BrandTitle')
        brand.setFont(font(21.0, QFont.Weight.Bold))
        brand_titles.addWidget(brand)
        brand_sub = QLabel('настройки уюта', sidebar)
        brand_sub.setObjectName('BrandSub')
        brand_sub.setFont(font(12.0))
        brand_titles.addWidget(brand_sub)
        brand_row.addLayout(brand_titles, 1)
        side.addLayout(brand_row)
        version = QLabel(f'версия {__version__}', sidebar)
        version.setObjectName('VersionPill')
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(version, 0, Qt.AlignmentFlag.AlignLeft)
        side.addSpacing(14)

        nav_caption = QLabel('РАЗДЕЛЫ', sidebar)
        nav_caption.setObjectName('SidebarNote')
        nav_caption.setFont(font(10.5, QFont.Weight.DemiBold))
        side.addWidget(nav_caption)
        side.addSpacing(2)

        self._page_meta = [
            ('Котики', 'Компания, расписание сна, характер и забота', 'Кошачья компания, сон, характер и забота'),
            ('Звук', 'Громкость каждого звука и музыка', 'Мяуканье, урчание, лапки и музыка'),
            ('Графика', 'Оформление, плавность и нагрузка', 'Пиксельный фильтр и режим экономии'),
            ('Значки', 'Шалости с ярлыками на рабочем столе', 'Любопытство, озорство и возврат ярлыков'),
            ('Ещё', 'Система, предметы и разработка', 'Запуск, предметы на столе и код разработчика'),
        ]
        self.nav_buttons: list[QPushButton] = []
        for index, (label, tip, _subtitle) in enumerate(self._page_meta):
            button = QPushButton(label, sidebar)
            button.setObjectName('NavButton')
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(tip)
            button.setFixedHeight(44)
            button.clicked.connect(lambda checked=False, i=index: self._show_page(i))
            side.addWidget(button)
            self.nav_buttons.append(button)
        side.addStretch(1)

        quote = QLabel('Пусть малышам будет тепло ♥', sidebar)
        quote.setObjectName('SidebarQuote')
        quote.setFont(font(11.6))
        quote.setAlignment(Qt.AlignmentFlag.AlignCenter)
        quote.setWordWrap(True)
        side.addWidget(quote)
        self.btn_changelog = QPushButton('История обновлений', sidebar)
        self.btn_changelog.setObjectName('SoftButton')
        self.btn_changelog.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_changelog.setToolTip('Показать все версии Малышат — от первой до последней')
        self.btn_changelog.clicked.connect(self._open_changelog)
        side.addWidget(self.btn_changelog)
        sign = QLabel('с любовью для Сашки и Тани\nArtisha Studio', sidebar)
        sign.setObjectName('TinyLabel')
        sign.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sign.setWordWrap(True)
        side.addWidget(sign)

        # ---- правая часть: заголовок страницы, содержимое и кнопки
        main = QFrame(self)
        main.setObjectName('SettingsMain')
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(26, 22, 26, 18)
        main_layout.setSpacing(8)

        kicker = QLabel('НАСТРОЙКИ МАЛЫШАТ', main)
        kicker.setObjectName('PageKicker')
        kicker_font = font(10.5, QFont.Weight.DemiBold)
        kicker_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        kicker.setFont(kicker_font)
        main_layout.addWidget(kicker)
        self.page_title = QLabel('Котики', main)
        self.page_title.setObjectName('PageTitle')
        self.page_title.setFont(font(29.0, QFont.Weight.Bold))
        main_layout.addWidget(self.page_title)
        self.page_subtitle = QLabel('', main)
        self.page_subtitle.setObjectName('PageSubtitle')
        self.page_subtitle.setFont(font(13.2))
        self.page_subtitle.setWordWrap(True)
        main_layout.addWidget(self.page_subtitle)
        main_layout.addSpacing(4)

        self.stack = QStackedWidget(main)
        self.stack.setObjectName('SettingsStack')
        main_layout.addWidget(self.stack, 1)

        def make_page(*cards) -> QWidget:
            page = QWidget()
            page.setObjectName('SettingsPage')
            lay = QVBoxLayout(page)
            lay.setContentsMargins(2, 4, 8, 6)
            lay.setSpacing(16)
            for card in cards:
                lay.addWidget(card)
            lay.addStretch(1)
            return page

        # ================= Котики =================
        company, cv = self._section_card(
            'Кошачья компания',
            'Семь окрасов, десять имён: ' + ' · '.join(style.name for style in ALL_STYLES))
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

        sleep_card, slv = self._section_card(
            'Расписание сна',
            'Котики спят в выбранное время, а в остальное — гуляют и отдыхают.')
        slv.setSpacing(8)
        self.chk_night = LozengeCheckBox('Спать по расписанию', sleep_card)
        self.chk_night.setChecked(bool(self._settings.get('night_schedule', True)))
        self.chk_night.setToolTip('В выбранное время котики надолго засыпают: на лежанке, в ТВ-кровати '
                                  'или рядышком друг с другом. Выключено — спят только иногда и недолго')
        slv.addWidget(self.chk_night)
        time_row = QHBoxLayout()
        time_row.setSpacing(8)
        time_row.addWidget(self._label('Спать с', object_name='MutedLabel', size=13.2, wrap=False))
        self.sleep_start_edit = self._time_edit(sleep_card, int(self._settings.get('sleep_start', 60)))
        time_row.addWidget(self.sleep_start_edit)
        time_row.addWidget(self._label('до', object_name='MutedLabel', size=13.2, wrap=False))
        self.sleep_end_edit = self._time_edit(sleep_card, int(self._settings.get('sleep_end', 540)))
        time_row.addWidget(self.sleep_end_edit)
        time_row.addWidget(self._label('(МСК)', object_name='MutedLabel', size=13.2, wrap=False))
        time_row.addStretch(1)
        slv.addLayout(time_row)
        self.chk_night.toggled.connect(self._sync_sleep_time_edits)
        self._sync_sleep_time_edits(self.chk_night.isChecked())
        slv.addWidget(self._label(
            'Время по Москве. Если начало позже конца, котики спят через полночь — например, '
            'с 23:30 до 08:00. Одинаковое время — расписание выключено.',
            object_name='MutedLabel', size=12.0))

        character, chv = self._section_card(
            'Характер и забота',
            'Привычки и любимые занятия котиков. Их можно менять в любой момент.')
        chv.setSpacing(8)
        self.chk_chase = LozengeCheckBox('Иногда бегать за курсором', character)
        self.chk_chase.setChecked(bool(self._settings.get('cursor_chase', True)))
        self.chk_chase.setToolTip('Если двигать мышкой, один из котиков иногда начинает охоту')
        chv.addWidget(self.chk_chase)
        self.chk_cards = LozengeCheckBox('Котик сам приносит фото из галереи', character)
        self.chk_cards.setChecked(bool(self._settings.get('auto_cards', True)))
        self.chk_cards.setToolTip('Иногда котик сам вытягивает открытку с тёплыми словами и фото. Выключено — только по кнопке «Сюрприз»')
        chv.addWidget(self.chk_cards)
        self.chk_rod_sleep = LozengeCheckBox('Удочка не будит спящих котиков', character)
        self.chk_rod_sleep.setChecked(bool(self._settings.get('fishing_spares_sleeping', True)))
        self.chk_rod_sleep.setToolTip('Если включено, соня на лежанке или в ТВ-кровати не проснётся от удочки и присоединится к игре, когда выспится. Выключено — рыбка будит всех')
        chv.addWidget(self.chk_rod_sleep)

        # ================= Звук =================
        sound, sv = self._section_card(
            'Звуки и музыка',
            'Мяуканье, урчание, лапки и фоновая музыка. 100% — обычная громкость, 200% — вдвое громче.')
        toggles = QGridLayout()
        toggles.setHorizontalSpacing(18)
        toggles.setVerticalSpacing(6)
        self.chk_sounds = LozengeCheckBox('Звуки малышат', sound)
        self.chk_sounds.setChecked(bool(self._settings.get('sounds_on', True)))
        self.chk_sounds.setToolTip('Звуки малышат: урчание, мяу и мягкое топанье лапками. '
                                   'Громкость каждого звука — ниже, в этой же карточке')
        toggles.addWidget(self.chk_sounds, 0, 0)
        self.chk_music = LozengeCheckBox('Музыка', sound)
        self.chk_music.setChecked(bool(self._settings.get('music_on', False)))
        self.chk_music.setToolTip('Включить или выключить фоновую музыку. Громкость — ползунком «Музыка» ниже')
        toggles.addWidget(self.chk_music, 0, 1)
        toggles.setColumnStretch(0, 1)
        toggles.setColumnStretch(1, 1)
        sv.addLayout(toggles)
        sv.addWidget(self._divider(sound))

        volume_grid = QGridLayout()
        volume_grid.setHorizontalSpacing(30)
        volume_grid.setVerticalSpacing(18)
        self.meow_volume_row = VolumeCell(
            'Мяуканье', int(self._settings.get('meow_volume', 100)),
            'Громкость мяуканья: 100% — как сейчас, 200% — вдвое громче', sound)
        self.purr_volume_row = VolumeCell(
            'Урчание', int(self._settings.get('purr_volume', 100)),
            'Громкость урчания: 100% — как сейчас, 200% — вдвое громче', sound)
        self.step_volume_row = VolumeCell(
            'Лапки', int(self._settings.get('step_volume', 100)),
            'Громкость шагов лапок: 100% — как сейчас, 200% — вдвое громче', sound)
        self.music_volume_row = VolumeCell(
            'Музыка', int(self._settings.get('music_volume', 100)),
            'Громкость основной музыки: 100% — как сейчас, 200% — максимум', sound)
        for cell, row, col in (
                (self.meow_volume_row, 0, 0), (self.purr_volume_row, 0, 1),
                (self.step_volume_row, 1, 0), (self.music_volume_row, 1, 1)):
            volume_grid.addWidget(cell, row, col)
        volume_grid.setColumnStretch(0, 1)
        volume_grid.setColumnStretch(1, 1)
        sv.addLayout(volume_grid)
        sv.addWidget(self._label('Каждый звук настраивается отдельно: можно сделать музыку тихой, '
                                 'а мяуканье и урчание — громкими ♥',
                                 object_name='MutedLabel', size=11.8))

        # ================= Графика =================
        graphics, gv = self._section_card(
            'Графика и оптимизация',
            'Пиксельный ретро-фильтр и режим экономии для слабых компьютеров и ноутбуков.')
        gv.setSpacing(8)
        self.chk_pixel = LozengeCheckBox('Пиксельный ретро-фильтр', graphics)
        self.chk_pixel.setChecked(bool(self._settings.get('pixel_filter', False)))
        self.chk_pixel.setToolTip('Крупные пиксели вместо плавных линий. Кадры готовятся один раз и кэшируются')
        gv.addWidget(self.chk_pixel)
        self.chk_power = LozengeCheckBox('Режим экономии', graphics)
        self.chk_power.setChecked(bool(self._settings.get('power_saving', False)))
        self.chk_power.setToolTip('Реже обновляет картинку и отключает искры — меньше нагрузки на слабый компьютер')
        gv.addWidget(self.chk_power)
        gv.addWidget(self._label('Если выключить — максимальная плавность и все эффекты. '
                                 'Режим экономии реже обновляет картинку и отключает искры.',
                                 object_name='MutedLabel', size=12.0))

        # ================= Значки =================
        curious, qv = self._section_card(
            'Значки рабочего стола',
            'Котики могут привязывать верёвочку к ярлыку и утаскивать его по столу. '
            'Заметила шалость — кликни по котику или украденному значку: он вернёт его на место.')
        qv.setSpacing(8)
        self.chk_steal = LozengeCheckBox('Котики могут воровать значки за верёвку', curious)
        self.chk_steal.setChecked(bool(self._settings.get('icon_stealing', True)))
        self.chk_steal.setToolTip('Котики привязывают верёвку к ярлыку и перетаскивают его по столу. Кликни по котику или украденному значку — вернёт его на место')
        qv.addWidget(self.chk_steal)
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
        qv.addWidget(self._divider(curious))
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
        self.icons_card = curious
        curious.setVisible(self._icons_supported)

        # ================= Ещё =================
        startup, stv = self._section_card(
            'Запуск',
            'Малышата могут запускаться автоматически при входе в систему.')
        if IS_WINDOWS:
            autostart_label = 'Запускать Малышат вместе с Windows'
            autostart_tip = 'Добавляет приложение в автозагрузку текущего пользователя'
        else:
            autostart_label = 'Запускать Малышат при входе в систему'
            autostart_tip = 'Создаёт ярлык автозапуска в ~/.config/autostart'
        self.chk_autostart = LozengeCheckBox(autostart_label, startup)
        self.chk_autostart.setChecked(bool(self._settings.get('autostart', False)))
        self.chk_autostart.setToolTip(autostart_tip)
        stv.addWidget(self.chk_autostart)

        things, tv = self._section_card(
            'Предметы на столе',
            'Миски, лежанки и ТВ-кровати можно перетаскивать, а ПКМ по предмету — убрать. '
            'Кнопка ниже убирает всё сразу; за ТВ-кровати малышарики вернутся.')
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

        linux_card = None
        if not self._icons_supported:
            linux_card, lv = self._section_card(
                'Linux-версия',
                'Котики не перетаскивают значки рабочего стола: в Linux это ненадёжно. '
                'Корм, удочка, лежанки, ТВ-кровати, музыка и настройки работают как обычно ♥')
            lv.addWidget(self._label(
                'Новые сборки — на странице релизов GitHub: github.com/singularitypage/malyshata',
                object_name='TinyLabel', size=11.2))

        developer, dv = self._section_card(
            'Код разработчика',
            'Секретные коды для тестирования игры. Введи код и нажми «Применить».')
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

        pages = [make_page(company, sleep_card, character), make_page(sound), make_page(graphics),
                 make_page(curious)]
        more_cards = [startup, things]
        if linux_card is not None:
            more_cards.append(linux_card)
        more_cards.append(developer)
        pages.append(make_page(*more_cards))

        for page in pages:
            scroll = QScrollArea(main)
            scroll.setObjectName('SettingsScroll')
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            scroll.setWidget(page)
            self.stack.addWidget(scroll)

        self._page_enabled = [True] * len(pages)
        if not self._icons_supported:
            self.nav_buttons[3].setVisible(False)
            self.stack.widget(3).setVisible(False)
            self._page_enabled[3] = False

        footer_line = self._divider(main)
        main_layout.addWidget(footer_line)
        footer = QHBoxLayout()
        footer.setSpacing(10)
        note = QLabel('Изменения применятся после «Сохранить»', main)
        note.setObjectName('FooterNote')
        note.setFont(font(11.8))
        footer.addWidget(note)
        footer.addStretch(1)
        cancel = QPushButton('Отмена', main)
        cancel.setObjectName('GhostButton')
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton('Сохранить ♥', main)
        ok.setObjectName('PrimaryButton')
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        footer.addWidget(cancel)
        footer.addWidget(ok)
        main_layout.addLayout(footer)

        root.addWidget(sidebar)
        root.addWidget(main, 1)
        for box in self.findChildren(LozengeCheckBox):
            box.set_theme(self._theme)
        self._show_page(0)

    def _show_page(self, index: int) -> None:
        # Переключить раздел настроек и обновить заголовок.
        if not hasattr(self, '_page_enabled') or index < 0 or index >= len(self._page_enabled):
            return
        if not self._page_enabled[index]:
            return
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)
        self.stack.setCurrentIndex(index)
        label, _tip, subtitle = self._page_meta[index]
        self.page_title.setText(label)
        self.page_subtitle.setText(subtitle)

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
            'purr_volume': self.purr_volume_row.value(),
            'step_volume': self.step_volume_row.value(),
            'music_volume': self.music_volume_row.value(),
            'icon_stealing': self.chk_steal.isChecked() and self._icons_supported,
            'pixel_filter': self.chk_pixel.isChecked(),
            'power_saving': self.chk_power.isChecked(),
            'ui_theme': 'classic',
            'night_schedule': self.chk_night.isChecked(),
            'sleep_start': self._time_minutes(self.sleep_start_edit.time()),
            'sleep_end': self._time_minutes(self.sleep_end_edit.time()),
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
QLabel#VolumeBadge { color: #71475d; background-color: #fff0f4; border: 1.2px solid #f0c8d5; border-radius: 10px; padding: 1px 8px; font-size: 12px; font-weight: 600; }
QLabel#RowTitle { color: #54354a; }
QLabel#CardTitle { color: #4a3246; }
QLabel#BrandTitle { color: #4a3145; }
QLabel#BrandSub { color: #9a7a8d; }
QLabel#SidebarNote { color: #b392a6; }
QLabel#SidebarQuote { color: #9a758a; }
QLabel#PageKicker { color: #b891a7; }
QLabel#PageTitle { color: #493045; }
QLabel#PageSubtitle { color: #8e7688; }
QLabel#FooterNote { color: #a38899; }
QFrame#Hero { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fff0e1, stop:0.55 #ffe3e9, stop:1 #f0e7fb); border: 1.3px solid #edcbd7; border-radius: 24px; }
QFrame#Card { background-color: rgba(255,252,248,238); border: 1.2px solid #ead7e2; border-radius: 20px; }
QFrame#CardDivider { background-color: #efdfe7; border: none; min-height: 1px; max-height: 1px; }
QFrame#SettingsSidebar { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fff3e4, stop:0.55 #ffe8ee, stop:1 #f7e8fa); border: 1.3px solid #edcbd7; border-radius: 24px; }
QFrame#SettingsMain { background-color: rgba(255,252,249,178); border: 1.2px solid rgba(234,215,226,195); border-radius: 24px; }
QStackedWidget#SettingsStack { background: transparent; }
QScrollArea#SettingsScroll { background: transparent; border: none; }
QScrollArea#SettingsScroll > QWidget > QWidget { background: transparent; }
QWidget#SettingsPage { background: transparent; }
QPushButton { font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; padding: 9px 18px; border-radius: 14px; }
QPushButton#PrimaryButton { background-color: #ff8fa9; color: #fffdf9; border: 1.5px solid #e27794; padding: 10px 26px; }
QPushButton#PrimaryButton:hover { background-color: #ff9fb6; }
QPushButton#PrimaryButton:pressed { background-color: #ef7c99; }
QPushButton#SoftButton { background-color: rgba(255,243,241,235); color: #6e4a60; border: 1.4px solid #e3c2ce; }
QPushButton#SoftButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#GhostButton { background-color: transparent; color: #866579; border: 1.5px solid transparent; }
QPushButton#GhostButton:hover { background-color: rgba(255,240,240,180); border-color: #f0d2dc; }
QPushButton#NavButton { background-color: transparent; color: #77576b; border: 1.4px solid transparent; border-radius: 14px; padding: 10px 15px; text-align: left; font-size: 14px; font-weight: 600; }
QPushButton#NavButton:hover { background-color: rgba(255,255,255,140); border-color: rgba(238,199,214,175); }
QPushButton#NavButton:checked { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffd7e2, stop:1 #f9b7c9); color: #843250; border-color: #e99ab2; }
QPushButton#NavButton:checked:hover { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffe0e9, stop:1 #fcc3d2); color: #843250; border-color: #e99ab2; }
QPushButton#ChoiceButton { padding: 8px 10px; font-size: 13px; font-weight: 600; border-radius: 12px; background-color: #fff3f1; color: #6e4a60; border: 1.3px solid #e3c2ce; }
QPushButton#ChoiceButton:hover { background-color: #ffe8e8; border-color: #e5aebf; }
QPushButton#ChoiceButton:checked { background-color: #ff8fa9; color: #fffdf9; border-color: #e27794; }
QLineEdit#DeveloperCodeEdit { background-color: rgba(255,250,243,240); border: 1.4px solid #e3cbd4; border-radius: 12px; padding: 8px 12px; color: #5a3a50; font-size: 15px; selection-background-color: #ffb9c8; }
QLineEdit#DeveloperCodeEdit:focus { border-color: #e79ab4; background-color: #fffdf8; }
QTimeEdit#TimeEdit { background-color: rgba(255,250,243,240); border: 1.4px solid #e3cbd4; border-radius: 12px; padding: 7px 10px; color: #5a3a50; font-size: 16px; selection-background-color: #ffb9c8; }
QTimeEdit#TimeEdit:focus { border-color: #e79ab4; background-color: #fffdf8; }
QTimeEdit#TimeEdit:disabled { color: #c2aab6; background-color: rgba(246,238,240,180); border-color: #eadfe4; }
QSlider#RomanticSlider::groove:horizontal { height: 9px; border-radius: 4.5px; background-color: #f0dfe8; }
QSlider#RomanticSlider::sub-page:horizontal { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffb9c8, stop:1 #f18fa9); border-radius: 4.5px; }
QSlider#RomanticSlider::add-page:horizontal { background-color: #f2e2ea; border-radius: 4.5px; }
QSlider#RomanticSlider::handle:horizontal { width: 22px; height: 22px; margin: -8.5px 0; border-radius: 11px; border: 2.2px solid #e9809c; background-color: #fff0f5; }
QSlider#RomanticSlider::handle:horizontal:hover { border-color: #df6388; background-color: #ffe4ee; }
QSlider#RomanticSlider::handle:horizontal:pressed { background-color: #ffd8e5; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 0; }
QScrollBar::handle:vertical { background-color: #e7c7d4; border-radius: 4px; min-height: 32px; margin: 0 2px; }
QScrollBar::handle:vertical:hover { background-color: #dfb0c2; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; background: transparent; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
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
QLabel#VolumeBadge { color: #dbe8ff; background-color: rgba(58, 92, 160, 140); border: 1.2px solid rgba(120,158,236,120); border-radius: 10px; padding: 1px 8px; font-size: 12px; font-weight: 600; }
QLabel#RowTitle { color: #eef3ff; }
QLabel#CardTitle { color: #f5f8ff; }
QLabel#BrandTitle { color: #ffffff; }
QLabel#BrandSub { color: #a9b8d9; }
QLabel#SidebarNote { color: #8496bd; }
QLabel#SidebarQuote { color: #aab9db; }
QLabel#PageKicker { color: #8496bd; }
QLabel#PageTitle { color: #ffffff; }
QLabel#PageSubtitle { color: #9fb0d0; }
QLabel#FooterNote { color: #8496bd; }
QFrame#Hero { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #263657, stop:0.55 #1d2b4b, stop:1 #2b2447); border: 1.3px solid rgba(120,150,235,90); border-radius: 24px; }
QFrame#Card { background-color: rgba(18, 26, 48, 205); border: 1.2px solid rgba(100,130,205,70); border-radius: 20px; }
QFrame#CardDivider { background-color: rgba(100,130,205,70); border: none; min-height: 1px; max-height: 1px; }
QFrame#SettingsSidebar { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #263657, stop:0.55 #1d2b4b, stop:1 #2b2447); border: 1.3px solid rgba(120,150,235,90); border-radius: 24px; }
QFrame#SettingsMain { background-color: rgba(15,22,43,180); border: 1.2px solid rgba(100,130,205,70); border-radius: 24px; }
QStackedWidget#SettingsStack { background: transparent; }
QScrollArea#SettingsScroll { background: transparent; border: none; }
QScrollArea#SettingsScroll > QWidget > QWidget { background: transparent; }
QWidget#SettingsPage { background: transparent; }
QPushButton { font-family: 'Segoe UI'; font-size: 14px; font-weight: 600; padding: 9px 18px; border-radius: 14px; }
QPushButton#PrimaryButton { background-color: #4f8cff; color: #ffffff; border: 1.5px solid #74a6ff; padding: 10px 26px; }
QPushButton#PrimaryButton:hover { background-color: #69a1ff; }
QPushButton#PrimaryButton:pressed { background-color: #3f7bec; }
QPushButton#SoftButton { background-color: rgba(62, 88, 148, 150); color: #e3ecff; border: 1.3px solid rgba(120,155,230,120); }
QPushButton#SoftButton:hover { background-color: rgba(84, 118, 190, 170); border-color: rgba(150,186,255,150); }
QPushButton#GhostButton { background-color: transparent; color: #b6c6e6; border: 1.5px solid transparent; }
QPushButton#GhostButton:hover { background-color: rgba(80,110,175,100); border-color: rgba(120,155,230,90); }
QPushButton#NavButton { background-color: transparent; color: #c3d2ee; border: 1.4px solid transparent; border-radius: 14px; padding: 10px 15px; text-align: left; font-size: 14px; font-weight: 600; }
QPushButton#NavButton:hover { background-color: rgba(80,110,175,95); border-color: rgba(120,155,230,95); }
QPushButton#NavButton:checked { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4f8cff, stop:1 #6aa4ff); color: #ffffff; border-color: #8ab4ff; }
QPushButton#NavButton:checked:hover { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5c98ff, stop:1 #7eb4ff); color: #ffffff; border-color: #8ab4ff; }
QPushButton#ChoiceButton { padding: 8px 10px; font-size: 13px; font-weight: 600; border-radius: 12px; background-color: rgba(24, 35, 61, 210); color: #c3d2ee; border: 1.2px solid rgba(90, 115, 172, 130); }
QPushButton#ChoiceButton:hover { background-color: rgba(36, 52, 86, 230); border-color: rgba(130,165,240,140); }
QPushButton#ChoiceButton:checked { background-color: #4f8cff; color: #ffffff; border-color: #8ab4ff; }
QLineEdit#DeveloperCodeEdit { background-color: rgba(12, 19, 36, 220); border: 1.3px solid rgba(90,115,172,160); border-radius: 12px; padding: 8px 12px; color: #e8efff; font-size: 15px; selection-background-color: #4f8cff; }
QLineEdit#DeveloperCodeEdit:focus { border-color: #7aa8ff; background-color: rgba(15, 23, 43, 235); }
QTimeEdit#TimeEdit { background-color: rgba(12, 19, 36, 220); border: 1.3px solid rgba(90,115,172,160); border-radius: 12px; padding: 7px 10px; color: #e8efff; font-size: 16px; selection-background-color: #4f8cff; }
QTimeEdit#TimeEdit:focus { border-color: #7aa8ff; background-color: rgba(15, 23, 43, 235); }
QTimeEdit#TimeEdit:disabled { color: #6e7d9b; background-color: rgba(20, 28, 48, 190); border-color: rgba(66, 84, 126, 140); }
QSlider#RomanticSlider::groove:horizontal { height: 9px; border-radius: 4.5px; background-color: rgba(52, 70, 110, 190); }
QSlider#RomanticSlider::sub-page:horizontal { background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4f8cff, stop:1 #59a0ff); border-radius: 4.5px; }
QSlider#RomanticSlider::add-page:horizontal { background-color: rgba(45, 60, 95, 180); border-radius: 4.5px; }
QSlider#RomanticSlider::handle:horizontal { width: 22px; height: 22px; margin: -8.5px 0; border-radius: 11px; border: 2.2px solid #5c9bff; background-color: #f4f8ff; }
QSlider#RomanticSlider::handle:horizontal:hover { border-color: #8ab8ff; background-color: #ffffff; }
QSlider#RomanticSlider::handle:horizontal:pressed { background-color: #dfeaff; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 0; }
QScrollBar::handle:vertical { background-color: rgba(80,110,175,150); border-radius: 4px; min-height: 32px; margin: 0 2px; }
QScrollBar::handle:vertical:hover { background-color: rgba(100,135,210,190); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; background: transparent; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def stylesheet_for_theme(theme: str) -> str:
    """CSS для светлой классики 1.16 и тёмного экспериментального стекла."""
    return localize_stylesheet(DARK_STYLE if normalize_ui_theme(theme) == "experimental" else LIGHT_STYLE)


STYLE = LIGHT_STYLE
