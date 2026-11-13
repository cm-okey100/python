# -*- coding: utf-8 -*-
"""
Раздел 26. Пещеры — отдельные локации с кладом.

Копьё и саблю пираты спрятали в пещерах дальних островов. Человечек
рубит лес, сколачивает плот, плывёт к острову с пещерой, шагает в тёмный
грот — и попадает в отдельную локацию: рисуется карта самой пещеры,
и по гроту он ходит уже за кладом. Клад лежит в глубине пещеры, а наружу
ведёт лестница: шаг на неё возвращает человечка на тот же остров.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
Заодно он пользуется человечком-ходоком из tests/part_journey.py.
"""

import island_survival_map as game

from PyQt5.QtCore import Qt

from tests.part_journey import Journey, gate_on_island, home_shore


def treasure_cave(world, item):
    """Ищет пещеру, в гроте которой спрятан предмет."""
    for cave in world.caves:
        if item in cave["items"].values():
            return cave
    return None


def treasure_spot(cave, item):
    """Возвращает клетку грота, на которой лежит предмет."""
    for spot, found in cave["items"].items():
        if found == item:
            return spot
    return None


def outside_mouth(world, cave):
    """
    Ищет, откуда человечек шагнёт в пещеру.

    Возвращает пару (клетка снаружи, клетка грота): с клетки снаружи
    человечек делает шаг в темноту — и переносится в пещеру.
    """
    for spot in sorted(cave["cells"]):
        for tile in game.neighbor_tiles(world.world, *spot):
            if tile not in cave["cells"]:
                return tile, spot
    return None, None


def run(session):
    """Прогоняет раздел 26: плавание к пещере, грот-локация и клад."""

    print("26. Пещеры — отдельные локации с кладом")
    journey = Journey(session)
    world = journey.world

    saber_cave = treasure_cave(world, game.SABER)
    session.check("сабля спрятана в пещере", saber_cave is not None,
          saber_cave is not None and saber_cave["mouth"])
    saber_depth = game.cave_depths(saber_cave["world"], saber_cave["entry"])
    saber_spot = treasure_spot(saber_cave, game.SABER)
    session.check("сабля лежит в глубине грота",
          saber_depth.get(saber_spot, 0) >= 8,
          (saber_spot, saber_depth.get(saber_spot)))

    island = next((island for island in game.land_islands(world.world)
                   if saber_cave["mouth"] in island), None)
    session.check("до острова с пещерой пешком не дойти",
          island is not None
          and island.isdisjoint(game.reachable_tiles(world.world, game.START)))

    # Вход в пещеру: любая клетка грота на карте архипелага ведёт в ту же пещеру
    outside, mouth = outside_mouth(world, saber_cave)
    session.check("в пещеру есть вход снаружи", outside is not None, (outside, mouth))
    session.check("все клетки входа ведут в один и тот же грот",
          all(game.cave_at(world.caves, *spot) is saber_cave
              for spot in saber_cave["cells"]))

    # Плот: топор из лагеря, восемь брёвен и берег
    axe_spot = next((r, c) for r, c, weapon in game.WEAPON_SPOTS
                    if weapon == game.AXE)
    session.check("человечек взял топор в лагере", journey.walk(axe_spot) is True)
    session.check("лес заготовлен на плот",
          journey.chop_until(game.RAFT_LOGS) is True, world.logs_in_inventory())

    beach, raft_cell = home_shore(world)
    session.check("человечек дошёл до берега", journey.walk(beach) is True)
    world.facing = (raft_cell[0] - beach[0], raft_cell[1] - beach[1])
    session.check("плот собран", world.build() is True, world.message)
    session.check("человечек взошёл на плот",
          journey.step(raft_cell) is True and world.on_raft is True)

    # Плывём к острову с пещерой
    landing, water_cell = gate_on_island(world, island)
    session.check("у острова с пещерой есть причал",
          landing is not None and water_cell is not None, (landing, water_cell))
    session.check("человечек доплыл до острова с пещерой",
          journey.sail(water_cell) is True, journey.position())
    session.check("человечек сошёл на берег", journey.step(landing) is True)
    session.check("человечек дошёл до входа в пещеру",
          journey.walk_avoiding_caves(outside) is True, outside)

    # Вход в грот — это переход в отдельную локацию
    island_world = world.world
    island_pirates = world.pirates
    session.check("шаг в тёмный грот переносит в пещеру",
          journey.step(mouth) is True and world.in_cave is True, world.message)
    session.check("в пещере рисуется карта самой пещеры",
          world.world is saber_cave["world"] and world.world is not island_world)
    session.check("человечек оказался в гроте у самого выхода",
          journey.position() == saber_cave["entry"], journey.position())
    session.check("в гроте темно, но слышен блеск клада",
          "пещер" in world.message and "темно" in world.message, world.message)
    session.check("в пещеру не спускаются ни пираты, ни плот",
          world.pirates == [] and world.trees == {} and world.on_raft is False)

    # Клавиши работают и в гроте: человечек ходит по пещере пешком,
    # а пираты, оставшиеся на острове, стоят и ждут его снаружи
    before = journey.position()
    session.press(Qt.Key_Down)
    session.check("стрелка ведёт человечка по гроту",
          journey.position() == (before[0] + 1, before[1]) and world.in_cave is True,
          journey.position())

    island_pirate = {"row": 2, "col": 10, "health": game.PIRATE_HEALTH}
    world.pirates = [dict(island_pirate)]
    world.on_pirate_timer()
    session.check("пираты ждут на острове, пока человечек в пещере",
          (world.pirates[0]["row"], world.pirates[0]["col"])
          == (island_pirate["row"], island_pirate["col"])
          and world.health == game.PLAYER_MAX_HEALTH, world.pirates)

    # Клад ищем до похода за саблей: маршрут к кладу может пролегать
    # через клетки с бананами, и по дороге они уже попадают в сумку
    bananas = sorted(spot for spot, item in saber_cave["items"].items()
                     if item == game.BANANA)
    session.check("в гроте спрятаны и бананы", bool(bananas), bananas)

    session.check("человечек прошёл по гроту к сабле",
          journey.walk_in_cave(saber_spot) is True, journey.position())
    session.check("сабля из клада попала в сумку",
          world.inventory.get(game.SABER) == 1, world.inventory)
    session.check("в руках теперь сабля — самое сильное оружие",
          world.weapon_name() == game.SABER, world.weapon_name())

    session.check("человечек собрал бананы в глубине грота",
          bananas and journey.walk_in_cave(bananas[0]) is True
          and world.inventory.get(game.BANANA, 0) >= 1, world.inventory)

    # Обратно на остров: человечек подходит к лестнице и шагает на неё
    ladder = game.neighbor_tiles(saber_cave["world"], *saber_cave["exit"],
                                 tiles={game.CAVE})[0]
    session.check("человечек вернулся к лестнице",
          journey.walk_in_cave(ladder) is True, journey.position())
    session.check("шаг на лестницу выводит из пещеры на остров",
          journey.step(saber_cave["exit"]) is True and world.in_cave is False,
          world.message)
    session.check("человечек снова на том же острове, у того же входа",
          journey.position() == mouth, journey.position())
    session.check("карта архипелага вернулась на место",
          world.world is island_world and world.pirates is island_pirates)
    session.check("плот ждёт там же, где человечек его оставил",
          world.world[world.raft_spot[0]][world.raft_spot[1]] == game.RAFT,
          world.raft_spot)
    session.check("клад остался в сумке и после выхода из грота",
          world.inventory.get(game.SABER) == 1
          and world.inventory.get(game.BANANA, 0) >= 1, world.inventory)
    session.check("забранный из грота клад там больше не лежит",
          game.SABER not in saber_cave["items"].values()
          and bananas[0] not in saber_cave["items"], saber_cave["items"])

    # Клавиши R больше нет, но reset_game по-прежнему собирает мир заново:
    # игра начинается заново на острове
    world.enter_cave(*saber_cave["mouth"])
    world.reset_game()
    session.check("reset_game из пещеры начинает игру заново на острове",
          world.in_cave is False
          and world.world is not saber_cave["world"]
          and world.health == game.PLAYER_MAX_HEALTH
          and world.caves is not None, world.world is saber_cave["world"])
