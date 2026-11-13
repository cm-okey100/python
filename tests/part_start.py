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
          len(session.world.pirates) >= len(game.PIRATE_SPOTS), session.world.pirates)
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
    session.check("плот дороже огня под котелок",
          game.RAFT_LOGS > game.COOK_LOGS)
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
    session.check("островов стало ещё больше: не меньше восьми",
          len(islands) >= 8, len(islands))
    session.check("до дальних островов пешком не дойти",
          len(far_islands) >= 3
          and all(island.isdisjoint(foot) for island in far_islands),
          len(far_islands))
    session.check("а на плоту до них доплывают",
          all(any(tile in boat for tile in island) for island in far_islands))
    session.check("плотом открыто больше клеток, чем пешком", len(boat) > len(foot),
          (len(foot), len(boat)))

    print("2.1. Пещеры: отдельные локации с кладом")
    chambers = game.cave_chambers(session.world.world)
    session.check("на карте есть пещеры", len(chambers) >= 4, len(chambers))
    session.check("пещер на панели столько же, сколько на карте",
          session.world.cave_count == len(chambers), session.world.cave_count)
    session.check("клетки пещер проходимы: в грот спускаются пешком",
          game.CAVE in game.WALKABLE)
    session.check("пещеры считаются сушей, поэтому острова не распались",
          all(any(tile in island for island in islands)
              for chamber in chambers for tile in chamber))
    session.check("каждая пещера целиком лежит на одном острове",
          all(sum(1 for island in islands if tile in island) == 1
              for chamber in chambers for tile in chamber))
    session.check("в каждую пещеру есть вход снаружи",
          all(any(tile not in chamber
                  for spot in chamber
                  for tile in game.neighbor_tiles(session.world.world, *spot))
              for chamber in chambers))

    # Пещера — это отдельная локация: в мире у каждой пещеры своя карта
    # грота, а клад лежит внутри неё, а не на карте архипелага
    caves = session.world.caves
    session.check("каждая пещера — отдельная локация со своей картой",
          len(caves) == len(chambers)
          and all(cave["world"] is not session.world.world for cave in caves),
          len(caves))
    session.check("карта грота меньше карты архипелага и видна в окне целиком",
          all(len(cave["world"]) <= game.VIEW_ROWS
              and len(cave["world"][0]) <= game.VIEW_COLS for cave in caves),
          [(len(cave["world"]), len(cave["world"][0])) for cave in caves])
    session.check("грот собран из пола, глухих скал, лестницы и рудных жил",
          all({tile for row in cave["world"] for tile in row}
              <= {game.CAVE, game.CAVE_WALL, game.CAVE_EXIT, game.ORE}
              for cave in caves))
    session.check("в каждом гроте есть своя лестница на выход",
          all(cave["exit"] is not None
              and cave["world"][cave["exit"][0]][cave["exit"][1]] == game.CAVE_EXIT
              for cave in caves))
    session.check("человек появляется в гроте рядом с выходом",
          all(game.manhattan(cave["entry"], cave["exit"]) == 1
              for cave in caves), [cave["entry"] for cave in caves])

    cave_loot = {cave["mouth"]: sorted(cave["items"].values()) for cave in caves}
    session.check("клад лежит внутри пещер", len(cave_loot) >= 4, cave_loot)
    session.check("на клетках пещер карты архипелага клада больше нет",
          all(session.world.world[spot[0]][spot[1]] != game.CAVE
              for spot in session.world.items),
          [spot for spot in session.world.items
           if session.world.world[spot[0]][spot[1]] == game.CAVE])

    depths = [game.cave_depths(cave["world"], cave["entry"]) for cave in caves]
    floor = [{(r, c) for r, row in enumerate(cave["world"])
              for c, tile in enumerate(row) if tile == game.CAVE}
             for cave in caves]
    session.check("весь грот можно обойти пешком",
          all(depth.keys() >= tiles for depth, tiles in zip(depths, floor)))
    session.check("клад спрятан в глубине грота, а не у выхода",
          all(depth.get(spot, 0) >= 8
              for cave, depth in zip(caves, depths) for spot in cave["items"]),
          [min(depth[spot] for spot in cave["items"])
           for cave, depth in zip(caves, depths)])
    session.check("в каждом гроте есть и еда, и оружие",
          all(any(item == game.BANANA for item in cave["items"].values())
              for cave in caves)
          and len([item for cave in caves for item in cave["items"].values()
                   if item in game.WEAPON_DAMAGE]) >= 2,
          cave_loot)
    session.check("до каждой пещеры доплывают на плоту",
          all(tile in boat for cave in caves for tile in cave["cells"]))
    session.check("пещеры есть не только на домашнем острове",
          any(any(tile not in islands[0] for tile in cave["cells"])
              for cave in caves), [cave["mouth"] for cave in caves])
    # Новое: на домашнем острове теперь есть свой грот с Спут-боссом.
    session.check("на домашнем острове есть банановый грот со Спустом",
          any(any(tile in islands[0] for tile in cave["cells"])
              and cave.get("spurt") and any(item == game.BANANA
                  for item in cave["items"].values())
              for cave in caves),
          [cave["mouth"] for cave in caves if cave.get("spurt")])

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
    pirate_island = next((island for island in islands if start_position in island),
                         None)
    session.check("пират дальнего острова стоит на суше", pirate_island is not None,
          start_position)
    step = game.patrol_step(session.world.world, start_position, {session.player})
    session.check("патрульный шаг ведёт на проходимую клетку",
          step in game.neighbor_tiles(session.world.world, *start_position), step)
    session.world.pirates = [dict(far_pirate)]
    session.world.on_pirate_timer()
    moved = (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
    session.check("пират вне радиуса обнаружения бродит",
          game.manhattan(moved, start_position) == 1, moved)
    session.check("пират дальнего острова остаётся на своём острове",
          moved in pirate_island, moved)
