# -*- coding: utf-8 -*-
"""
Раздел 35. Сохранения: F5 пишет игру в файл, F9 возвращает её обратно.

Сохранение держит карту клетка в клетку (вместе с ростом мира),
пещеры с выбитой рудой и забранным кладом, пиратов, сумку, здоровье
и счётчики. В пещере сохраняться и загружаться нельзя. Загрузка
работает и после проигрыша: она возвращает человечка к сохранённому
моменту.

Раздел работает в отдельном мире (game.GameWorld) и пишет сохранение
во временную папку, чтобы не трогать настоящий файл и общую сцену.
"""

import json
import os
import tempfile

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent, QPixmap

import island_survival_map as game
import island_game.saves as saves


def _press(widget, key):
    """Нажимает клавишу на виджете так, как это сделал бы игрок."""
    event = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", False, 1)
    widget.keyPressEvent(event)


def run(session):
    """Проверяет сохранение, загрузку и отказы в пещере."""
    print("35. Сохранения")
    world = game.GameWorld()

    tmp = tempfile.mkdtemp()
    saves.SAVE_DIR = tmp
    saves.SAVE_PATH = os.path.join(tmp, "savegame.json")

    # 1) Сохранения нет — F9 честно говорит об этом.
    _press(world, Qt.Key_F9)
    session.check("без файла загружать нечего", "Сохранения нет" in world.message,
                  world.message)

    # 2) Меняем состояние, сохраняемся по F5.
    world.health = 67
    world.inventory = {game.BANANA: 3, game.AXE: 1}
    world.player_row, world.player_col = 56, 58
    world.facing = (-1, 0)
    world.defeated = 7
    world.wood_collected = 6
    world.world[55][60] = game.FURNACE
    tree_spot = sorted(world.trees)[0]       # дерево «срублено», как ударами
    world.world[tree_spot[0]][tree_spot[1]] = game.GRASS
    world.trees.pop(tree_spot)
    world.inventory[game.LOG] = 2
    world.hunger = 42
    world.pirates = [{"row": 60, "col": 70, "health": 13}]
    _press(world, Qt.Key_F5)
    session.check("F5 пишет сохранение", os.path.exists(saves.SAVE_PATH))

    # 3) Ломаем состояние — и F9 возвращает его обратно.
    world.reset_game()
    world.health = 5
    _press(world, Qt.Key_F9)
    session.check("F9 загружает сохранение",
                  world.health == 67 and world.inventory.get(game.BANANA) == 3,
                  (world.health, world.inventory))
    session.check("сытость вернулась из сохранения", world.hunger == 42)
    session.check("позиция и взгляд вернулись",
                  (world.player_row, world.player_col) == (56, 58)
                  and world.facing == (-1, 0))
    session.check("счётчики вернулись",
                  world.defeated == 7 and world.wood_collected == 6)
    session.check("срубленное дерево не воскресло",
                  tree_spot not in world.trees
                  and world.world[tree_spot[0]][tree_spot[1]] == game.GRASS)
    session.check("поставленная печь стоит на месте",
                  world.world[55][60] == game.FURNACE)
    session.check("пираты вернулись со здоровьем",
                  world.pirates == [{"row": 60, "col": 70, "health": 13}],
                  world.pirates)
    session.check("игра идёт после загрузки",
                  world.game_over is False and world.pirate_timer.isActive())

    # 4) Пещера: выбитая руда и забранный клад возвращаются.
    world.reset_game()
    cave = next(c for c in world.caves
                if "boss" not in c and "spurt" not in c)
    world.enter_cave(*cave["mouth"])
    session.check("в пещере сохраниться нельзя",
                  world.save_game() is False)
    session.check("об отказе говорят прямо", "пещере" in world.message,
                  world.message)

    ore_spot = sorted(cave["ores"])[0]
    cave["ores"][ore_spot] = game.ORE_STRENGTH - game.PUNCH_DAMAGE
    loot_spot = sorted(cave["items"])[0]
    cave["items"].pop(loot_spot)
    world.leave_cave()
    _press(world, Qt.Key_F5)

    world.reset_game()
    _press(world, Qt.Key_F9)
    loaded = next(c for c in world.caves if c["mouth"] == cave["mouth"])
    session.check("жила в гроте надколота, как при сохранении",
                  loaded["ores"].get(ore_spot)
                  == game.ORE_STRENGTH - game.PUNCH_DAMAGE,
                  loaded["ores"])
    session.check("забранный из грота клад не вернулся",
                  loot_spot not in loaded["items"])

    world2 = game.GameWorld()
    world2.inventory = {game.MAP: 1}
    world2.enter_cave(*world2.caves[0]["mouth"])
    _press(world2, Qt.Key_F9)
    session.check("в пещере загрузиться нельзя",
                  "пещере" in world2.message, world2.message)

    # 5) Загрузка работает и после проигрыша.
    world.reset_game()
    world.health = 42
    _press(world, Qt.Key_F5)
    world.hurt_player(999, "Пираты одолели человечка.")
    session.check("партия проиграна", world.game_over is True)
    session.check("после проигрыша сохранять нечего",
                  world.save_game() is False)
    _press(world, Qt.Key_F9)
    session.check("F9 возвращает человечка к сохранённому моменту",
                  world.game_over is False and world.health == 42,
                  (world.game_over, world.health))

    # 6) Устаревшее сохранение отклоняется.
    with open(saves.SAVE_PATH, "w", encoding="utf-8") as fh:
        json.dump({"version": 9999}, fh)
    _press(world, Qt.Key_F9)
    session.check("чужую версию сохранения не грузят",
                  "устарело" in world.message, world.message)

    # 7) Отрисовка после загрузки — без ошибок.
    with open(saves.SAVE_PATH, "w", encoding="utf-8") as fh:
        pass  # файл больше не нужен, пересохраним нормально
    world.save_game()
    before_final = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("окно после загрузки рисуется без ошибок",
                  len(session.paint_errors) == before_final)
