# -*- coding: utf-8 -*-
"""
Разделы 1-2. Стартовое состояние, карта-архипелаг и патрули пиратов.

Проверяем, что человечек появляется на стартовой клетке
с полным здоровьем, предметы лежат на карте, карта больше
окна и состоит из нескольких островов (до дальних добираются
только на плоту), а пираты стоят далеко от старта и бродят
по своему острову, пока не заметили человечка.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def run(session):
    """Прогоняет разделы 1-2: старт игры, карта и патрули пиратов."""

    print("1. Стартовое состояние")
    session.check("человечек на стартовой клетке", session.player == game.find_start(session.world.world))
    session.check("старт задан в config и лежит на проходимой клетке",
          session.player == game.START
          and session.world.world[game.START[0]][game.START[1]] in game.WALKABLE,
          game.START)
    session.check("здоровье 100", session.world.health == game.PLAYER_MAX_HEALTH)
    session.check("пираты расставлены по карте",
          len(session.world.pirates) == len(game.PIRATE_SPOTS), session.world.pirates)
    session.check("все пираты далеко от старта",
          all(game.manhattan((p["row"], p["col"]), session.player) >= game.PIRATE_SPAWN_DISTANCE
              for p in session.world.pirates))
    session.check("оружие лежит на карте",
          len([i for i in session.world.items.values() if i in game.WEAPON_DAMAGE])
          == len(game.WEAPON_SPOTS))
    axe_spot = next((r, c) for r, c, weapon in game.WEAPON_SPOTS if weapon == game.AXE)
    session.check("топор лежит в лагере", session.world.items.get(axe_spot) == game.AXE)
    session.check("на острове хватает деревьев на плот",
          len(session.world.trees) * game.LOGS_PER_TREE >= game.RAFT_LOGS)
    session.check("плот дороже костра", game.RAFT_LOGS > game.SIGNAL_FIRE_LOGS)
    session.check("кулаки дают 4 урона",
          session.world.attack_damage() == game.PUNCH_DAMAGE and session.world.weapon_name() == "кулаки")
    session.check("таймер пиратов запущен", session.world.pirate_timer.isActive())

    print("2. Карта — архипелаг: острова, камера и патрули пиратов")
    map_rows = len(session.world.world)
    map_cols = max(len(row) for row in session.world.world)
    session.check("все строки карты одной длины",
          len({len(row) for row in session.world.world}) == 1,
          {len(row) for row in session.world.world})
    session.check("карта больше окна по обеим сторонам",
          map_rows > game.VIEW_ROWS and map_cols > game.VIEW_COLS,
          (map_rows, map_cols))
    session.check("карта выросла: строк больше, чем было в одной экранной карте",
          map_rows * map_cols > game.VIEW_ROWS * game.VIEW_COLS,
          (map_rows, map_cols))

    islands = game.land_islands(session.world.world)
    session.check("на карте несколько островов", len(islands) >= 4, len(islands))
    session.check("островов на карте столько же, сколько показано на панели",
          session.world.island_count == len(islands))

    foot = game.reachable_tiles(session.world.world, session.player)
    boat = game.reachable_by_boat(session.world.world, session.player)
    far_islands = [island for island in islands if island.isdisjoint(foot)]
    session.check("стартовая клетка — на самом большом острове",
          session.player in islands[0], sorted(islands[0])[:3])
    session.check("до дальних островов пешком не дойти",
          len(far_islands) >= 3
          and all(island.isdisjoint(foot) for island in far_islands),
          len(far_islands))
    session.check("а на плоту до них доплывают",
          all(any(tile in boat for tile in island) for island in far_islands))
    session.check("плотом открыто больше клеток, чем пешком", len(boat) > len(foot),
          (len(foot), len(boat)))

    far_spots = [spot for spot in list(game.BANANA_SPOTS) + list(game.FISH_SPOTS)
                 if spot not in foot]
    session.check("на дальних островах есть еда: туда и плывут",
          len(far_spots) >= 6, len(far_spots))
    session.check("до всей еды можно добраться пешком или на плоту",
          all(spot in boat for spot in list(game.BANANA_SPOTS) + list(game.FISH_SPOTS)),
          [spot for spot in list(game.BANANA_SPOTS) + list(game.FISH_SPOTS)
           if spot not in boat])
    session.check("рыба на дальних берегах тоже у самой воды",
          all(game.sea_neighbors(session.world.world, *spot)
              for spot in game.FISH_SPOTS))

    print("Пираты патрулируют свой остров")
    game.random.seed(1)
    home_pirates = [p for p in session.world.pirates
                    if (p["row"], p["col"]) in foot]
    session.check("на домашнем острове есть пираты", len(home_pirates) >= 1, home_pirates)
    far_pirate = max(session.world.pirates,
                     key=lambda p: game.manhattan((p["row"], p["col"]), session.player))
    start_position = (far_pirate["row"], far_pirate["col"])
    step = game.patrol_step(session.world.world, start_position, {session.player})
    session.check("патрульный шаг ведёт на проходимую клетку",
          step in game.neighbor_tiles(session.world.world, *start_position), step)
    session.world.pirates = [dict(far_pirate)]
    session.world.on_pirate_timer()
    moved = (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
    session.check("пират вне радиуса обнаружения бродит",
          game.manhattan(moved, start_position) == 1, moved)
    session.check("пират дальнего острова остаётся на своём острове",
          moved in game.land_islands(session.world.world)[1]
          or moved in game.land_islands(session.world.world)[2]
          or moved in game.land_islands(session.world.world)[3],
          moved)
