# -*- coding: utf-8 -*-
"""
Раздел 29. Сигнальный факел: победа и иконка (предмет FLARE).

Факел — отдельный способ завершить игру: использование предмета FLARE
завершает партию победой (WIN_FLARE) с заголовком
«Спасатели увидели сигнальный факел!». Здесь проверяется логика этой
победы и что диспетчер отрисовки сумки маршрутизирует предмет FLARE
в draw_flare, а иконка рисуется без ошибок.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы, — победа
факелом не должна влиять на прохождение.
"""

import island_survival_map as game
from PyQt5.QtGui import QPixmap, QPainter


def run(session):
    """Проверяет победу факелом и отрисовку его иконки."""
    world = game.GameWorld()

    # 1) Победа: использование факела завершает игру.
    world.inventory[game.FLARE] = world.inventory.get(game.FLARE, 0) + 1
    result = world.use_item(game.FLARE)
    session.check("использование факела возвращает True", result is True)
    session.check("факел завершает игру победой",
                  world.game_over and world.won)
    session.check("причина победы — WIN_FLARE",
                  world.win_reason == game.WIN_FLARE)
    session.check("для факела есть заголовок победы",
                  world.win_reason in game.WIN_TITLES)

    # 2) Иконка: диспетчер сумки вызывает draw_flare для FLARE.
    calls = {"n": 0}
    real_draw_flare = world.draw_flare

    def spy_draw_flare(*args, **kwargs):
        calls["n"] += 1
        return real_draw_flare(*args, **kwargs)

    world.draw_flare = spy_draw_flare
    before_errors = len(session.paint_errors)
    pixmap = QPixmap(48, 48)
    pixmap.fill()
    painter = QPainter(pixmap)
    world.draw_inventory_icon(painter, game.FLARE, 24, 24, 48)
    painter.end()
    world.draw_flare = real_draw_flare
    session.check("диспетчер иконки вызывает draw_flare для FLARE",
                  calls["n"] == 1)
    session.check("иконка факела рисуется без ошибок",
                  len(session.paint_errors) == before_errors)

    # 3) Финальный экран победы факелом тоже рисуется без ошибок.
    before_final = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("экран победы факела рисуется без ошибок",
                  len(session.paint_errors) == before_final)
