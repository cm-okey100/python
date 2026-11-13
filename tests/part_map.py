# -*- coding: utf-8 -*-
"""
Раздел 34. Карта: крафт и развёртывание окрестностей.

Карту мастерят в мастерской (доски + верёвка + уголь для черчения) и
разворачивают клавишей M: видны берега, леса, лагерь с костром и
пираты красным. В пещере карта чертит сам грот. Пока карта развёрнута,
остальные клавиши ждут: M или Esc — убрать.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы.
"""

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent, QPainter, QPixmap

import island_survival_map as game


def _press(widget, key):
    """Нажимает клавишу на виджете так, как это сделал бы игрок."""
    event = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", False, 1)
    widget.keyPressEvent(event)


def run(session):
    """Проверяет крафт карты, развёртывание и блокировку клавиш."""
    print("34. Карта")
    world = game.GameWorld()
    world.show()

    # 1) Рецепт: доски, верёвка и уголь; карта — инструмент мастерской.
    recipe = next((r for r in game.CRAFT_RECIPES if r["item"] == game.MAP),
                  None)
    session.check("в мастерской есть рецепт карты", recipe is not None)
    session.check("карту мастерят из досок, верёвки и угля",
                  recipe is not None
                  and recipe["ingredients"] == {game.PLANKS: 1,
                                                game.ROPE: 1,
                                                game.CHARCOAL: 1})
    session.check("карта — инструмент мастерской",
                  game.craft_group(game.MAP) == "инструменты")

    world.inventory = {game.PLANKS: 1, game.ROPE: 1, game.CHARCOAL: 1}
    session.check("карта собирается в мастерской",
                  recipe is not None and world.craft(recipe) is True)
    session.check("карта лежит в сумке", world.inventory.get(game.MAP) == 1)

    # 2) Без карты в сумке M лишь напоминает рецепт.
    world.reset_game()
    _press(world, Qt.Key_M)
    session.check("без карты M не разворачивает карту",
                  world.map_open is False)
    session.check("M напоминает рецепт карты", "мастер" in world.message,
                  world.message)

    # 3) С картой M развёртывает её, повторный M или Esc убирают.
    world.inventory = {game.MAP: 1}
    _press(world, Qt.Key_M)
    session.check("M развёртывает карту", world.map_open is True)
    before = (world.player_row, world.player_col)
    _press(world, Qt.Key_Up)
    session.check("пока карта развёрнута, шаги не работают",
                  (world.player_row, world.player_col) == before)
    _press(world, Qt.Key_I)
    session.check("пока карта развёрнута, сумка не открывается",
                  world.inventory_open is False)
    _press(world, Qt.Key_M)
    session.check("повторный M убирает карту", world.map_open is False)

    _press(world, Qt.Key_M)
    _press(world, Qt.Key_Escape)
    session.check("Esc убирает карту, а не закрывает игру",
                  world.map_open is False and world.isVisible())

    # 4) Использование карты из сумки тоже разворачивает её.
    _press(world, Qt.Key_I)
    session.check("сумка открылась после сворачивания карты",
                  world.inventory_open is True)
    _press(world, Qt.Key_I)
    session.check("карта из сумки разворачивается",
                  world.use_item(game.MAP) is True and world.map_open is True)
    world.map_open = False

    # 5) Отрисовка: иконка карты, карта архипелага и грота без ошибок.
    # Плот на карте стоит коричневой меткой.
    row, col = world.player_row, world.player_col
    if world.world[row][col + 1] not in game.WALKABLE:
        world.world[row][col + 1] = game.SAND
    world.world[row][col + 1] = game.RAFT
    world.raft_spot = (row, col + 1)
    before_icons = len(session.paint_errors)
    pixmap = QPixmap(48, 48)
    pixmap.fill()
    painter = QPainter(pixmap)
    world.draw_inventory_icon(painter, game.MAP, 24, 24, 48)
    painter.end()
    session.check("иконка карты рисуется без ошибок",
                  len(session.paint_errors) == before_icons)

    world.inventory = {game.MAP: 1}
    world.toggle_map()
    before_map = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("карта архипелага с плотом и компасом рисуется без ошибок",
                  len(session.paint_errors) == before_map)
    world.map_open = False

    cave = next(c for c in world.caves
                if "boss" not in c and "spurt" not in c)
    world.inventory = {game.MAP: 1}
    world.enter_cave(*cave["mouth"])
    _press(world, Qt.Key_M)
    session.check("в гроте карта развёртывается тоже", world.map_open is True)
    before_cave = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("карта грота рисуется без ошибок",
                  len(session.paint_errors) == before_cave)
