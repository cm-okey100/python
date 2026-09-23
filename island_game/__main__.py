# -*- coding: utf-8 -*-
"""
Точка входа в игру: запуск окна или проверка карты без окна.

    python3 -m island_game            # запустить игровой мир
    python3 -m island_game --check    # только проверить карту (без окна)
"""

import sys

from PyQt5.QtWidgets import QApplication

from .world import self_check
from .window import GameWorld


def main():
    """Запускает игровой мир: создаёт окно и передаёт управление Qt."""
    if "--check" in sys.argv:
        self_check()
        return 0

    app = QApplication(sys.argv)

    world = GameWorld()
    world.show()

    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
