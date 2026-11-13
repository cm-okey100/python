# -*- coding: utf-8 -*-
"""
Точка входа в игру: меню, из которого переходят в игровой мир,
или проверка карты без окна.

    python3 -m island_game            # меню, из него — в игровой мир
    python3 -m island_game --check    # только проверить карту (без окна)
"""

import sys

from PyQt5.QtWidgets import QApplication

from .menu import MenuWindow
from .world import self_check


def main():
    """Запускает игру: показывает меню, из которого переходят в мир."""
    if "--check" in sys.argv:
        self_check()
        return 0

    app = QApplication(sys.argv)
    # Закрытое окно игры возвращает в меню, а не завершает программу,
    # поэтому последнее окно само ничего не закрывает.
    app.setQuitOnLastWindowClosed(False)

    menu = MenuWindow()
    # Меню открывается во весь экран: так страница управления всегда
    # помещается по высоте, а кнопка «Назад» не уходит за нижний край
    menu.showMaximized()

    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
