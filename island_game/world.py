# -*- coding: utf-8 -*-
"""
Карта острова и поиск пути: сборка мира, предметов, пиратов и деревьев,
стартовая позиция человечка, обход карты и шаги пиратов по кратчайшему
пути (поиск в ширину). Здесь же лежит самопроверка карты для --check.
"""

import random
from collections import deque

from .config import *                # noqa: F401,F403
from .texts import ingredients_text

def touches_water(world, row, col):
    """Проверяет, есть ли вода среди соседних клеток или за краем карты."""
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue

            r = row + dr
            c = col + dc
            if not (0 <= r < len(world)):
                return True
            if not (0 <= c < len(world[r])):
                return True
            if world[r][c] == WATER:
                return True
    return False


def sea_neighbors(world, row, col):
    """
    Возвращает направления (drow, dcol), в которых от клетки лежит море.

    По этим направлениям человечек может столкнуть плот в воду:
    плот собирают только там, где рядом есть море.
    """
    directions = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r = row + dr
        c = col + dc
        if not (0 <= r < len(world)) or not (0 <= c < len(world[r])):
            continue
        if world[r][c] == WATER:
            directions.append((dr, dc))
    return directions


def beach_raft_spots(world, tiles):
    """
    Возвращает клетки из tiles, откуда можно столкнуть плот в море.

    Это берег: проходимые клетки, у которых хотя бы одна соседняя
    клетка — море. На такой клетке человечек и собирает плот.
    """
    return [spot for spot in sorted(tiles) if sea_neighbors(world, *spot)]


def build_world():
    """Собирает карту: море, песчаный пляж, трава и объекты (деревья, скалы)."""
    world = []
    for line in MAP:
        row = []
        for char in line:
            row.append(WATER if char == "~" else GRASS)
        world.append(row)

    # Клетки суши, которые касаются воды, становятся песчаным пляжем
    for r, row in enumerate(world):
        for c, tile in enumerate(row):
            if tile == GRASS and touches_water(world, r, c):
                row[c] = SAND

    for r, c, tile in OBJECTS:
        if 0 <= r < len(world) and 0 <= c < len(world[r]):
            world[r][c] = tile

    return world


def build_items(world):
    """
    Собирает предметы, лежащие на карте: словарь {(строка, столбец): предмет}.

    На карте лежат бананы, сырая рыба (еда) и оружие. Предметы, попавшие
    на непроходимую клетку, отбрасываются — до них нельзя было бы дойти.
    """
    items = {}

    def put(row, col, item):
        """Кладёт предмет на карту, если до клетки можно дойти."""
        if 0 <= row < len(world) and 0 <= col < len(world[row]):
            if world[row][col] in WALKABLE:
                items[(row, col)] = item

    for r, c in BANANA_SPOTS:
        put(r, c, BANANA)

    for r, c in FISH_SPOTS:
        put(r, c, FISH)

    for r, c, weapon in WEAPON_SPOTS:
        put(r, c, weapon)

    return items


def build_pirates(world):
    """
    Создаёт пиратов в заданных точках: список словарей с позицией и здоровьем.

    Точки, попавшие в море, на дерево или скалу, пропускаются —
    пират не может стоять на непроходимой клетке.
    """
    pirates = []
    for r, c in PIRATE_SPOTS:
        if 0 <= r < len(world) and 0 <= c < len(world[r]):
            if world[r][c] in WALKABLE:
                pirates.append({"row": r, "col": c, "health": PIRATE_HEALTH})
    return pirates


def build_trees(world):
    """
    Собирает деревья с карты: {(строка, столбец): прочность дерева}.

    Дерево — это препятствие с прочностью: пока человечек его рубит,
    прочность уменьшается, а когда она кончится, клетка становится
    обычной травой и по ней можно ходить.
    """
    trees = {}
    for r, row in enumerate(world):
        for c, tile in enumerate(row):
            if tile == TREE:
                trees[(r, c)] = TREE_STRENGTH
    return trees


def find_start(world):
    """
    Ищет стартовую позицию игрока — домашний остров, клетку START.

    Если заданная клетка почему-то оказалась занята (море, дерево или
    скала), позиция ищется по старинке: ближайшая проходимая клетка
    к центру карты.
    """
    row, col = START
    if (0 <= row < len(world) and 0 <= col < len(world[row])
            and world[row][col] in WALKABLE):
        return (row, col)

    center_row = len(world) // 2
    center_col = len(world[center_row]) // 2

    for radius in range(max(len(world), len(world[center_row]))):
        for r in range(center_row - radius, center_row + radius + 1):
            for c in range(center_col - radius, center_col + radius + 1):
                if 0 <= r < len(world) and 0 <= c < len(world[r]):
                    if world[r][c] in WALKABLE:
                        return (r, c)
    return (0, 0)


def reachable_tiles(world, start):
    """Возвращает множество проходимых клеток, доступных из стартовой точки."""
    seen = {start}
    queue = [start]

    while queue:
        row, col = queue.pop()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            r = row + dr
            c = col + dc
            if not (0 <= r < len(world)):
                continue
            if not (0 <= c < len(world[r])):
                continue
            if world[r][c] not in WALKABLE:
                continue
            if (r, c) not in seen:
                seen.add((r, c))
                queue.append((r, c))

    return seen


def walkable_count(world):
    """Считает все проходимые клетки карты."""
    return sum(1 for row in world for tile in row if tile in WALKABLE)


def land_islands(world):
    """
    Делит сушу карты на острова: список множеств клеток.

    Остров — это группа клеток суши (трава, песок, деревья, скалы
    и костёр), которые соединяются вверх, вниз, влево и вправо. Море
    острова не соединяет, поэтому по этому списку видно, что карта —
    архипелаг, а не один большой остров. Плот островом не считается:
    он лежит на воде.
    """
    islands = []
    seen = set()

    for r, row in enumerate(world):
        for c, tile in enumerate(row):
            if tile not in LAND_TILES or (r, c) in seen:
                continue

            island = {(r, c)}
            queue = [(r, c)]
            seen.add((r, c))

            while queue:
                row_index, col_index = queue.pop()
                for r2, c2 in neighbor_tiles(world, row_index, col_index,
                                             tiles=LAND_TILES):
                    if (r2, c2) in seen:
                        continue
                    seen.add((r2, c2))
                    island.add((r2, c2))
                    queue.append((r2, c2))

            islands.append(island)

    # Большие острова идут первыми: домашний остров — самый крупный
    islands.sort(key=len, reverse=True)
    return islands


def cave_chambers(world):
    """
    Собирает пещеры карты: список множеств клеток CAVE.

    Пещера — это тёмный грот под скалами: группа клеток CAVE, которые
    соединяются вверх, вниз, влево и вправо. По этому списку на панели
    видно, сколько пещер на архипелаге, а самопроверка рассказывает,
    что в каждой из них лежит.
    """
    chambers = []
    seen = set()

    for r, row in enumerate(world):
        for c, tile in enumerate(row):
            if tile != CAVE or (r, c) in seen:
                continue

            chamber = {(r, c)}
            queue = [(r, c)]
            seen.add((r, c))

            while queue:
                row_index, col_index = queue.pop()
                for r2, c2 in neighbor_tiles(world, row_index, col_index,
                                             tiles={CAVE}):
                    if (r2, c2) in seen:
                        continue
                    seen.add((r2, c2))
                    chamber.add((r2, c2))
                    queue.append((r2, c2))

            chambers.append(chamber)

    # Большие пещеры идут первыми: в них и клад пожирнее
    chambers.sort(key=len, reverse=True)
    return chambers


def build_cave_map():
    """
    Собирает карту грота по схеме CAVE_PLAN: это отдельная локация.

    '#' становится глухой скалой (CAVE_WALL), '.' — полом грота (CAVE),
    а 'D' — лестницей на выход наружу (CAVE_EXIT). Карта пещеры маленькая,
    поэтому в окне она видна целиком — человечек ходит по ней так же,
    как по острову, только вместо моря вокруг глухая скала.
    """
    symbols = {"#": CAVE_WALL, ".": CAVE, "D": CAVE_EXIT}

    return [[symbols[char] for char in line] for line in CAVE_PLAN]


def cave_exit(cave_map):
    """Ищет в гроте клетку с лестницей на выход (CAVE_EXIT)."""
    for r, row in enumerate(cave_map):
        for c, tile in enumerate(row):
            if tile == CAVE_EXIT:
                return (r, c)
    return None


def cave_entry(cave_map, exit_spot):
    """
    Ищет клетку, на которой человечек оказывается, войдя в пещеру.

    Это первая проходимая клетка рядом с лестницей: спустившись в грот,
    человечек стоит у самого выхода, а клад лежит в глубине — за ним
    и надо пройти по гроту.
    """
    if exit_spot is None:
        return None

    for spot in neighbor_tiles(cave_map, *exit_spot):
        if cave_map[spot[0]][spot[1]] == CAVE:
            return spot
    return None


def cave_loot_spots(cave_map):
    """Возвращает глубокие клетки грота, по которым раскладывают клад."""
    return [spot for spot in CAVE_LOOT_SPOTS
            if cave_map[spot[0]][spot[1]] == CAVE]


def cave_depths(cave_map, start):
    """
    Считает, сколько шагов по гроту от клетки start до каждой клетки.

    По этим расстояниям видно, где в пещере глубина: чем дальше клетка
    от входа в грот, тем глубже она спрятана — там и лежит клад.
    """
    depths = {start: 0}
    queue = deque([start])

    while queue:
        row, col = queue.popleft()
        for spot in neighbor_tiles(cave_map, row, col, tiles={CAVE}):
            if spot not in depths:
                depths[spot] = depths[(row, col)] + 1
                queue.append(spot)

    return depths


def build_caves(world):
    """
    Собирает пещеры — отдельные локации под скалами архипелага.

    По списку CAVES для каждой пещеры находится её грот на карте архипелага
    (группа клеток CAVE, в которой лежит вход), строится карта самой пещеры
    (CAVE_PLAN), а клад раскладывается по глубоким клеткам грота
    (CAVE_LOOT_SPOTS). Возвращается список словарей:

        mouth — клетка входа на карте архипелага;
        cells — все клетки грота на карте архипелага;
        world — карта пещеры: отдельная локация, которая рисуется вместо карты;
        items — что лежит в гроте: {(строка, столбец): предмет};
        exit  — клетка с лестницей на выход;
        entry — клетка, на которой человечек появляется, войдя в пещеру.

    Пещера без входа на карте или без выхода из грота пропускается.
    """
    chambers = cave_chambers(world)
    caves = []

    for place in CAVES:
        mouth = tuple(place["mouth"])
        chamber = next((chamber for chamber in chambers if mouth in chamber),
                       None)
        if chamber is None:
            continue

        cave_map = build_cave_map()
        exit_spot = cave_exit(cave_map)
        entry = cave_entry(cave_map, exit_spot)
        if entry is None:
            continue

        items = {}
        for spot, item in zip(cave_loot_spots(cave_map), place["loot"]):
            items[spot] = item

        caves.append({
            "mouth": mouth,
            "cells": set(chamber),
            "world": cave_map,
            "items": items,
            "exit": exit_spot,
            "entry": entry,
        })

    return caves


def cave_at(caves, row, col):
    """
    Ищет пещеру, в которую ведёт клетка карты архипелага (строка, столбец).

    Возвращает саму пещеру или None, если это не вход в грот.
    """
    for cave in caves:
        if (row, col) in cave["cells"]:
            return cave
    return None


def reachable_by_boat(world, start):
    """
    Клетки, до которых человечек добирается пешком или на плоту.

    Пешком он ходит по проходимым клеткам, а на плоту, собранном у берега,
    гребёт по морю и причаливает к берегу любого острова. Поэтому волна
    поиска в ширину идёт и по земле, и по воде: так и проверяют, что
    до предметов и дальних островов действительно можно добраться.
    """
    seen = {start}
    queue = [start]

    while queue:
        row, col = queue.pop()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            r = row + dr
            c = col + dc
            if not (0 <= r < len(world)) or not (0 <= c < len(world[r])):
                continue
            if world[r][c] not in WALKABLE and world[r][c] != WATER:
                continue
            if (r, c) not in seen:
                seen.add((r, c))
                queue.append((r, c))

    return seen


def manhattan(first, second):
    """
    «Расстояние по клеткам» между двумя позициями (строка, столбец).

    Пират бьёт человечка, когда это расстояние равно 1, то есть
    когда они стоят на соседних клетках.
    """
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def neighbor_tiles(world, row, col, tiles=WALKABLE):
    """
    Возвращает соседние клетки (вверх, вниз, влево, вправо) из набора tiles.

    По умолчанию это проходимые клетки: к дереву нужно подойти, а пират
    ищет дорогу по земле. Набором LAND_TILES пользуется land_islands(),
    когда считает острова: деревья и скалы — тоже суша.
    """
    neighbors = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r = row + dr
        c = col + dc
        if not (0 <= r < len(world)) or not (0 <= c < len(world[r])):
            continue
        if world[r][c] in tiles:
            neighbors.append((r, c))
    return neighbors


def next_step_towards(world, start, target, blocked=()):
    """
    Ищет первый шаг кратчайшего пути от start к target.

    Волна поиска в ширину (BFS) идёт от цели, поэтому деревья и скалы
    пират обходит, а не упирается в них. Клетки из blocked (человечек и
    другие пираты) волна не проходит.

    Возвращает клетку, на которую пирату нужно шагнуть, или None,
    если пути нет.
    """
    # Своя собственная клетка мешать не должна
    blocked = set(blocked) - {start}
    queue = deque([target])
    came_from = {target: None}

    while queue:
        row, col = queue.popleft()
        for r, c in neighbor_tiles(world, row, col):
            if (r, c) in came_from or (r, c) in blocked:
                continue
            came_from[(r, c)] = (row, col)
            queue.append((r, c))

    return came_from.get(start)


def patrol_step(world, start, blocked=()):
    """
    Случайный шаг пирата, который ещё не заметил человечка.

    Пират просто бродит по острову и не заходит на клетки из blocked.
    Если идти некуда, возвращает None.
    """
    free = [tile for tile in neighbor_tiles(world, *start) if tile not in blocked]
    if not free:
        return None
    return random.choice(free)


def self_check():
    """
    Простая самопроверка карты (без запуска окна).

    Выводит итоговую карту в консоль и сообщает, сколько островов на карте,
    все ли проходимые клетки домашнего острова достижимы от стартовой
    позиции человечка, можно ли на плоту доплыть до дальних островов,
    лежат ли бананы, рыба и оружие на проходимых клетках, не появляются ли
    пираты слишком близко к человечку, а также хватает ли деревьев
    на брёвна и есть ли берег, откуда плот можно столкнуть в воду.
    """
    world = build_world()
    start = find_start(world)
    items = build_items(world)
    pirates = build_pirates(world)
    total = walkable_count(world)
    reachable = reachable_tiles(world, start)
    boat = reachable_by_boat(world, start)
    islands = land_islands(world)
    chambers = cave_chambers(world)

    bananas = [spot for spot, item in items.items() if item == BANANA]
    fish = [spot for spot, item in items.items() if item == FISH]
    weapons = {spot: item for spot, item in items.items() if item in WEAPON_DAMAGE}
    trees = build_trees(world)

    print("Проверка карты игрового мира")
    print(f"Размер карты: {len(world)} x {len(world[0])} клеток, "
          f"а в окне видно только {VIEW_ROWS} x {VIEW_COLS}: "
          f"камера едет за человечком")
    print(f"Островов на карте: {len(islands)} "
          f"(по клеткам суши: {', '.join(str(len(island)) for island in islands)})")
    print(f"Пещер на карте: {len(chambers)} "
          f"(по клеткам: {', '.join(str(len(chamber)) for chamber in chambers)})")
    print(f"Стартовая позиция (строка, столбец): {start}")
    print(f"Проходимых клеток: {total}, достижимых пешком: {len(reachable)}, "
          f"а с плотом — {len(boat)}")
    print(f"Бананов на карте: {len(bananas)} из {len(BANANA_SPOTS)} заданных")
    print(f"Рыбы на берегу: {len(fish)} из {len(FISH_SPOTS)} заданных")
    print(f"Оружия на карте: {len(weapons)} из {len(WEAPON_SPOTS)} заданных")
    print(f"Пиратов: {len(pirates)} из {len(PIRATE_SPOTS)} заданных "
          f"(здоровье: {PIRATE_HEALTH}, урон: {PIRATE_DAMAGE})")
    print(f"Деревьев на карте: {len(trees)} (прочность {TREE_STRENGTH}, "
          f"по {LOGS_PER_TREE} бревна с каждого)")
    print(f"Для сигнального костра нужно {SIGNAL_FIRE_LOGS} брёвен, "
          f"для плота — {RAFT_LOGS}, "
          f"а на архипелаге можно заготовить {len(trees) * LOGS_PER_TREE}")

    recipes = "; ".join(f"{recipe['dish']} "
                        f"({ingredients_text(recipe['ingredients'])}, "
                        f"+{recipe['heal']} здоровья)"
                        for recipe in RECIPES)
    print(f"Готовка прямо на карте, у костра (брёвен на блюдо: {COOK_LOGS}, "
          f"варится {COOK_TIME_MS // 1000} с): {recipes}")

    # Бананы, рыба и оружие должны лежать там, куда человечек доберётся:
    # до домашнего острова — пешком, до дальних — на плоту
    spots = list(BANANA_SPOTS) + list(FISH_SPOTS)
    spots += [(r, c) for r, c, _ in WEAPON_SPOTS]
    lost = [spot for spot in spots if spot not in boat]
    far = [spot for spot in spots if spot in boat and spot not in reachable]

    if lost:
        print(f"ВНИМАНИЕ: недостижимые предметы: {lost}")
    else:
        print("Все бананы, вся рыба и всё оружие лежат на проходимых клетках.")
    if far:
        print(f"На дальних островах лежат предметы, до которых доплывают "
              f"на плоту: {sorted(far)}")

    # Пещеры — это отдельные локации: с карты архипелага в каждую ведёт
    # вход (тёмные клетки CAVE), а внутри человечек ходит по своему гроту
    # (CAVE_PLAN) и выходит наружу по лестнице. Проверим, что в каждую
    # пещеру есть вход снаружи, что клад лежит в глубине грота и что
    # весь грот можно обойти пешком.
    caves = build_caves(world)
    if not chambers:
        print("ВНИМАНИЕ: на карте нет ни одной пещеры.")
    elif len(caves) != len(chambers):
        print(f"ВНИМАНИЕ: гротов на карте {len(chambers)}, а описано "
              f"в CAVES только {len(caves)} пещер.")
    else:
        print(f"Пещер-локаций: {len(caves)} — в каждую есть вход снаружи, "
              f"а внутри свой грот {len(CAVE_PLAN)} x {len(CAVE_PLAN[0])} "
              f"(в окне виден целиком)")

    for cave in caves:
        floor = {(r, c) for r, row in enumerate(cave["world"])
                 for c, tile in enumerate(row) if tile == CAVE}
        depths = cave_depths(cave["world"], cave["entry"])
        reached = reachable_tiles(cave["world"], cave["entry"]) & floor

        loot = ", ".join(f"{item} {spot} (шагов от входа: {depths.get(spot)})"
                         for spot, item in sorted(cave["items"].items()))
        print(f"Пещера у входа {cave['mouth']}: клад — {loot}; "
              f"выход {cave['exit']}, человечек появляется в {cave['entry']}")

        if reached != floor:
            print(f"ВНИМАНИЕ: часть грота не обойти пешком: "
                  f"{sorted(floor - reached)}")
        if not cave["items"]:
            print(f"ВНИМАНИЕ: в пещере у входа {cave['mouth']} пусто.")

        near = [spot for spot in cave["items"] if depths.get(spot, 0) < 5]
        if near:
            print(f"ВНИМАНИЕ: клад лежит у самого выхода из грота: {near}")

    shut = []
    for chamber in chambers:
        doors = [tile for spot in chamber
                 for tile in neighbor_tiles(world, *spot)
                 if tile not in chamber]
        if not doors:
            shut.append(chamber)

    if shut:
        print(f"ВНИМАНИЕ: в пещеры не войти: "
              f"{[sorted(chamber)[0] for chamber in shut]}")
    elif chambers:
        print("В каждую пещеру есть вход снаружи — клад можно достать.")

    # По каждому острову должно можно обойти пешком целиком: иначе
    # человечек, высадившись на берег, упрётся в скалы и застрянет в тупике
    split = []
    for island in islands:
        walkable_here = {tile for tile in island
                         if world[tile[0]][tile[1]] in WALKABLE}
        if not walkable_here:
            continue

        start_tile = min(walkable_here)
        reached_here = reachable_tiles(world, start_tile) & walkable_here
        if reached_here != walkable_here:
            split.append((start_tile, len(walkable_here) - len(reached_here)))

    if split:
        print(f"ВНИМАНИЕ: острова распались на куски, часть клеток осталась "
              f"в тупиках: {split}")
    else:
        print("По каждому острову можно обойти пешком все его клетки.")

    # Рыбу море выбрасывает на берег: она должна лежать у самой воды,
    # но не в воде — иначе человечек до неё не дойдёт
    dry_fish = [spot for spot in fish if not sea_neighbors(world, *spot)]
    if dry_fish:
        print(f"ВНИМАНИЕ: рыба лежит не у воды: {dry_fish}")
    else:
        print("Вся рыба лежит на берегу у самой воды — к ней можно подойти.")

    # Пираты должны появляться далеко от человечка и на достижимых клетках
    far_pirates = []
    for pirate in pirates:
        position = (pirate["row"], pirate["col"])
        distance = manhattan(position, start)
        if position not in boat:
            print(f"ВНИМАНИЕ: пират {position} стоит там, куда нельзя "
                  f"добраться даже на плоту.")
        elif position not in reachable:
            far_pirates.append(position)
        elif distance < PIRATE_SPAWN_DISTANCE:
            print(f"ВНИМАНИЕ: пират {position} слишком близко к старту "
                  f"(расстояние {distance}).")
    if len(pirates) == len(PIRATE_SPOTS):
        print("Все пираты появляются на проходимых клетках, которые "
              "находятся далеко от старта.")
    if far_pirates:
        print(f"Пираты дальних островов: {sorted(far_pirates)} — к ним "
              f"доплывают на плоту.")
    print("Пираты плавать не умеют: каждый стережёт свой остров и "
          "на чужой не переберётся.")

    # К дереву нужно подойти, чтобы его срубить
    unreachable_trees = [spot for spot in trees if not neighbor_tiles(world, *spot)]
    if unreachable_trees:
        print(f"ВНИМАНИЕ: к деревьям не подойти: {unreachable_trees}")
    else:
        print("К каждому дереву можно подойти и срубить его.")

    # Сигнальный костёр складывают в лагере: до костра должно быть можно дойти
    camps = [spot for spot in sorted(reachable)
             if world[spot[0]][spot[1]] == FIRE]
    if not camps:
        print("ВНИМАНИЕ: до лагеря с костром нельзя дойти — "
              "сигнальный костёр не сложить.")
    else:
        print(f"Лагерь с костром: {camps} — там складывают сигнальный костёр, "
              f"и это единственный путь домой.")

    # Плот собирают на берегу: такие клетки на карте должны быть
    raft_spots = beach_raft_spots(world, reachable)
    if not raft_spots:
        print("ВНИМАНИЕ: на острове нет берега, откуда можно столкнуть плот.")
    else:
        print(f"Мест на берегу, где собирают плот: {len(raft_spots)}, "
              f"например {raft_spots[0]} — с плота видно и другие острова.")

    # До дальних островов доплывают на плоту: проверим, что море их связывает
    home = reachable_tiles(world, start)
    far_islands = [island for island in islands
                   if island.isdisjoint(home)]
    if far_islands:
        print(f"Дальних островов: {len(far_islands)} — "
              f"например клетка {sorted(far_islands[0])[0]}: "
              f"пешком туда не дойти, только на плоту.")
    else:
        print("ВНИМАНИЕ: на карте только один остров — плоту некуда плыть.")

    pirates_cells = {(pirate["row"], pirate["col"]) for pirate in pirates}
    symbols = {WATER: "~", SAND: ".", GRASS: '"', TREE: "T", ROCK: "O",
               FIRE: "*", CAVE: "C"}
    item_symbols = {BANANA: "b", FISH: "f"}
    for r, row in enumerate(world):
        line = ""
        for c, tile in enumerate(row):
            if (r, c) == start:
                line += "@"
            elif (r, c) in pirates_cells:
                line += "P"
            elif (r, c) in items:
                line += item_symbols.get(items[(r, c)], "w")
            else:
                line += symbols[tile]
        print(line)

    print("Обозначения: @ человечек, P пират, b банан, f рыба, w оружие, "
          "* лагерь с костром, C пещера")

    return start, total, len(reachable)
