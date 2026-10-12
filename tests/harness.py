# -*- coding: utf-8 -*-
"""
Общая сцена проверок карты острова.

Разделы теста (tests/part_*.py) идут по порядку и передают состояние
друг другу, поэтому окно игры и счётчики проверок у них общие:

    * session.world — единственное окно GameWorld на весь тест;
    * session.check — печать «OK»/«FAIL» и подсчёт удач и провалов;
    * session.press — нажатие клавиши, как это сделал бы игрок;
    * session.render — отрисовка окна в картинку в памяти (offscreen).

Ошибки внутри paintEvent Qt печатает сама и не останавливает программу,
поэтому их перехватывает sys.excepthook: всё, что «упало» при отрисовке,
попадает в session.paint_errors, и проверки видят это сами.
"""

import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent, QPixmap
from PyQt5.QtWidgets import QApplication

import island_survival_map as game


def get_app():
    """Возвращает общее QApplication на весь процесс.

    Qt требует ровно один QApplication на процесс: несколько экземпляров
    не сбрасываются корректно и аварийно завершают программу при выходе
    (segfault). Все сессии теста делят одно и то же приложение, а создаётся
    оно только один раз — при первом обращении.
    """
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


class Session:
    """Общая сцена теста: окно игры, счётчики проверок и отрисовка."""

    def __init__(self):
        self.app = get_app()
        self.world = game.GameWorld()
        self.player = (self.world.player_row, self.world.player_col)

        self.ok = 0                 # сколько проверок прошло
        self.failed = 0             # сколько проверок упало
        self.paint_errors = []      # ошибки, пойманные при отрисовке

        sys.excepthook = self.catch_paint_errors

    # -----------------------------------------------------------------
    # Проверки и итог
    # -----------------------------------------------------------------
    def check(self, name, condition, extra=""):
        """Печатает «OK» или «FAIL» и ведёт счёт проверок."""
        if condition:
            self.ok += 1
            print(f"  OK   {name}")
        else:
            self.failed += 1
            print(f"  FAIL {name} {extra}")

    def report(self):
        """Печатает итог теста и возвращает код выхода для sys.exit()."""
        print(f"\nИтог: успешно {self.ok}, провалено {self.failed}")
        return 1 if self.failed else 0

    # -----------------------------------------------------------------
    # Клавиши и отрисовка
    # -----------------------------------------------------------------
    def press(self, key, autorep=False):
        """Нажимает клавишу так, как это сделал бы игрок."""
        event = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", autorep, 1)
        self.world.keyPressEvent(event)

    def catch_paint_errors(self, exc_type, exc_value, exc_tb):
        """Складывает ошибки отрисовки Qt в список для проверок."""
        self.paint_errors.append("".join(
            traceback.format_exception(exc_type, exc_value, exc_tb)))

    def render(self):
        """Рисует окно в картинку: прогоняет весь код paintEvent."""
        pixmap = QPixmap(self.world.size())
        self.world.render(pixmap)
        return pixmap
