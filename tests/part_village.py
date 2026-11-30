# -*- coding: utf-8 -*-
"""
Раздел 36. Деревня жителей: хижины, мирные жители и торговля.

На северо-восточном острове стоят три хижины и живут трое жителей.
Жители мирные: по ним не бьют, пираты на них не охотятся, а сами они
просто бродят возле домов. С каждым жителем свой обмен из таблицы
VILLAGE_TRADES — торговля клавишей T лицом к жителю.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы.
"""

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


def _stand_before(world, villager):
    """Ставит человечка рядом с жителем и поворачивает к нему лицом."""
    world.player_row = villager["row"]
    world.player_col = villager["col"] - 1
    world.facing = (0, 1)


def run(session):
    """Проверяет деревню, торговлю, мирность жителей и сохранение."""
    print("36. Деревня жителей")
    world = game.GameWorld()

    # 1) Хижины стоят на месте и непроходимы, остров при них цел.
    huts = [game.home_spot(3, 38), game.home_spot(3, 39),
            game.home_spot(5, 37)]
    session.check("три хижины стоят в деревне",
                  all(world.world[r][c] == game.HUT for r, c in huts),
                  [world.world[r][c] for r, c in huts])
    session.check("в хижину не пройти",
                  all(world.world[r][c] not in game.WALKABLE
                      for r, c in huts))
    islands = game.land_islands(world.world)
    session.check("хижины не разломали остров на части",
                  any(hut in island for hut in huts for island in islands))

    # 2) Трое жителей у домов, у каждого свой обмен.
    session.check("в деревне трое жителей",
                  len(world.villagers) == len(game.VILLAGER_SPOTS))
    session.check("жители стоят на проходимых клетках",
                  all(world.world[v["row"]][v["col"]] in game.WALKABLE
                      for v in world.villagers))
    session.check("у каждого жителя свой обмен",
                  len({v["trade"] for v in world.villagers})
                  == len(game.VILLAGE_TRADES))

    # 3) Жители мирные: удар не проходит, торговля — вместо боя.
    villager = world.villagers[0]
    _stand_before(world, villager)
    world.attack_ready = True
    session.check("по жителю не бьют",
                  world.attack(0, 1) is False
                  and "не бьют" in world.message, world.message)
    session.check("житель остался цел и на месте",
                  world.villagers[0] == villager)
    session.check("через жителя не проходят",
                  world.try_move(0, 1) is False)

    # 4) Торговля: у жителей покупают только за слитки.
    trade = game.VILLAGE_TRADES[villager["trade"]]
    session.check("все обмены в деревне — за слитки",
                  all(list(t["give"]) == [game.INGOT]
                      for t in game.VILLAGE_TRADES),
                  game.VILLAGE_TRADES)
    world.inventory = {}
    _press(world, Qt.Key_T)
    session.check("без слитков обмена нет",
                  "Не хватает" in world.message, world.message)
    world.inventory = {game.INGOT: 1}
    _press(world, Qt.Key_T)
    session.check("T меняет слиток на товар",
                  world.inventory.get(game.PATRON, 0)
                  == trade["get"][game.PATRON]
                  and game.INGOT not in world.inventory,
                  world.inventory)
    session.check("житель остался ждать нового обмена",
                  world.villagers[0] == villager)

    # 5) Жители бродят возле деревни и не расходятся.
    # Человечка уводим домой: рядом с деревней стережёт пират,
    # а бродьбу жителей нужно смотреть без боя.
    world.player_row, world.player_col = game.START
    world.health = game.PLAYER_MAX_HEALTH
    for _ in range(20):
        world.on_pirate_timer()
    positions = [(v["row"], v["col"]) for v in world.villagers]
    session.check("жители не выходят за пределы деревни",
                  all(game.manhattan(pos, game.VILLAGE_CENTER)
                      <= game.VILLAGE_RADIUS for pos in positions),
                  positions)
    session.check("жители не наступают друг на друга",
                  len(positions) == len(set(positions)), positions)
    session.check("жители остались целы — никто на них не охотится",
                  len(world.villagers) == len(game.VILLAGER_SPOTS)
                  and all("trade" in v for v in world.villagers))

    # 6) Жители переживают сохранение и загрузку.
    tmp = tempfile.mkdtemp()
    saves.SAVE_DIR = tmp
    saves.SAVE_PATH = os.path.join(tmp, "savegame.json")
    moved = world.villagers[0]
    moved["row"] += 1
    _press(world, Qt.Key_P)
    world.reset_game()
    _press(world, Qt.Key_F9)
    loaded = world.villagers[0]
    session.check("жители вернулись с позициями и обменами",
                  loaded["row"] == moved["row"]
                  and loaded["col"] == moved["col"]
                  and loaded["trade"] == moved["trade"],
                  (loaded, moved))

    # 7) Отрисовка: деревня с хижинами и жителями рисуется без ошибок.
    world.player_row, world.player_col = game.VILLAGE_CENTER
    before_final = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("деревня рисуется без ошибок",
                  len(session.paint_errors) == before_final)

    # 8) Деревня отмечена на карте домиками.
    world.inventory = {game.MAP: 1}
    world.toggle_map()
    before_map = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("карта с домиками деревни рисуется без ошибок",
                  len(session.paint_errors) == before_map)
