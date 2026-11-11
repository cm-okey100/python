# -*- coding: utf-8 -*-
"""
Раздел 31. Главное меню: стартовый экран, из которого переходят в игру.

При запуске показывается меню с кнопками «Играть», «Управление» и
«Выход»: «Играть» открывает игровой мир, закрытие мира (Q или Esc)
возвращает меню, «Управление» переключает страницу с клавишами.
Клавиши ↑ ↓ листают кнопки, Enter нажимает выбранную.

Раздел работает со своим окном меню, чтобы не трогать общую сцену,
которую передают друг другу остальные разделы. Закрытое окно удаляется
отложенно, поэтому после Q в игре сцена прогоняет накопившиеся события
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

    # 1) Главная страница: название и три кнопки.
    session.check("меню открылось на главной странице",
                  menu.pages.currentIndex() == 0)
    session.check("в меню три кнопки: играть, управление, выход",
                  [button.text() for button in menu.buttons]
                  == ["Играть", "Управление", "Выход"])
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
    session.check("стрелка вниз выбирает «Выход»", menu.focused == 2)
    _press(menu, Qt.Key_Down)
    session.check("список кнопок круговой — снова «Играть»", menu.focused == 0)
    _press(menu, Qt.Key_Up)
    session.check("стрелка вверх возвращает «Выход»", menu.focused == 2)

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

    # 5) Esc в игре закрывает мир и возвращает меню (как в Minecraft).
    _press(menu.game, Qt.Key_Escape)
    session.app.processEvents()
    session.app.sendPostedEvents(None, QEvent.DeferredDelete)
    session.check("Esc закрыла игровой мир", menu.game is None)
    session.check("меню снова на первом плане", menu.isVisible())

    # 6) После возврата можно сыграть ещё раз: мир собирается заново.
    menu.start_game()
    session.check("вторая партия открывает новый мир",
                  isinstance(menu.game, game.GameWorld))
    _press(menu.game, Qt.Key_Escape)
    session.app.processEvents()
    session.app.sendPostedEvents(None, QEvent.DeferredDelete)
    session.check("и второй мир закрывается в меню", menu.game is None)

    menu.close()
