# -*- coding: utf-8 -*-
"""
Раздел 27. Автогенерация островов и пещер и растущая карта.

Домашний архипелаг нарисован вручную, а всё вокруг него собирает
генератор: у каждого чанка свой генератор случайных чисел, поэтому
острова, пальмы, бананы, рыба, пираты и пещеры встают на одни и те же
места при каждом запуске игры. А ещё карта растёт: когда человечек
подходит к южному или восточному краю открытого мира, генератор
приписывает новые чанки — чем дальше заходит человечек, тем больше
карта, и на новых островах снова есть и еда, и пещеры с кладом.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import Qt

import island_survival_map as game


def walk_in_cave(world, target, limit=200):
    """
    Ведёт человечка по гроту к клетке, обходя лестницу на выход.

    Если цель — не лестница, она считается глухой скалой: иначе
    человечек вышел бы из пещеры раньше времени. Идти на саму лестницу
    можно: тогда шаг на неё и выводит на остров.
    """
    view = [row[:] for row in world.world]
    exit_spot = world.cave["exit"] if world.cave else None
    if exit_spot is not None and target != exit_spot:
        view[exit_spot[0]][exit_spot[1]] = game.CAVE_WALL

    for _ in range(limit):
        here = (world.player_row, world.player_col)
        if here == target:
            return True

        step = game.next_step_towards(view, here, target)
        if step is None:
            return False
        if not world.try_move(step[0] - here[0], step[1] - here[1]):
            return False

    return (world.player_row, world.player_col) == target


def island_is_walkable(world, island):
    """Правда ли по острову можно обойти пешком все его клетки."""
    walkable_here = {spot for spot in island
                     if world[spot[0]][spot[1]] in game.WALKABLE}
    if not walkable_here:
        return True

    reached = game.reachable_tiles(world, min(walkable_here))
    return reached & walkable_here == walkable_here


def cave_is_walkable(cave):
    """Правда ли весь грот пещеры можно обойти пешком от входа."""
    floor = {(row, col) for row, line in enumerate(cave["world"])
             for col, tile in enumerate(line) if tile == game.CAVE}
    return game.reachable_tiles(cave["world"], cave["entry"]) & floor == floor


def run(session):
    """Прогоняет раздел 27: генератор островов и пещер и рост карты."""

    print("27. Автогенерация островов и пещер и растущая карта")
    session.world.reset_game()
    world = session.world.world

    # 1. Карта собрана из чанков: домашний архипелаг лежит в своих чанках,
    # а вокруг него генератор уже насыпал островов с запасом
    rows, cols = len(world), len(world[0])
    session.check("карта состоит из целых чанков генератора",
          rows % game.CHUNK_SIZE == 0 and cols % game.CHUNK_SIZE == 0,
          (rows, cols))
    session.check("домашний архипелаг лежит не в углу карты: к северу "
                  "и западу тоже есть мир",
          game.HOME_ROW > 0 and game.HOME_COL > 0
          and rows > game.HOME_ROW + game.HOME_HEIGHT
          and cols > game.HOME_COL + game.HOME_WIDTH,
          (game.HOME_ROW, game.HOME_COL))
    session.check("старт человечка — на домашнем архипелаге",
          game.in_home(*session.player), session.player)

    islands = game.land_islands(world)
    home_islands = [island for island in islands
                    if any(game.in_home(*spot) for spot in island)]
    wild_islands = [island for island in islands if island not in home_islands]
    home_tiles = {spot for island in home_islands for spot in island}
    session.check("кроме домашних островов генератор насыпал свои",
          len(wild_islands) >= 8, len(wild_islands))
    session.check("сгенерированные острова меньше домашних",
          max(len(island) for island in wild_islands)
          < max(len(island) for island in home_islands),
          (max(len(island) for island in wild_islands),
           max(len(island) for island in home_islands)))
    session.check("сгенерированные острова не слиплись с домашними",
          all(island.isdisjoint(home_tiles) for island in wild_islands))
    session.check("по каждому сгенерированному острову можно обойти пешком",
          all(island_is_walkable(world, island) for island in wild_islands),
          [min(island) for island in wild_islands
           if not island_is_walkable(world, island)])

    # 2. У каждого сгенерированного острова есть всё для выживания,
    # и всё это генератор записал в план своего чанка
    plans = [plan for plan in game.world_plans(world)
             if plan["island"] and not game.in_home(*plan["island"][0])]
    session.check("у каждого сгенерированного острова есть план чанка",
          len(plans) == len(wild_islands), (len(plans), len(wild_islands)))
    session.check("на каждом сгенерированном острове растут пальмы",
          all(len(plan["trees"]) >= game.ISLAND_TREES for plan in plans),
          [len(plan["trees"]) for plan in plans])
    session.check("под пальмами лежат бананы",
          all(any(session.world.items.get(spot) == game.BANANA
                  for spot in plan["bananas"]) for plan in plans))
    session.check("на сгенерированных берегах валяется рыба",
          all(any(session.world.items.get(spot) == game.FISH
                  for spot in plan["fish"]) for plan in plans))
    wild_pirates = [pirate for pirate in session.world.pirates
                    if not game.in_home(pirate["row"], pirate["col"])]
    session.check("сгенерированные острова стерегут свои пираты",
          len(wild_pirates) >= 1, len(wild_pirates))
    session.check("пираты генератора далеко от старта человечка",
          all(game.manhattan((pirate["row"], pirate["col"]), game.START)
              >= game.PIRATE_SPAWN_DISTANCE for pirate in wild_pirates))


    # 3. Пещеры генератора — тоже отдельные локации с кладом в глубине
    caves = session.world.caves
    wild_caves = [cave for cave in caves if not game.in_home(*cave["mouth"])]
    session.check("генератор выкопал пещеры и на своих островах",
          len(wild_caves) >= 3, len(wild_caves))
    session.check("гроты генератора видны в окне целиком",
          all(len(cave["world"]) <= game.VIEW_ROWS
              and len(cave["world"][0]) <= game.VIEW_COLS
              for cave in wild_caves))
    session.check("гроты генератора выкопаны генератором, а не по схеме",
          all(cave["world"] != game.build_cave_map() for cave in wild_caves),
          [cave["mouth"] for cave in wild_caves])
    session.check("гроты генератора не похожи друг на друга",
          len({tuple(map(tuple, cave["world"])) for cave in wild_caves})
          == len(wild_caves))
    session.check("весь грот генератора можно обойти пешком",
          all(cave_is_walkable(cave) for cave in wild_caves),
          [cave["mouth"] for cave in wild_caves if not cave_is_walkable(cave)])
    session.check("в каждой пещере генератора есть банан",
          all(any(item == game.BANANA for item in cave["items"].values())
              for cave in wild_caves))
    session.check("клад в гротах генератора лежит в глубине",
          all(game.cave_depths(cave["world"], cave["entry"]).get(spot, 0)
              >= game.CAVE_MIN_DEPTH
              for cave in wild_caves for spot in cave["items"]),
          [cave["mouth"] for cave in wild_caves
           if any(game.cave_depths(cave["world"],
                                   cave["entry"]).get(spot, 0)
                  < game.CAVE_MIN_DEPTH for spot in cave["items"])])

    # 4. Мир повторяем: с тем же зерном карта собирается та же самая,
    # а с другим зерном — уже другая
    again = game.build_world(game.WORLD_SEED)
    session.check("с тем же зерном генератор собирает тот же мир",
          again == world and game.world_plans(again) == game.world_plans(world))
    other = game.build_world(game.WORLD_SEED + 1)
    session.check("с другим зерном мир получается другим",
          any(tile != world[row][col]
              for row, col, tile in game.map_cells(other)
              if not game.in_home(row, col)))

    # 5. Карта растёт: уводим человечка к южному и восточному краю мира
    session.world.reset_game()
    session.world.pirates = []
    world = session.world.world
    bottom = world.row0 + len(world)
    right = world.col0 + len(world[0])
    session.world.player_row = bottom - 1
    session.world.player_col = right - 1
    before = (len(world), len(world[0]), session.world.island_count,
              session.world.cave_count, len(session.world.trees),
              len(session.world.items))
    session.check("карта растёт, когда человечек у её края",
          session.world.grow_map() is True, session.world.message)
    after = (len(world), len(world[0]), session.world.island_count,
             session.world.cave_count, len(session.world.trees),
             len(session.world.items))
    session.check("карта стала больше и по строкам, и по столбцам",
          after[0] > before[0] and after[1] > before[1], (before, after))
    session.check("островов, пещер, деревьев и находок стало больше",
          after[2] > before[2] and after[3] > before[3]
          and after[4] > before[4] and after[5] > before[5], (before, after))
    session.check("рост карты посчитан для панели",
          session.world.growth_count == 1, session.world.growth_count)
    session.check("карта и после роста состоит из целых чанков",
          len(world) % game.CHUNK_SIZE == 0
          and len(world[0]) % game.CHUNK_SIZE == 0)
    session.check("домашний архипелаг не сдвинулся: старт на месте",
          game.find_start(world) == game.START
          and world[game.START[0]][game.START[1]] in game.WALKABLE)
    session.check("на новых чанках появились острова",
          bool([spot for island in game.land_islands(world)
                for spot in island
                if spot[0] >= bottom or spot[1] >= right]))
    session.check("на новых островах есть клад и пещеры",
          any(spot[0] >= bottom or spot[1] >= right
              for spot in session.world.items)
          and any(cave["mouth"][0] >= bottom
                  or cave["mouth"][1] >= right
                  for cave in session.world.caves))
    session.check("в сообщении видно, что карта выросла",
          "выросла" in session.world.message, session.world.message)
    session.check("на панели видно размер карты",
          "клеток" in session.world.map_text(), session.world.map_text())


    # 6. Карта растёт и на север с западом: человечек у северо-западного
    # края — и координаты уже открытых клеток при этом не сдвигаются
    corner = (session.world.world.row0, session.world.world.col0)
    home_before = {spot for island in game.land_islands(session.world.world)
                   for spot in island if game.in_home(*spot)}
    session.world.player_row, session.world.player_col = corner
    session.check("карта растёт и у северо-западного края",
          session.world.grow_map() is True, session.world.message)
    session.check("карта выросла на север и на запад: координаты ушли в минус",
          session.world.world.row0 < corner[0]
          and session.world.world.col0 < corner[1],
          (session.world.world.row0, session.world.world.col0))
    session.check("координаты уже открытых клеток не сдвинулись",
          game.find_start(session.world.world) == game.START
          and session.world.world[game.START[0]][game.START[1]] in game.WALKABLE,
          (game.START, session.world.world.row0, session.world.world.col0))
    session.check("на северо-западе появились новые острова",
          any(spot[0] < corner[0] or spot[1] < corner[1]
              for island in game.land_islands(session.world.world)
              for spot in island))
    session.check("домашний архипелаг остался на своих клетках",
          {spot for island in game.land_islands(session.world.world)
           for spot in island if game.in_home(*spot)} == home_before)
    session.check("человечек и его вещи остались там же, где были",
          (session.world.player_row, session.world.player_col) == corner
          and all(session.world.world.row0 <= spot[0] < session.world.world.row0
                  + len(session.world.world) for spot in list(session.world.items)
                  + list(session.world.trees)))

    # 7. В сгенерированную пещеру можно спуститься, забрать клад
    # и вернуться на тот же остров через лестницу
    cave = [cave for cave in session.world.caves
            if cave["mouth"][0] >= before[0]
            or cave["mouth"][1] >= before[1]][0]
    session.check("человечек спустился в сгенерированную пещеру",
          session.world.enter_cave(*cave["mouth"]) is True, cave["mouth"])
    session.check("в гроте своя карта, которую выкопал генератор",
          session.world.world is cave["world"]
          and session.world.world != game.build_cave_map())
    depths = game.cave_depths(cave["world"], cave["entry"])
    haul = max(sorted(cave["items"].items()), key=lambda pair: depths[pair[0]])
    session.check("человечек прошёл по гроту к кладу",
          walk_in_cave(session.world, haul[0]) is True, haul)
    session.check("клад из сгенерированного грота попал в сумку",
          session.world.inventory.get(haul[1], 0) >= 1,
          session.world.inventory)

    ladder = game.neighbor_tiles(cave["world"], *cave["exit"],
                                 tiles={game.CAVE})[0]
    session.check("человечек вернулся к лестнице",
          walk_in_cave(session.world, ladder) is True, ladder)
    session.check("шаг на лестницу выводит из грота на остров",
          session.world.try_move(cave["exit"][0] - ladder[0],
                                 cave["exit"][1] - ladder[1]) is True
          and session.world.in_cave is False, session.world.message)
    session.check("человечек вернулся на тот же остров, к тому же входу",
          (session.world.player_row, session.world.player_col) == cave["mouth"])

    # 7. В середине открытой карты расти не нужно: она и так большая
    size_before = (len(session.world.world), len(session.world.world[0]))
    session.world.player_row = (session.world.world.row0
                                + len(session.world.world) // 2)
    session.world.player_col = (session.world.world.col0
                                + len(session.world.world[0]) // 2)
    session.check("в середине карты рост не нужен",
          session.world.grow_map() is False
          and (len(session.world.world), len(session.world.world[0]))
          == size_before)

    # 8. Север и запад — теперь такие же рабочие стороны мира: там тоже
    # появляются острова, и обойти новую часть карты можно пешком
    session.check("у северо-западного края появились свои острова",
          bool([island for island in game.land_islands(session.world.world)
                if min(spot[0] for spot in island) < 0
                or min(spot[1] for spot in island) < 0]),
          (session.world.world.row0, session.world.world.col0))
    session.check("границы карты сдвинулись, а число островов выросло",
          session.world.world.row0 < 0 and session.world.world.col0 < 0
          and session.world.island_count
          == len(game.land_islands(session.world.world)))

    # 9. reset_game собирает мир заново: карта снова та самая, что в начале
    session.world.reset_game()
    session.check("reset_game собирает карту заново, и рост начинается сначала",
          session.world.growth_count == 0
          and (session.world.world.row0, session.world.world.col0) == (0, 0)
          and len(session.world.world)
          == game.INITIAL_CHUNK_ROWS * game.CHUNK_SIZE
          and len(session.world.world[0])
          == game.INITIAL_CHUNK_COLS * game.CHUNK_SIZE,
          (len(session.world.world), len(session.world.world[0])))
    session.check("после R границы карты снова на месте",
          session.world.world.row0 == 0 and session.world.world.col0 == 0
          and session.world.world[game.START[0]][game.START[1]]
          in game.WALKABLE)
    session.check("после R на карте снова те же острова и пещеры",
          session.world.island_count
          == len(game.land_islands(session.world.world))
          and session.world.cave_count == len(session.world.caves))

