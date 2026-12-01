# -*- coding: utf-8 -*-
"""
Главное меню игры: стартовый экран, из которого переходят в игру.

Меню открывается при запуске (python3 -m island_game): оно показывает
название игры и три кнопки — «Играть», «Управление» и «Выход». Кнопка
«Играть» прячет меню и открывает окно игрового мира (island_game/window.py),
а когда игровое окно закрывают (Esc), меню снова выходит на первый
план. Страница «Управление» перечисляет клавиши прямо в меню, чтобы не
приходилось открывать инструкцию отдельно.

Кнопки работают и с клавиатуры: ↑ ↓ выбирают кнопку, Enter или Space
нажимают её, Esc выходит из игры. Выбранная кнопка подсвечивается рамкой —
выбор меню ведёт само окно (self.focused), поэтому подсветка не зависит
от того, успело ли окно получить фокус у оконного менеджера.

Фоном меню служит картинка острова (assets/menu_bg.jpg): она вписывается
в окно с обрезкой краёв, а поверх неё кладётся тёмная вуаль, чтобы
кнопки и надписи читались поверх сюжета.
"""

import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import (QApplication, QGridLayout, QLabel,
                             QPushButton, QSizePolicy, QStackedLayout,
                             QVBoxLayout, QWidget)

from . import saves as saves_module
from .config import *                # noqa: F401,F403
from .movement import game_key
from .window import GameWorld


# Фоновая картинка меню: лежит рядом с модулем, чтобы пакет оставался
# самодостаточным. Если файла нет, меню рисует просто тёмный фон.
MENU_BACKGROUND = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "assets", "menu_bg.jpg")


# Страница «Управление»: те же клавиши, что в инструкции
# (UPRAVLENIE.md), но по разделам и парой «клавиша — действие», как
# в настройках управления Minecraft.
CONTROLS_SECTIONS = (
    ("Цель", (
        ("Победа", "победить Стража в пещере с черепом на карте "
                   "и выстрелить из сигнальной ракетницы"),
        ("Костёр в лагере", "больше не спасает — только ракетница"),
    )),
    ("Движение", (
        ("W A S D или стрелки", "идти по карте; человечек смотрит туда же"),
        ("Шаг в пирата", "удар"),
        ("Шаг в дерево или скалу", "рубка: брёвна и камни для мастерской"),
        ("Шаг в жителя", "обойти: жители мирные, с ними торгуют"),
        ("Шаг в тёмный грот", "спуск в пещеру"),
        ("Шаг на лестницу", "выход из пещеры на остров"),
    )),
    ("Бой", (
        ("ЛКМ по карте", "удар в сторону курсора"),
        ("Space или F", "удар в сторону взгляда"),
        ("X", "выстрел: огнестрел или лук со стрелами"),
    )),
    ("Действия", (
        ("B у моря", "собрать плот"),
        ("B с печью", "поставить печь"),
        ("C у костра", "поставить котелок на огонь"),
        ("V у печи", "плавка: руда + бревно = слиток"),
        ("G на плоту", "рыбачить"),
        ("T у жителя", "поторговать с деревней"),
        ("M", "карта окрестностей"),
    )),
    ("Панель и сумка", (
        ("1…9, колесо, ЛКМ по панели", "выбрать слот"),
        ("ПКМ", "использовать предмет из слота"),
        ("Q", "выбросить предмет под ноги"),
        ("E или I", "сумка; внутри неё E — использовать предмет"),
        ("R", "применить снадобье из сумки"),
        ("K", "мастерская"),
    )),
    ("Игра", (
        ("P / F9", "сохранить / загрузить партию"),
        ("Esc", "пауза: закрыть окно, выйти в меню"),
        ("Раскладка", "не важна: клавиши работают по положению, "
                      "в русской Ц/Ф/Ы/В двигают, как WASD"),
    )),
)

# Кнопки меню — в палитре игры (см. config.py): тёмная подложка,
# серая рамка, а у выбранной кнопки рамка загорается голубой.
BUTTON_STYLE = f"""
QPushButton {{
    background-color: {COLOR_PANEL.name()};
    color: {COLOR_TEXT.name()};
    border: 2px solid {COLOR_SLOT.name()};
    border-radius: 8px;
    padding: 10px;
    font-size: 18px;
}}
QPushButton:hover {{ background-color: {COLOR_SLOT_BG.name()}; }}
QPushButton[selected="true"] {{ border: 2px solid {COLOR_TITLE.name()}; }}
"""


class MenuWindow(QWidget):
    """
    Стартовое меню: кнопки «Играть», «Управление», «Выход».

    Меню собрано из двух страниц: главной (название и кнопки) и страницы
    управления. Клавиши ↑ ↓ листают кнопки, Enter или Space нажимают
    выбранную, Esc выходит из игры.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Выживание на архипелаге — меню")
        self.resize(VIEW_COLS * TILE_SIZE,
                    VIEW_ROWS * TILE_SIZE + PANEL_HEIGHT)
        # Фон окна рисует paintEvent (картинка или тёмная подложка):
        # background-color из stylesheet рисовался бы поверх картинки.

        self._background = self._load_background()
        self.game = None            # открытое окно игрового мира
        self.focused = 0            # выбранная кнопка (0..len(buttons)-1)

        self.pages = QStackedLayout(self)
        self.pages.addWidget(self._main_page())
        self.pages.addWidget(self._controls_page())
        self.pages.addWidget(self._saves_page())

        self.buttons = [self.play_button, self.help_button,
                        self.saves_button, self.quit_button]
        self.play_button.clicked.connect(self.start_game)
        self.help_button.clicked.connect(self.show_controls)
        self.saves_button.clicked.connect(self.show_saves)
        self.quit_button.clicked.connect(self.quit_game)
        # Щелчок мышью тоже переносит выбор: подсветка остаётся на кнопке,
        # которую нажали, а не на той, что выбирали стрелками раньше
        for index, button in enumerate(self.buttons):
            button.clicked.connect(
                lambda _checked=False, i=index: self._select_button(i))
        self._select_button(0)

    # -----------------------------------------------------------------
    # Фон меню
    # -----------------------------------------------------------------
    def _load_background(self):
        """Загружает фоновую картинку меню (пустую, если файла нет)."""
        if os.path.exists(MENU_BACKGROUND):
            return QPixmap(MENU_BACKGROUND)
        return QPixmap()

    def paintEvent(self, event):
        """
        Рисует фон меню: картинка острова вписывается в окно с обрезкой
        краёв, а поверх кладётся тёмная вуаль — без неё надписи и кнопки
        терялись бы в сюжете картинки.
        """
        painter = QPainter(self)
        if not self._background.isNull():
            scaled = self._background.scaled(
                self.size(), Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
            painter.fillRect(self.rect(), QColor(10, 14, 22, 165))
        else:
            painter.fillRect(self.rect(), COLOR_BG)
        painter.end()
        super().paintEvent(event)

    # -----------------------------------------------------------------
    # Страницы меню
    # -----------------------------------------------------------------
    def _label(self, text, size, color):
        """Строка текста меню: название, подпись или подсказка."""
        label = QLabel(text)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet(
            f"color: {color.name()}; font-size: {size}px; font-weight: bold;"
            " background: transparent;")
        return label

    def _button(self, text):
        """Кнопка меню в палитре игры."""
        button = QPushButton(text)
        button.setStyleSheet(BUTTON_STYLE)
        button.setFixedWidth(300)
        return button

    def _main_page(self):
        """Главная страница: название игры, кнопки и подсказка о клавишах."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(60, 40, 60, 40)
        layout.setSpacing(10)

        layout.addStretch(2)
        layout.addWidget(self._label("Выживание на архипелаге", 34,
                                     COLOR_TITLE))
        layout.addSpacing(6)
        layout.addWidget(self._label(
            "Остров, пираты, пещера Стража и сигнальная ракетница", 15,
            COLOR_HINT))

        layout.addStretch(3)
        self.play_button = self._button("Играть")
        self.help_button = self._button("Управление")
        self.saves_button = self._button("Сохранения")
        self.quit_button = self._button("Выход")
        for button in (self.play_button, self.help_button,
                       self.saves_button, self.quit_button):
            layout.addWidget(button, alignment=Qt.AlignCenter)
            layout.addSpacing(6)

        layout.addStretch(2)
        layout.addWidget(self._label(
            "↑ ↓ — выбрать, Enter — подтвердить, Esc — выход", 12,
            COLOR_MESSAGE))
        layout.addStretch(1)
        return page

    def _controls_page(self):
        """
        Страница «Управление»: клавиши по разделам, как в настройках
        Minecraft: слева клавиша-крышка, справа — что она делает.
        Страница компактная, чтобы помещаться в окно по высоте, — и
        в обычном, и в развёрнутом на весь экран.
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 16, 40, 16)

        card = QWidget()
        card.setStyleSheet(
            "background-color: rgba(18, 22, 30, 185);"
            " border-radius: 10px;")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(4)

        for title, rows in CONTROLS_SECTIONS:
            header = QLabel(title)
            header.setStyleSheet(
                f"color: {COLOR_TITLE.name()}; font-size: 14px;"
                " font-weight: bold; background: transparent;")
            card_layout.addWidget(header)

            grid = QGridLayout()
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(2)
            for number, (key, action) in enumerate(rows):
                # Клавиша — как клавишная крышка в настройках Minecraft:
                # рамка, скругление и жирный шрифт
                key_label = QLabel(key)
                key_label.setAlignment(Qt.AlignCenter)
                key_label.setMinimumWidth(170)
                key_label.setStyleSheet(
                    f"color: {COLOR_TEXT.name()}; font-size: 11px;"
                    f" font-weight: bold; background: {COLOR_PANEL.name()};"
                    f" border: 1px solid {COLOR_SLOT.name()};"
                    " border-radius: 5px; padding: 1px 6px;")
                action_label = QLabel(action)
                action_label.setStyleSheet(
                    f"color: {COLOR_TEXT.name()}; font-size: 12px;"
                    " background: transparent;")
                grid.addWidget(key_label, number, 0,
                               alignment=Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(action_label, number, 1)
            grid.setColumnStretch(1, 1)
            card_layout.addLayout(grid)
            card_layout.addSpacing(3)

        # Страница компактная, чтобы помещаться в окно по высоте, — и
        # в обычном, и в развёрнутом на весь экран виде.
        card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        layout.addStretch(1)
        layout.addWidget(card, alignment=Qt.AlignCenter)
        layout.addStretch(1)

        self.back_button = self._button("Назад")
        self.back_button.clicked.connect(self.show_main)
        layout.addWidget(self.back_button, alignment=Qt.AlignRight)
        return page

    def _saves_page(self):
        """
        Страница «Сохранения»: сохранить и загрузить партию из меню.

        Партия на паузе (Esc в игре) сохраняется кнопкой «Сохранить»,
        а «Загрузить» возвращает сохранённый мир и сразу продолжает игру.
        Статус последней операции виден под кнопками.
        """
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 30, 40, 30)

        layout.addStretch(2)
        layout.addWidget(self._label("Сохранения", 28, COLOR_TITLE))
        layout.addSpacing(10)

        self.save_button = self._button("Сохранить партию (P)")
        self.load_button = self._button("Загрузить партию (F9)")
        self.saves_back_button = self._button("Назад")
        self.save_button.clicked.connect(self.save_from_menu)
        self.load_button.clicked.connect(self.load_from_menu)
        self.saves_back_button.clicked.connect(self.show_main)
        for button in (self.save_button, self.load_button,
                       self.saves_back_button):
            layout.addWidget(button, alignment=Qt.AlignCenter)
            layout.addSpacing(8)

        layout.addSpacing(10)
        self.saves_status = self._label("", 13, COLOR_HINT)
        layout.addWidget(self.saves_status)

        layout.addStretch(2)
        layout.addWidget(self._label(
            "Esc — назад в главное меню", 12, COLOR_MESSAGE))
        layout.addStretch(1)
        return page

    def show_saves(self):
        """Переключает меню на страницу «Сохранения»."""
        # Загрузка доступна только после первого сохранения: без файла
        # кнопка «Загрузить» неактивна
        has_save = os.path.exists(saves_module.SAVE_PATH)
        self.load_button.setEnabled(has_save)
        if not has_save:
            self.saves_status.setText("Сохранений пока нет: сначала "
                                      "сохраните партию (P).")
        else:
            self.saves_status.setText(self._saves_status_text())
        self.pages.setCurrentIndex(2)

    def _saves_status_text(self):
        """Что сказать на странице сохранений про текущую партию."""
        if self.game is None:
            return "Партии нет: сначала нажмите «Играть»."
        if self.game.game_over:
            return "Партия окончена — сохранять нечего."
        return "Партия на паузе: её можно сохранить или продолжить."

    def save_from_menu(self):
        """Сохраняет партию из меню (кнопка «Сохранить»)."""
        if self.game is None or self.game.game_over:
            self.saves_status.setText(self._saves_status_text())
            return
        if self.game.save_game():
            self.load_button.setEnabled(True)   # первое сохранение сделано
            self.saves_status.setText("Сохранено: теперь партию можно "
                                      "загрузить (F9).")
        else:
            self.saves_status.setText(self.game.message)

    def load_from_menu(self):
        """Загружает партию из меню и сразу продолжает игру."""
        if self.game is None:
            # Мир нужен для загрузки: создаём и сразу наполняем сохранением
            self.game = GameWorld()
            self.game.setAttribute(Qt.WA_DeleteOnClose, True)
            self.game.destroyed.connect(self.on_game_closed)
            self.game.on_exit = self.on_game_exited

        if self.game.load_game():
            self.game.resume_game()
            self.game.showMaximized()
            self.hide()
        else:
            self.saves_status.setText(self.game.message)

    # -----------------------------------------------------------------
    # Действия кнопок
    # -----------------------------------------------------------------
    def start_game(self):
        """Прячет меню и открывает игру: новую или партию на паузе."""
        if self.game is not None and not self.game.game_over:
            # Партия ждёт на паузе: продолжаем с того же места
            self.game.resume_game()
            self.game.showMaximized()
            self.hide()
            return

        self._drop_game()
        self.game = GameWorld()
        # Закрытое окно удаляется: по destroyed меню выходит на первый план
        self.game.setAttribute(Qt.WA_DeleteOnClose, True)
        self.game.destroyed.connect(self.on_game_closed)
        self.game.on_exit = self.on_game_exited
        self.game.showMaximized()
        self.hide()

    def _drop_game(self):
        """Убирает старую партию: отключает её сигналы и закрывает."""
        if self.game is None:
            return
        try:
            self.game.destroyed.disconnect(self.on_game_closed)
        except TypeError:
            pass     # соединения уже нет
        try:
            self.game.on_exit = None
        except RuntimeError:
            pass     # обёртка уже удалена
        self.game.close()
        self.game = None

    def on_game_exited(self):
        """
        Игрок вышел из игры в меню (Esc): партия на паузе и ждёт —
        «Играть» продолжит её с того же места.
        """
        self.show()

    def on_game_closed(self):
        """Игровое окно закрыто (Q или Esc): возвращает меню на первый план."""
        self.game = None
        self.show()

    def show_controls(self):
        """Переключает меню на страницу «Управление»."""
        self.pages.setCurrentIndex(1)

    def show_main(self):
        """Возвращает главную страницу меню."""
        self.pages.setCurrentIndex(0)

    def quit_game(self):
        """Выходит из игры (кнопка «Выход» или Esc на главной странице)."""
        QApplication.instance().quit()

    # -----------------------------------------------------------------
    # Клавиши меню
    # -----------------------------------------------------------------
    def keyPressEvent(self, event):
        """Клавиши меню: ↑ ↓ выбирают кнопку, Enter нажимает, Esc выходит."""
        key = game_key(event.key())     # раскладка не важна: Ц == W и т.д.

        # На страницах управления и сохранений выходящая клавиша — назад
        if self.pages.currentIndex() in (1, 2):
            if key in (Qt.Key_Escape, Qt.Key_Q, Qt.Key_Backspace):
                self.show_main()
            return

        if key in (Qt.Key_Escape, Qt.Key_Q):
            self.quit_game()
            return

        if key in (Qt.Key_Up, Qt.Key_Down, Qt.Key_W, Qt.Key_S):
            step = -1 if key in (Qt.Key_Up, Qt.Key_W) else 1
            self._select_button(self.focused + step)
            return

        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.buttons[self.focused].click()
            return

        super().keyPressEvent(event)

    def _select_button(self, index):
        """Подсвечивает выбранную кнопку рамкой (выбор ведёт само меню)."""
        self.focused = index % len(self.buttons)
        for number, button in enumerate(self.buttons):
            button.setProperty("selected", number == self.focused)
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

    def closeEvent(self, event):
        """Крестик в заголовке меню завершает игру, если мир не открыт."""
        if self.game is None:
            QApplication.instance().quit()
        super().closeEvent(event)
