# -*- coding: utf-8 -*-
"""
Раздел 37. Пещера Стража: босс на 1000 здоровья и сигнальная ракетница.

В юго-восточной пещере стоит Страж — древний босс с 1000 здоровья
и ударом 15. Пещера отмечена на карте черепом. Победив Стража,
человечек получает сигнальную ракетницу — единственный сигнал,
который видят спасатели: выстрел из неё побеждает в игру. Сигнальный
костёр в лагере больше не спасает.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы.
"""

from PyQt5.QtGui import QPixmap

import island_survival_map as game


def _guard_cave(world):
    """Возвращает пещеру Стража."""
    return next(cave for cave in world.caves
                if cave.get("boss", {}).get("kind") == "guard")


def run(session):
    """Проверяет босса Стража, ракетницу и отказ костра."""
    print("37. Пещера Стража")
    world = game.GameWorld()

    # 1) Страж стоит в своей пещере: 1000 здоровья, урон 15.
    cave = _guard_cave(world)
    boss = cave["boss"]
    session.check("Страж стоит в пещере", boss is not None)
    session.check("у Стража 1000 здоровья",
                  boss["health"] == game.GUARD_BOSS_HEALTH == 1000)
    session.check("удар Стража — 15",
                  boss["damage"] == game.GUARD_BOSS_DAMAGE == 15)
    session.check("Страж хранит сигнальную ракетницу",
                  boss["drops"] == game.FLARE_GUN)

    # 2) Босс бьёт на 15, когда человечек подходит вплотную.
    session.check("человечек спустился в пещеру Стража",
                  world.enter_cave(*cave["mouth"]) is True)
    world.player_row, world.player_col = boss["row"], boss["col"] - 2
    world.step_in_cave(boss["row"], boss["col"] - 1)   # шаг вплотную
    session.check("Страж ударил на 15",
                  world.health == game.PLAYER_MAX_HEALTH
                  - game.GUARD_BOSS_DAMAGE,
                  world.health)

    # 2б) Страж движется: за тики он сокращает дистанцию до человечка.
    world.player_row, world.player_col = 11, 8
    start_dist = game.manhattan((boss["row"], boss["col"]),
                                (world.player_row, world.player_col))
    world.on_pirate_timer()
    world.on_pirate_timer()
    moved_dist = game.manhattan((boss["row"], boss["col"]),
                                (world.player_row, world.player_col))
    session.check("Страж гонится за человечком",
                  moved_dist < start_dist, (start_dist, moved_dist))
    session.check("Страж идёт по клеткам грота",
                  world.world[boss["row"]][boss["col"]] in game.WALKABLE)

    # 2в) Догнав, Страж бьёт на 15 своим ходом.
    world.player_row, world.player_col = boss["row"], boss["col"] - 1
    world.health = game.PLAYER_MAX_HEALTH
    world.on_pirate_timer()
    session.check("догнав, Страж бьёт на 15",
                  world.health == game.PLAYER_MAX_HEALTH
                  - game.GUARD_BOSS_DAMAGE,
                  world.health)
    session.check("о погоне сказали в сообщении",
                  "Страж" in world.message, world.message)

    # 3) Бой затяжной: босс держит 1000, падает от большого урона
    # и роняет ракетницу.
    world.facing = (0, 1)
    world.attack_ready = True
    world.attack(0, 1)      # обычный удар в Стража
    session.check("Страж держит удар",
                  boss["health"] == game.GUARD_BOSS_HEALTH
                  - game.PUNCH_DAMAGE,
                  boss["health"])
    session.check("Страж не отступил", world.cave_boss() is boss)

    world.hit_pirate(boss, boss["row"], boss["col"], damage=1000)
    session.check("Страж повержен", world.cave_boss() is None)
    session.check("на месте Стража лежит ракетница",
                  world.items.get((boss["row"], boss["col"]))
                  == game.FLARE_GUN)
    world.player_row, world.player_col = boss["row"], boss["col"]
    world.pick_up()
    session.check("ракетница в сумке",
                  world.inventory.get(game.FLARE_GUN) == 1)

    # 4) Выстрел из ракетницы — победа.
    session.check("ракетница побеждает",
                  world.use_item(game.FLARE_GUN) is True
                  and world.game_over and world.won
                  and world.win_reason == game.WIN_FLARE_GUN)
    session.check("для ракетницы есть заголовок победы",
                  world.win_reason in game.WIN_TITLES)

    # 5) Сигнальный костёр больше не спасает.
    world.reset_game()
    world.player_row, world.player_col = game.home_spot(6, 7)
    world.inventory = {game.LOG: 10}
    session.check("костёр больше не побеждает",
                  world.build() is False and world.won is False)
    session.check("костёр отправляет за ракетницей",
                  "ракетниц" in world.message, world.message)
    session.check("побега через костёр больше нет",
                  not hasattr(game, "WIN_FIRE")
                  and not hasattr(world, "build_signal_fire"))

    # 6) Отрисовка: пещера Стража с боссом и карта с черепом — без ошибок.
    world.reset_game()
    world.enter_cave(*cave["mouth"])
    before_cave = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("Страж рисуется без ошибок",
                  len(session.paint_errors) == before_cave)
    world.leave_cave()
    world.inventory = {game.MAP: 1}
    world.toggle_map()
    before_map = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("карта с черепом Стража рисуется без ошибок",
                  len(session.paint_errors) == before_map)

    # 7) Дроп не пропадает: если клетка побеждённого врага занята
    #    другим предметом, добыча ложится на соседнюю свободную.
    world.reset_game()
    spot = next((r, c) for r in range(len(world.world))
                for c in range(len(world.world[0]))
                if world.world[r][c] in game.WALKABLE)
    world.items[spot] = game.BANANA
    world.drop_item(spot[0], spot[1], game.FLARE_GUN)
    dropped = [cell for cell, item in world.items.items()
               if item == game.FLARE_GUN]
    session.check("добыча легла рядом с занятой клеткой",
                  len(dropped) == 1 and dropped[0] != spot
                  and max(abs(dropped[0][0] - spot[0]),
                          abs(dropped[0][1] - spot[1])) <= 3, dropped)

    # 8) Бой без паузы: два удара подряд оба проходят.
    world.reset_game()
    pirate = world.pirates[0]
    world.player_row, world.player_col = pirate["row"], pirate["col"] - 1
    before = pirate["health"]
    world.attack(0, 1)
    world.attack(0, 1)
    session.check("два удара подряд без «замаха»",
                  pirate["health"] <= before - 2 * game.PUNCH_DAMAGE
                  or pirate["health"] <= 0,
                  (before, pirate["health"]))
