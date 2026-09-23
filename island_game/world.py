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
    """Ищет стартовую позицию игрока — проходимую клетку у центра карты."""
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


def manhattan(first, second):
    """
    «Расстояние по клеткам» между двумя позициями (строка, столбец).

    Пират бьёт человечка, когда это расстояние равно 1, то есть
    когда они стоят на соседних клетках.
    """
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def neighbor_tiles(world, row, col):
    """Возвращает проходимые соседние клетки (вверх, вниз, влево, вправо)."""
    neighbors = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r = row + dr
        c = col + dc
        if not (0 <= r < len(world)) or not (0 <= c < len(world[r])):
            continue
        if world[r][c] in WALKABLE:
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

    Выводит итоговую карту в консоль и сообщает, все ли проходимые
    клетки острова достижимы от стартовой позиции человечка, лежат ли
    бананы и оружие на проходимых клетках, не появляются ли пираты
    слишком близко к человечку, а также хватает ли деревьев на брёвна
    и есть ли берег, откуда плот можно столкнуть в воду.
    """
    world = build_world()
    start = find_start(world)
    items = build_items(world)
    pirates = build_pirates(world)
    total = walkable_count(world)
    reachable = reachable_tiles(world, start)

    bananas = [spot for spot, item in items.items() if item == BANANA]
    fish = [spot for spot, item in items.items() if item == FISH]
    weapons = {spot: item for spot, item in items.items() if item in WEAPON_DAMAGE}
    trees = build_trees(world)

    print("Проверка карты игрового мира")
    print(f"Размер карты: {len(world)} x {len(world[0])}")
    print(f"Стартовая позиция (строка, столбец): {start}")
    print(f"Проходимых клеток: {total}, достижимых: {len(reachable)}")
    print(f"Бананов на карте: {len(bananas)} из {len(BANANA_SPOTS)} заданных")
    print(f"Рыбы на берегу: {len(fish)} из {len(FISH_SPOTS)} заданных")
    print(f"Оружия на карте: {len(weapons)} из {len(WEAPON_SPOTS)} заданных")
    print(f"Пиратов: {len(pirates)} из {len(PIRATE_SPOTS)} заданных "
          f"(здоровье: {PIRATE_HEALTH}, урон: {PIRATE_DAMAGE})")
    print(f"Деревьев на карте: {len(trees)} (прочность {TREE_STRENGTH}, "
          f"по {LOGS_PER_TREE} бревна с каждого)")
    print(f"Для сигнального костра нужно {SIGNAL_FIRE_LOGS} брёвен, "
          f"для плота — {RAFT_LOGS}, "
          f"а на острове можно заготовить {len(trees) * LOGS_PER_TREE}")

    recipes = "; ".join(f"{recipe['dish']} "
                        f"({ingredients_text(recipe['ingredients'])}, "
                        f"+{recipe['heal']} здоровья)"
                        for recipe in RECIPES)
    print(f"Готовка прямо на карте, у костра (брёвен на блюдо: {COOK_LOGS}, "
          f"варится {COOK_TIME_MS // 1000} с): {recipes}")

    # Бананы, рыба и оружие должны лежать на клетках, до которых можно дойти
    lost = [spot for spot in BANANA_SPOTS if spot not in items]
    lost += [spot for spot in FISH_SPOTS if spot not in items]
    lost += [(r, c) for r, c, _ in WEAPON_SPOTS if (r, c) not in items]
    if lost:
        print(f"ВНИМАНИЕ: недостижимые предметы: {lost}")
    else:
        print("Все бананы, вся рыба и всё оружие лежат на проходимых клетках.")

    # Рыбу море выбрасывает на берег: она должна лежать у самой воды,
    # но не в воде — иначе человечек до неё не дойдёт
    dry_fish = [spot for spot in fish if not sea_neighbors(world, *spot)]
    if dry_fish:
        print(f"ВНИМАНИЕ: рыба лежит не у воды: {dry_fish}")
    else:
        print("Вся рыба лежит на берегу у самой воды — к ней можно подойти.")

    # Пираты должны появляться далеко от человечка и на достижимых клетках
    for pirate in pirates:
        position = (pirate["row"], pirate["col"])
        distance = manhattan(position, start)
        if position not in reachable:
            print(f"ВНИМАНИЕ: пират {position} стоит там, куда нельзя дойти.")
        elif distance < PIRATE_SPAWN_DISTANCE:
            print(f"ВНИМАНИЕ: пират {position} слишком близко к старту "
                  f"(расстояние {distance}).")
    if len(pirates) == len(PIRATE_SPOTS):
        print("Все пираты появляются на проходимых клетках далеко от старта.")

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
        print(f"Лагерь с костром: {camps} — там складывают сигнальный костёр.")

    # Плот собирают на берегу: такие клетки на карте должны быть
    raft_spots = beach_raft_spots(world, reachable)
    if not raft_spots:
        print("ВНИМАНИЕ: на острове нет берега, откуда можно столкнуть плот.")
    else:
        print(f"Мест на берегу, где собирают плот: {len(raft_spots)}, "
              f"например {raft_spots[0]}.")

    pirates_cells = {(pirate["row"], pirate["col"]) for pirate in pirates}
    symbols = {WATER: "~", SAND: ".", GRASS: '"', TREE: "T", ROCK: "O", FIRE: "*"}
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
          "* лагерь с костром")

    return start, total, len(reachable)
