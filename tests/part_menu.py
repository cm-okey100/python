# -*- coding: utf-8 -*-
"""
Раздел 31. Главное меню: стартовый экран, из которого переходят в игру.

При запуске показывается меню с кнопками «Играть», «Управление»,
«Сохранения» и «Выход»: «Играть» открывает игровой мир или продолжает
партию на паузе, Esc в игре ставит её на паузу и возвращает в меню,
«Управление» переключает страницу с клавишами, «Сохранения» пишет
и загружает партию прямо из меню.

Раздел работает со своим окном меню, чтобы не трогать общую сцену,
которую передают друг другу остальные разделы. Закрытое окно удаляется
отложенно, поэтому после Esc в игре сцена прогоняет накопившиеся события
Qt — без этого меню вернулось бы только в живом цикле событий.
"""

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent, QPixmap

import island_survival_map as game


def _press(widget, key):
    """Нажимает клавишу на виджете так, как это сделал бы игрок."""
    event = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", False, 1)
    widget.keyPressEvent(event)


def run(session):
    """Проверяет страницы меню, переход в игру и возврат из неё."""
    print("31. Главное меню")
    menu = game.MenuWindow()
    menu.show()

    # 1) Главная страница: название и четыре кнопки.
    session.check("меню открылось на главной странице",
                  menu.pages.currentIndex() == 0)
    session.check("в меню четыре кнопки: играть, управление, сохранения, выход",
                  [button.text() for button in menu.buttons]
                  == ["Играть", "Управление", "Сохранения", "Выход"])
    session.check("выбрана кнопка «Играть»", menu.focused == 0)

    # 1б) Фон меню: картинка острова загрузилась и рисуется без ошибок.
    session.check("у меню есть фоновая картинка",
                  not menu._background.isNull())
    before_bg = len(session.paint_errors)
    pixmap = QPixmap(menu.size())
    menu.render(pixmap)
    session.check("меню с фоном рисуется без ошибок",
                  len(session.paint_errors) == before_bg)

    # 2) Стрелки листают кнопки по кругу.
    _press(menu, Qt.Key_Down)
    session.check("стрелка вниз выбирает «Управление»", menu.focused == 1)
    _press(menu, Qt.Key_Down)
    session.check("стрелка вниз выбирает «Сохранения»", menu.focused == 2)
    _press(menu, Qt.Key_Down)
    session.check("стрелка вниз выбирает «Выход»", menu.focused == 3)
    _press(menu, Qt.Key_Down)
    session.check("список кнопок круговой — снова «Играть»", menu.focused == 0)
    _press(menu, Qt.Key_Up)
    session.check("стрелка вверх возвращает «Выход»", menu.focused == 3)

    # 3) Enter нажимает выбранную кнопку: «Управление» переключает страницу.
    menu._select_button(0)
    _press(menu, Qt.Key_Down)
    _press(menu, Qt.Key_Return)
    session.check("Enter открывает страницу «Управление»",
                  menu.pages.currentIndex() == 1)
    _press(menu, Qt.Key_Escape)
    session.check("Esc возвращает в главное меню",
                  menu.pages.currentIndex() == 0)

    # 4) «Играть» прячет меню и открывает игровой мир.
    menu.start_game()
    session.check("игровой мир создан", isinstance(menu.game, game.GameWorld))
    session.check("меню спрятано, пока идёт игра", not menu.isVisible())

    # 5) Esc в игре — пауза: мир замирает и прячется за меню, а «Играть»
    # продолжает ту же партию с того же места (как в Minecraft).
    _press(menu.game, Qt.Key_Escape)
    session.check("Esc поставила партию на паузу",
                  menu.game is not None
                  and not menu.game.pirate_timer.isActive())
    session.check("меню снова на первом плане", menu.isVisible())
    paused_game = menu.game
    menu.start_game()
    session.check("«Играть» продолжает партию с паузы",
                  menu.game is paused_game
                  and menu.game.pirate_timer.isActive()
                  and not menu.isVisible())

    # 6) Страница «Сохранения»: сохранить партию из меню и загрузить.
    import os
    import tempfile
    import island_game.saves as saves
    tmp = tempfile.mkdtemp()
    saves.SAVE_DIR = tmp
    saves.SAVE_PATH = os.path.join(tmp, "savegame.json")

    _press(menu.game, Qt.Key_Escape)     # пауза, меню на первом плане
    menu.show_saves()
    session.check("«Сохранения» — третья страница меню",
                  menu.pages.currentIndex() == 2)
    session.check("без сохранения загрузка недоступна",
                  not menu.load_button.isEnabled())
    session.check("статус говорит про первое сохранение",
                  "Сохранений пока нет" in menu.saves_status.text(),
                  menu.saves_status.text())
    menu.save_from_menu()
    session.check("кнопка сохранила партию", os.path.exists(saves.SAVE_PATH))
    session.check("после первого сохранения загрузка доступна",
                  menu.load_button.isEnabled())

    menu.load_from_menu()
    session.check("загрузка из меню сразу продолжает игру",
                  menu.game.isVisible() and not menu.isVisible()
                  and menu.game.pirate_timer.isActive())
    _press(menu.game, Qt.Key_Escape)

    # 7) После конца партии «Играть» начинает новую.
    menu.game.hurt_player(999, "Пираты одолели человечка.")
    _press(menu.game, Qt.Key_Escape)
    old_game = menu.game
    menu.start_game()
    session.check("после финала «Играть» собирает новый мир",
                  menu.game is not old_game
                  and menu.game.game_over is False)

    # 8) Раскладка не важна: русские буквы работают как латинские
    #    на тех же физических клавишах (коды кириллицы в Qt == Unicode).
    from island_game.movement import game_key
    session.check("game_key: «Ц» == W, «Ф» == A, «Ч» == X, «З» == P",
                  game_key(ord("Ц")) == Qt.Key_W
                  and game_key(ord("Ф")) == Qt.Key_A
                  and game_key(ord("Ч")) == Qt.Key_X
                  and game_key(ord("З")) == Qt.Key_P)
    _press(menu.game, ord("Ш"))     # «Ш» на месте I — сумка
    session.check("«Ш» в игре открывает сумку, как I",
                  menu.game.inventory_open is True)
    _press(menu.game, ord("Ш"))
    session.check("повторное «Ш» закрывает сумку",
                  menu.game.inventory_open is False)

    menu.game.close()
    session.app.processEvents()
    session.app.sendPostedEvents(None, QEvent.DeferredDelete)

    menu.close()
