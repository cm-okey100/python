# -*- coding: utf-8 -*-
"""
Раздел 33. Руда, печь и железо: добыча в гротах и переплавка.

В пещерах залегают рудные жилы: киркой из них втрое быстрее выбивают
руду, а железной киркой — в пять раз. Печь мастерят из четырёх камней,
ставят на землю (B) и у неё плавят руду в слитки (P): на огонь уходит
бревно. Из слитков в мастерской выходят железный топор, железная кирка
и железный меч — перекованные каменные инструменты с бонусом ×5.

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


def _calm_cave(world):
    """Возвращает грот без босса и без Спута со слугами."""
    return next(cave for cave in world.caves
                if "boss" not in cave and "spurt" not in cave)


def _face_cell(world, spot):
    """
    Ставит человечка рядом с клеткой spot и поворачивает к ней лицом.

    Возвращает направление взгляда (drow, dcol) или None, если рядом
    нет свободной проходимой клетки.
    """
    for drow, dcol in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        row, col = spot[0] + drow, spot[1] + dcol
        if not game.map_inside(world.world, row, col):
            continue
        if world.world[row][col] not in game.WALKABLE:
            continue
        if world.pirate_at(row, col) is not None:
            continue
        world.player_row, world.player_col = row, col
        world.facing = (-drow, -dcol)
        return (-drow, -dcol)
    return None


def _place_furnace_ahead(world):
    """Ставит печь на клетку впереди человечка (ровную землю)."""
    row, col = world.player_row, world.player_col
    world.facing = (0, 1)
    if world.world[row][col + 1] not in (game.GRASS, game.SAND):
        world.world[row][col + 1] = game.SAND
    return world.build() is True


def run(session):
    """Проверяет жилы в гротах, добычу руды, печь и железные крафты."""
    print("33. Руда, печь и железо")
    world = game.GameWorld()

    # 1) В каждом гроте есть рудные жилы на непроходимых клетках ORE.
    session.check("в каждом гроте есть рудные жилы",
                  all(len(cave["ores"]) >= 1 for cave in world.caves))
    session.check("жилы стоят на клетках ORE",
                  all(world.caves[i]["world"][spot[0]][spot[1]] == game.ORE
                      for i, cave in enumerate(world.caves)
                      for spot in cave["ores"]))
    session.check("жилы не лежат на кладовых клетках",
                  all(spot not in cave["items"]
                      for cave in world.caves for spot in cave["ores"]))

    # 2) Добыча: кирка выбивает жилу с одного удара, кулаки — надкалывают.
    cave = _calm_cave(world)
    session.check("человечек спустился в грот с жилами",
                  world.enter_cave(*cave["mouth"]) is True)
    session.check("в гроте жилы в руках у человечка",
                  world.ores == cave["ores"])

    ore_spots = sorted(world.ores)
    first = ore_spots[0]
    facing = _face_cell(world, first)
    session.check("рядом с жилой есть место для удара", facing is not None)
    world.inventory = {game.PICKAXE: 1}
    world.attack_ready = True
    session.check("кирка бьёт по жиле", world.attack(*facing) is True)
    session.check("жила выбита с одного удара", first not in world.ores)
    session.check("клетка жилы стала полом грота",
                  world.world[first[0]][first[1]] == game.CAVE)
    session.check("руда в сумке",
                  world.inventory.get(game.ORE_ITEM, 0) == game.ORES_PER_NODE)

    second = ore_spots[1]
    facing = _face_cell(world, second)
    world.inventory = {}                # без оружия — только кулаки
    world.attack_ready = True
    session.check("кулаки по жиле бьют слабее",
                  world.attack(*facing) is True)
    session.check("вторая жила только надколота",
                  world.ores.get(second)
                  == game.ORE_STRENGTH - game.PUNCH_DAMAGE,
                  world.ores.get(second))

    session.check("человечек выбрался из грота",
                  world.leave_cave() is True)
    session.check("на острове жил нет", world.ores == {})

    # 3) Печь: крафт из четырёх камней, установка на землю клавишей B.
    world.inventory = {game.STONE: 4}
    furnace_recipe = next(r for r in game.CRAFT_RECIPES
                          if r["item"] == game.FURNACE_ITEM)
    session.check("печь мастерится из четырёх камней",
                  world.craft(furnace_recipe) is True)
    session.check("печь лежит в сумке",
                  world.inventory.get(game.FURNACE_ITEM, 0) == 1)
    session.check("печь — инструмент мастерской",
                  game.craft_group(game.FURNACE_ITEM) == "инструменты")

    world.reset_game()
    world.inventory = {game.FURNACE_ITEM: 1}
    session.check("печь встаёт на землю по B", _place_furnace_ahead(world))
    session.check("печь из сумки ушла", game.FURNACE_ITEM not in world.inventory)
    row, col = world.player_row, world.player_col
    session.check("в печь не пройти — она непроходима",
                  world.world[row][col + 1] not in game.WALKABLE)

    # 4) Плавка (P): руда + бревно = слиток; без печи, руды и брёвен нельзя.
    world.inventory = {game.ORE_ITEM: 1, game.LOG: 1}
    _press(world, Qt.Key_P)
    session.check("у печи P плавит руду", world.smelting is True)
    session.check("руда ушла в печь",
                  world.inventory.get(game.ORE_ITEM, 0) == 0)
    session.check("бревно ушло на огонь",
                  world.inventory.get(game.LOG, 0) == 0)
    _press(world, Qt.Key_P)
    session.check("вторую плавку сразу не начать", world.smelting is True)
    session.check("слиток вынули из печи",
                  world.finish_smelting() is True
                  and world.inventory.get(game.INGOT, 0) == 1)

    world.reset_game()
    world.inventory = {game.ORE_ITEM: 1, game.LOG: 1}
    _press(world, Qt.Key_P)
    session.check("без печи плавить нечем", world.smelting is None)

    world.inventory = {game.FURNACE_ITEM: 1}
    _place_furnace_ahead(world)
    world.inventory = {game.LOG: 1}
    _press(world, Qt.Key_P)
    session.check("без руды плавить нечего", world.smelting is None)

    world.inventory = {game.ORE_ITEM: 1}
    _press(world, Qt.Key_P)
    session.check("без брёвен огонь под плавку не разжечь",
                  world.smelting is None)

    # 5) Железные крафты: меч из слитков, перековка топора и кирки.
    world.reset_game()
    world.inventory = {game.INGOT: 3, game.STICK: 1}
    sword_recipe = next(r for r in game.CRAFT_RECIPES
                        if r["item"] == game.IRON_SWORD)
    session.check("железный меч мастерится из трёх слитков",
                  world.craft(sword_recipe) is True)
    session.check("меч бьёт сильнее сабли",
                  world.weapon_name() == game.IRON_SWORD
                  and game.WEAPON_DAMAGE[game.IRON_SWORD]
                  > game.WEAPON_DAMAGE[game.SABER])

    world.reset_game()
    world.inventory = {game.INGOT: 2, game.AXE: 1}
    iron_axe_recipe = next(r for r in game.CRAFT_RECIPES
                           if r["item"] == game.IRON_AXE)
    session.check("железный топор — перековка топора",
                  world.craft(iron_axe_recipe) is True
                  and game.AXE not in world.inventory)
    row, col = world.player_row, world.player_col
    world.world[row][col + 1] = game.TREE
    world.trees[(row, col + 1)] = game.TREE_STRENGTH
    world.facing = (0, 1)
    world.attack_ready = True
    session.check("железный топор валит дерево с одного удара",
                  world.attack(0, 1) is True
                  and (row, col + 1) not in world.trees)

    world.reset_game()
    world.inventory = {game.INGOT: 2, game.PICKAXE: 1}
    iron_pick_recipe = next(r for r in game.CRAFT_RECIPES
                            if r["item"] == game.IRON_PICKAXE)
    session.check("железная кирка — перековка кирки",
                  world.craft(iron_pick_recipe) is True)
    row, col = world.player_row, world.player_col
    world.world[row][col + 1] = game.ROCK
    world.rocks[(row, col + 1)] = game.ROCK_STRENGTH
    world.facing = (0, 1)
    world.attack_ready = True
    session.check("железная кирка крошит скалу с одного удара",
                  world.attack(0, 1) is True
                  and (row, col + 1) not in world.rocks)

    # 5б) Кольчуга — доспех из слитков: смягчает каждый удар по человечку.
    world.reset_game()
    world.inventory = {game.INGOT: 4}
    mail_recipe = next(r for r in game.CRAFT_RECIPES
                       if r["item"] == game.CHAINMAIL)
    session.check("кольчуга мастерится из четырёх слитков",
                  world.craft(mail_recipe) is True)
    session.check("кольчуга — доспехи мастерской",
                  game.craft_group(game.CHAINMAIL) == "доспехи")
    world.hurt_player(10, "Тестовый удар.")
    session.check("кольчуга смягчила удар",
                  world.health == game.PLAYER_MAX_HEALTH
                  - (10 - game.ARMOR_BLOCK),
                  world.health)
    session.check("об ударе говорят и кольчугу",
                  "Кольчуга" in world.message, world.message)

    world.reset_game()
    world.hurt_player(10, "Тестовый удар.")
    session.check("без кольчуги удар проходит в полную силу",
                  world.health == game.PLAYER_MAX_HEALTH - 10,
                  world.health)

    # Шлем — второй доспех: броня складывается с кольчугой.
    world.reset_game()
    world.inventory = {game.INGOT: 6}
    mail = next(r for r in game.CRAFT_RECIPES if r["item"] == game.CHAINMAIL)
    helmet = next(r for r in game.CRAFT_RECIPES if r["item"] == game.HELMET)
    session.check("кольчуга и шлем мастерятся вместе",
                  world.craft(mail) is True and world.craft(helmet) is True)
    world.hurt_player(10, "Тестовый удар.")
    session.check("доспехи смягчили удар вместе",
                  world.health == game.PLAYER_MAX_HEALTH
                  - (10 - game.ARMOR_BLOCK - game.HELMET_BLOCK),
                  world.health)
    session.check("о шлеме тоже сказали",
                  "Шлем" in world.message, world.message)

    # 6) Отрисовка: иконки руды, слитка, печи и железного оружия без ошибок.
    before_icons = len(session.paint_errors)
    pixmap = QPixmap(48, 48)
    pixmap.fill()
    painter = QPainter(pixmap)
    for item in (game.ORE_ITEM, game.INGOT, game.FURNACE_ITEM,
                 game.IRON_AXE, game.IRON_PICKAXE, game.IRON_SWORD,
                 game.CHAINMAIL):
        world.draw_inventory_icon(painter, item, 24, 24, 48)
    painter.end()
    session.check("иконки руды и железа рисуются без ошибок",
                  len(session.paint_errors) == before_icons)

    world.reset_game()
    world.inventory = {game.FURNACE_ITEM: 1, game.ORE_ITEM: 1, game.LOG: 1}
    _place_furnace_ahead(world)
    _press(world, Qt.Key_P)
    session.check("печь реально плавит после B и P", world.smelting is True)
    before_final = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("окно с горящей печью рисуется без ошибок",
                  len(session.paint_errors) == before_final)
