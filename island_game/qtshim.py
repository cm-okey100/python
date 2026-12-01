# -*- coding: utf-8 -*-
"""
Прослойка совместимости: Qt на компьютере, заглушки в браузере.

На компьютере игра рисуется через PyQt5, а в браузере (Pyodide) Qt нет —
там логика работает с этими заглушками, а рисует JavaScript. Модули
логики импортируют QColor и Qt отсюда, поэтому один и тот же код
запускается и в окне PyQt5, и в браузере.
"""

try:
    from PyQt5.QtGui import QColor            # noqa: F401
    from PyQt5.QtCore import Qt               # noqa: F401
except ImportError:
    class QColor:
        """Минимальная замена QColor: помнит цвет и отдаёт его в hex."""

        def __init__(self, red, green, blue, alpha=255):
            self._red = red
            self._green = green
            self._blue = blue
            self._alpha = alpha

        def red(self):
            return self._red

        def green(self):
            return self._green

        def blue(self):
            return self._blue

        def alpha(self):
            return self._alpha

        def name(self):
            """Цвет строкой «#rrggbb», как у настоящего QColor."""
            return f"#{self._red:02x}{self._green:02x}{self._blue:02x}"

    class _Qt:
        """Константы Qt, которые нужны логике (клавиши и кнопки мыши)."""

        # Клавиши (значения условные: сравниваются только друг с другом)
        Key_Up = 0x01000013
        Key_Down = 0x01000015
        Key_Left = 0x01000012
        Key_Right = 0x01000014
        Key_W = ord("W")
        Key_A = ord("A")
        Key_S = ord("S")
        Key_D = ord("D")
        Key_Space = 0x20
        Key_F = ord("F")
        Key_X = ord("X")
        Key_B = ord("B")
        Key_C = ord("C")
        Key_V = ord("V")
        Key_G = ord("G")
        Key_T = ord("T")
        Key_M = ord("M")
        Key_R = ord("R")
        Key_E = ord("E")
        Key_I = ord("I")
        Key_K = ord("K")
        Key_Q = ord("Q")
        Key_P = ord("P")
        Key_Escape = 0x01000000
        Key_Return = 0x01000004
        Key_Enter = 0x01000005
        Key_Backspace = 0x01000003
        Key_F9 = 0x0100003E

        Key_1 = ord("1")
        Key_2 = ord("2")
        Key_3 = ord("3")
        Key_4 = ord("4")
        Key_5 = ord("5")
        Key_6 = ord("6")
        Key_7 = ord("7")
        Key_8 = ord("8")
        Key_9 = ord("9")

        # Кнопки мыши
        LeftButton = 1
        RightButton = 2

        # Выравнивание и стили линий (для модулей отрисовки на компьютере)
        AlignLeft = 1
        AlignRight = 2
        AlignHCenter = 4
        AlignTop = 32
        AlignVCenter = 128
        AlignCenter = AlignHCenter | AlignVCenter
        NoPen = 0
        NoBrush = 0
        SolidLine = 1
        DashLine = 2
        RoundCap = 32
        KeepAspectRatioByExpanding = 2
        SmoothTransformation = 1

    Qt = _Qt()
