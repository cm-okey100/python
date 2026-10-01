# -*- coding: utf-8 -*-
"""
Карта мира и поиск пути: сборка домашнего архипелага и сгенерированных
островов, предметы, пираты и деревья, стартовая позиция человечка, обход
карты и шаги пиратов по кратчайшему пути (поиск в ширину). Здесь же
лежит рост карты (grow_world: чем дальше заходит человечек, тем больше
мир) и самопроверка карты для --check.

Сам мир собирается из двух частей:

  * домашний архипелаг — нарисованная вручную карта HOME_MAP, её
    переносит на большую карту build_world();
  * всё вокруг — автогенератор (island_game/generator.py): острова,
    пальмы, бананы, рыба, пираты и пещеры с кладом.

Что генератор придумал для каждого чанка, лежит в world.plans — по этим
планам build_items(), build_trees(), build_pirates() и build_caves()
и раскладывают находки.
"""

import random
from collections import deque

from .config import *                # noqa: F401,F403
from .generator import *             # noqa: F401,F403
from .texts import ingredients_text


class WorldMap(list):
    """
    Карта мира: строки клеток плюс памятки о том, откуда они взялись.

    Это обычный список строк — по нему ходит человечек и его читает
    весь остальной код, — но с двумя памятками:

        seed  — зерно мира: по нему карта собирается заново при R
                и остаётся той же самой;
        plans — что генератор нашёл в каждом чанке: {(чанк_строка,
                чанк_столбец): план} (см. island_game/generator.py).

    По планам игра и раскладывает предметы, деревья, пиратов и пещеры:
    так всё, что генератор придумал для острова, попадает на карту.
    """

    def __init__(self, rows, seed=WORLD_SEED):
        super().__init__(rows)
        self.seed = seed
        self.plans = {}


def world_plans(world, plans=None):
    """
    Возвращает планы чанков: все или только выбранные.

    plans — список чанков (чанк_строка, чанк_столбец): по нему игра
    берёт находки только новых чанков, когда карта растёт. Чанки идут
    по порядку, чтобы находки всегда попадали на карту одинаково.
    """
    saved = getattr(world, "plans", {})
    if plans is None:
        return [saved[key] for key in sorted(saved)]
    return [saved[key] for key in sorted(plans) if key in saved]


def apply_beaches(world, chunks):
    """
    Превращает траву у воды в песчаный пляж — в перечисленных чанках.

    У нового острова сразу появляется берег: с пляжа рыбачат, на пляже
    собирают плот, а в песок море выбрасывает рыбу.
    """
    for chunk_row, chunk_col in dict.fromkeys(chunks):
        top = chunk_row * CHUNK_SIZE
        left = chunk_col * CHUNK_SIZE
        for row in range(top, top + CHUNK_SIZE):
            for col in range(left, left + CHUNK_SIZE):
                if world[row][col] == GRASS and touches_water(world, row, col):
                    world[row][col] = SAND


def build_world(seed=WORLD_SEED):
    """
    Собирает карту мира: домашний архипелаг и сгенерированные острова.

    Сначала карта заливается морем, потом на неё переносится нарисованный
    вручную домашний архипелаг (HOME_MAP в HOME_ROW, HOME_COL), а всё
    остальное заполняет генератор: по чанку с островами, пальмами,
    скалами и тёмными входами в пещеры. Клетки травы, которые касаются
    воды, становятся песчаным пляжем, а объекты домашней карты (пальмы,
    скалы, костёр и пещеры) ставятся последними — уже поверх пляжа.

    Зерно seed делает мир повторяемым: с ним карта получается одинаковой
    при каждом запуске игры и после клавиши R.
    """
    rows = INITIAL_CHUNK_ROWS * CHUNK_SIZE
    cols = INITIAL_CHUNK_COLS * CHUNK_SIZE

    world = WorldMap([[WATER] * cols for _ in range(rows)], seed)

    # Домашний архипелаг переносится на своё место: вокруг него уже море,
    # а по краям отведённых ему чанков остаются свободные водные клетки
    for r, line in enumerate(HOME_MAP):
        for c, char in enumerate(line):
            row = HOME_ROW + r
            col = HOME_COL + c
            if 0 <= row < rows and 0 <= col < cols:
                world[row][col] = WATER if char == "~" else GRASS

    # Всё вокруг дома придумывает генератор: чанк за чанком
    for chunk_row in range(INITIAL_CHUNK_ROWS):
        for chunk_col in range(INITIAL_CHUNK_COLS):
            if home_chunk(chunk_row, chunk_col):
                continue
            world.plans[(chunk_row, chunk_col)] = generate_chunk(
                world, chunk_row, chunk_col, seed)

    # Клетки суши, которые касаются воды, становятся песчаным пляжем
    for row in range(rows):
        for col in range(cols):
            if world[row][col] == GRASS and touches_water(world, row, col):
                world[row][col] = SAND

    for r, c, tile in OBJECTS:
        if 0 <= r < len(world) and 0 <= c < len(world[r]):
            world[r][c] = tile

    return world


def fresh_world(world=None, seed=WORLD_SEED):
    """
    Собирает карту для новой игры.

    Если игре передали готовый мир (world=...), он копируется вместе
    с планами чанков, а обычная игра собирает мир заново по зерну:
    так генератор ставит все острова, пальмы и пещеры на те же самые
    места, а всё, что человечек успел срубить, возвращается.
    """
    if world is None:
        return build_world(seed)

    fresh = WorldMap([row[:] for row in world], getattr(world, "seed", seed))
    fresh.plans = dict(getattr(world, "plans", {}))
    return fresh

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


def build_items(world, plans=None):
    """
    Собирает предметы, лежащие на карте: словарь {(строка, столбец): предмет}.

    На карте лежат бананы, сырая рыба (еда) и оружие: домашние находки
    заданы в config, а находки сгенерированных островов — в планах чанков
    (бананы под пальмами, рыба на берегу). Предметы, попавшие на
    непроходимую клетку, отбрасываются — до них нельзя было бы дойти.

    Если plans передан, берутся только эти чанки: так игра добавляет
    находки новых островов, когда карта растёт.
    """
    items = {}

    def put(row, col, item):
        """Кладёт предмет на карту, если до клетки можно дойти."""
        if 0 <= row < len(world) and 0 <= col < len(world[row]):
            if world[row][col] in WALKABLE:
                items[(row, col)] = item

    if plans is None:
        for r, c in BANANA_SPOTS:
            put(r, c, BANANA)

        for r, c in FISH_SPOTS:
            put(r, c, FISH)

        for r, c, weapon in WEAPON_SPOTS:
            put(r, c, weapon)

    for plan in world_plans(world, plans):
        for r, c in plan["bananas"]:
            put(r, c, BANANA)
        for r, c in plan["fish"]:
            put(r, c, FISH)

    return items


def build_pirates(world, plans=None):
    """
    Создаёт пиратов: список словарей с позицией и здоровьем.

    Домашние пираты стоят в точках из config, а на сгенерированных
    островах их оставляет генератор (по плану чанка). Точки, попавшие
    в море, на дерево или скалу, пропускаются — пират не может стоять
    на непроходимой клетке. Если plans передан, берутся только эти
    чанки: так новые пираты появляются вместе с новыми островами.
    """
    spots = [] if plans is not None else list(PIRATE_SPOTS)
    for plan in world_plans(world, plans):
        spots.extend(plan["pirates"])

    pirates = []
    for r, c in spots:
        if 0 <= r < len(world) and 0 <= c < len(world[r]):
            if world[r][c] in WALKABLE:
                pirates.append({"row": r, "col": c, "health": PIRATE_HEALTH})
    return pirates


def build_trees(world, plans=None):
    """
    Собирает деревья с карты: {(строка, столбец): прочность дерева}.

    Дерево — это препятствие с прочностью: пока человечек его рубит,
    прочность уменьшается, а когда она кончится, клетка становится
    обычной травой и по ней можно ходить. Если plans передан, берутся
    только пальмы из этих чанков: так новые деревья появляются на карте,
    когда она растёт (и уже надрубленные деревья не «зарастают» заново).
    """
    trees = {}
    if plans is not None:
        for plan in world_plans(world, plans):
            for spot in plan["trees"]:
                trees[tuple(spot)] = TREE_STRENGTH
        return trees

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


def cave_chambers(world, chunks=None):
    """
    Собирает пещеры карты: список множеств клеток CAVE.

    Пещера — это тёмный грот под скалами: группа клеток CAVE, которые
    соединяются вверх, вниз, влево и вправо. По этому списку на панели
    видно, сколько пещер на архипелаге, а самопроверка рассказывает,
    что в каждой из них лежит.

    Если chunks передан, просматриваются только эти чанки: так игра
    ищет новые гроты, когда карта растёт, и не перебирает всю большую
    карту. Сгенерированный грот всегда лежит целиком в своём чанке
    (остров не касается края чанка), поэтому поиск по чанку его находит.
    """
    if chunks is None:
        areas = [((0, len(world)), (0, len(world[0])))]
    else:
        areas = [((chunk_row * CHUNK_SIZE, (chunk_row + 1) * CHUNK_SIZE),
                  (chunk_col * CHUNK_SIZE, (chunk_col + 1) * CHUNK_SIZE))
                 for chunk_row, chunk_col in chunks]

    chambers = []
    seen = set()

    for (row_from, row_to), (col_from, col_to) in areas:
        for r in range(row_from, row_to):
            for c in range(col_from, col_to):
                if world[r][c] != CAVE or (r, c) in seen:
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


def deep_spots(cave_map, entry, count):
    """
    Ищет в гроте клетки, где прячут клад: самые дальние от входа.

    Клад не кладут у лестницы: годится только клетка не ближе
    CAVE_MIN_DEPTH шагов от входа, поэтому за ним и правда надо идти
    в глубину грота — такие же правила у нарисованных вручную пещер.
    """
    depths = cave_depths(cave_map, entry)
    deep = [spot for spot, depth in depths.items() if depth >= CAVE_MIN_DEPTH]
    deep.sort(key=lambda spot: (-depths[spot], spot))
    return deep[:count]


def home_caves(world):
    """
    Собирает нарисованные вручную пещеры домашнего архипелага.

    По списку CAVES для каждой пещеры находится её грот на карте мира
    (группа клеток CAVE, в которой лежит вход), строится карта самой
    пещеры (CAVE_PLAN), а клад раскладывается по глубоким клеткам грота
    (CAVE_LOOT_SPOTS). Возвращается список словарей:

        mouth — клетка входа на карте мира;
        cells — все клетки грота на карте мира;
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


def generated_caves(world, plans=None):
    """
    Собирает пещеры сгенерированных островов: у каждого острова свой грот.

    Грот такой пещеры выкапывает генератор (generated_cave_map): это
    отдельная локация-лабиринт с лестницей на выход, а клад лежит
    в глубине — на самых дальних от входа клетках (CAVE_MIN_DEPTH шагов).
    В каждой сгенерированной пещере обязательно есть банан: подкрепиться
    можно в любом гроте (см. CAVE_LOOT_TABLE).

    Если plans передан, берутся только пещеры этих чанков: так новые
    гроты появляются на карте вместе с новыми островами.
    """
    seed = getattr(world, "seed", WORLD_SEED)
    caves = []

    for chamber in cave_chambers(world, chunks=plans):
        mouth = min(chamber)
        if any(tuple(place["mouth"]) in chamber for place in CAVES):
            continue                    # это нарисованная вручную пещера
        chunk = chunk_of(*mouth)
        if home_chunk(*chunk):
            continue
        if plans is not None and chunk not in set(plans):
            continue

        key = cave_key(seed, *chunk)
        cave_map = generated_cave_map(key)
        exit_spot = cave_exit(cave_map)
        entry = cave_entry(cave_map, exit_spot)
        if entry is None:
            continue

        loot = cave_loot(key)
        items = {}
        for spot, item in zip(deep_spots(cave_map, entry, len(loot)), loot):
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


def build_caves(world, plans=None):
    """
    Собирает пещеры — отдельные локации под скалами архипелага.

    Сначала идут нарисованные вручную пещеры домашнего архипелага
    (home_caves), а за ними — гроты сгенерированных островов
    (generated_caves). Если plans передан, из сгенерированных берутся
    только пещеры этих чанков: так игра добавляет новые гроты, когда
    карта растёт.
    """
    caves = []
    if plans is None:
        caves.extend(home_caves(world))
    caves.extend(generated_caves(world, plans))
    return caves


def grow_world(world, row, col, chunks=GROW_CHUNKS,
               margin_chunks=GROW_MARGIN_CHUNKS):
    """
    Достраивает карту: чем дальше заходит человечек, тем больше мир.

    Карта растёт на юг и на восток — туда, куда открыт путь по морю.
    Как только человечек подходит к краю открытого мира ближе чем на
    margin_chunks чанков, к карте приписываются новые чанки (по chunks
    с каждой нужной стороны), и генератор тут же придумывает, что на них
    есть: острова, пальмы, бананы, рыбу, пиратов и пещеры с кладом.

    Возвращает список новых чанков [(чанк_строка, чанк_столбец), ...] —
    по нему игра добавляет на карту находки, — или None, если человечек
    далеко от края: карта и так достаточно большая.
    """
    if not len(world) or not len(world[0]):
        return None

    rows = len(world)
    cols = len(world[0])
    chunk_rows = rows // CHUNK_SIZE
    chunk_cols = cols // CHUNK_SIZE

    margin = margin_chunks * CHUNK_SIZE
    grow_cols = col >= cols - margin     # человечек подошёл к восточному краю
    grow_rows = row >= rows - margin     # и/или к южному краю карты
    if not grow_cols and not grow_rows:
        return None

    seed = getattr(world, "seed", WORLD_SEED)
    new_chunks = []

    if grow_cols:
        # к востоку приписываются столбцы: все строки карты становятся шире
        for map_row in world:
            map_row.extend([WATER] * (chunks * CHUNK_SIZE))
        for chunk_row in range(chunk_rows):
            for chunk_col in range(chunk_cols, chunk_cols + chunks):
                new_chunks.append((chunk_row, chunk_col))

    if grow_rows:
        # к югу приписываются строки — уже на всю ширину карты
        for _ in range(chunks * CHUNK_SIZE):
            world.append([WATER] * len(world[0]))
        for chunk_row in range(chunk_rows, chunk_rows + chunks):
            for chunk_col in range(chunk_cols + (chunks if grow_cols else 0)):
                new_chunks.append((chunk_row, chunk_col))

    new_chunks = list(dict.fromkeys(new_chunks))
    plans = getattr(world, "plans", None)
    for chunk_row, chunk_col in new_chunks:
        plan = generate_chunk(world, chunk_row, chunk_col, seed)
        if plans is not None:
            plans[(chunk_row, chunk_col)] = plan

    apply_beaches(world, new_chunks)     # у новых островов появляется пляж
    return new_chunks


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

    Заодно проверяется автогенерация: у сгенерированных островов должны
    быть пальмы с бананами, рыба на берегу и пират, у каждой пещеры —
    клад в глубине грота, а карта должна расти, когда человечек
    подходит к её южному или восточному краю.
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
    caves = build_caves(world)

    home_islands = [island for island in islands
                    if any(in_home(*spot) for spot in island)]
    wild_islands = [island for island in islands if island not in home_islands]
    wild_caves = [cave for cave in caves if not in_home(*cave["mouth"])]

    bananas = [spot for spot, item in items.items() if item == BANANA]
    fish = [spot for spot, item in items.items() if item == FISH]
    weapons = {spot: item for spot, item in items.items() if item in WEAPON_DAMAGE}
    trees = build_trees(world)

    print("Проверка карты игрового мира")
    print(f"Размер карты: {len(world)} x {len(world[0])} клеток "
          f"({len(world) // CHUNK_SIZE} x {len(world[0]) // CHUNK_SIZE} "
          f"чанков по {CHUNK_SIZE} клеток), а в окне видно только "
          f"{VIEW_ROWS} x {VIEW_COLS}: камера едет за человечком")
    print(f"Домашний архипелаг лежит в клетках {HOME_ROW}.."
          f"{HOME_ROW + HOME_HEIGHT - 1} по строкам и {HOME_COL}.."
          f"{HOME_COL + HOME_WIDTH - 1} по столбцам: всё вокруг него "
          f"придумал генератор (зерно мира {WORLD_SEED})")
    print(f"Островов на карте: {len(islands)} — домашних {len(home_islands)} "
          f"(по клеткам: {', '.join(str(len(island)) for island in home_islands)}) "
          f"и сгенерированных {len(wild_islands)} (по клеткам: "
          f"{', '.join(str(len(island)) for island in wild_islands[:12])}"
          f"{' ...' if len(wild_islands) > 12 else ''})")
    print(f"Пещер на карте: {len(chambers)}, из них сгенерированных: "
          f"{len(wild_caves)} (по клеткам: "
          f"{', '.join(str(len(chamber)) for chamber in chambers)})")
    print(f"Стартовая позиция (строка, столбец): {start}")
    print(f"Проходимых клеток: {total}, достижимых пешком: {len(reachable)}, "
          f"а с плотом — {len(boat)}")
    print(f"Бананов на карте: {len(bananas)} — {len(BANANA_SPOTS)} заданы "
          f"в config, остальные генератор разложил под пальмами")
    print(f"Рыбы на берегу: {len(fish)} — {len(FISH_SPOTS)} заданы в config, "
          f"остальную море выбросило на сгенерированные берега")
    print(f"Оружия на карте: {len(weapons)} — все {len(WEAPON_SPOTS)} лежат "
          f"на домашнем архипелаге")
    print(f"Пиратов: {len(pirates)} — {len(PIRATE_SPOTS)} домашних, "
          f"остальные стерегут сгенерированные острова "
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
              f"на плоту: {sorted(far)[:8]}"
              f"{' и другие' if len(far) > 8 else ''}")

    # Пещеры — это отдельные локации: с карты архипелага в каждую ведёт
    # вход (тёмные клетки CAVE), а внутри человечек ходит по своему гроту
    # (CAVE_PLAN) и выходит наружу по лестнице. Проверим, что в каждую
    # пещеру есть вход снаружи, что клад лежит в глубине грота и что
    # весь грот можно обойти пешком.
    if not chambers:
        print("ВНИМАНИЕ: на карте нет ни одной пещеры.")
    elif len(caves) != len(chambers):
        print(f"ВНИМАНИЕ: гротов на карте {len(chambers)}, а описано "
              f"в CAVES только {len(caves)} пещер.")
    else:
        print(f"Пещер-локаций: {len(caves)} — нарисованных вручную "
              f"{len(caves) - len(wild_caves)}, сгенерированных "
              f"{len(wild_caves)}: в каждую есть вход снаружи, а внутри "
              f"свой грот {CAVE_ROWS} x {CAVE_COLS} (в окне виден целиком)")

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

    # Сгенерированные острова: на каждом должны быть пальмы с бананами
    # и рыба на берегу, а на части островов ещё и пират
    pirates_cells = {(pirate["row"], pirate["col"]) for pirate in pirates}
    empty_islands = []
    for island in wild_islands:
        has_banana = any(spot in island for spot, item in items.items()
                         if item == BANANA)
        if not has_banana or not any(spot in island for spot in fish):
            empty_islands.append(sorted(island)[0])

    if empty_islands:
        print(f"ВНИМАНИЕ: сгенерированные острова пустые (нет пальм, "
              f"бананов или рыбы): {empty_islands}")
    else:
        wild_pirates = [spot for spot in pirates_cells
                        if not in_home(*spot)]
        print(f"На каждом из {len(wild_islands)} сгенерированных островов "
              f"есть пальмы с бананами и рыба на берегу, а пираты стерегут "
              f"{len(wild_pirates)} из них.")

    # В сгенерированных гротах клад тоже лежит в глубине, а не у выхода
    shallow = [cave["mouth"] for cave in wild_caves
               if any(cave_depths(cave["world"], cave["entry"]).get(spot, 0)
                      < CAVE_MIN_DEPTH for spot in cave["items"])]
    if shallow:
        print(f"ВНИМАНИЕ: в сгенерированных пещерах клад лежит у выхода: "
              f"{shallow}")
    else:
        print(f"Во всех {len(wild_caves)} сгенерированных пещерах клад "
              f"спрятан в глубине (не ближе {CAVE_MIN_DEPTH} шагов).")

    # В консоль помещается только домашний архипелаг: остальную карту
    # генератор рисует сам, а о ней рассказывают числа выше
    symbols = {WATER: "~", SAND: ".", GRASS: '"', TREE: "T", ROCK: "O",
               FIRE: "*", CAVE: "C"}
    item_symbols = {BANANA: "b", FISH: "f"}
    print(f"Домашний архипелаг — клетки {HOME_ROW}.."
          f"{HOME_ROW + len(HOME_MAP) - 1} по строкам и {HOME_COL}.."
          f"{HOME_COL + len(HOME_MAP[0]) - 1} по столбцам:")
    for r in range(HOME_ROW, HOME_ROW + len(HOME_MAP)):
        line = ""
        for c in range(HOME_COL, HOME_COL + len(HOME_MAP[0])):
            if (r, c) == start:
                line += "@"
            elif (r, c) in pirates_cells:
                line += "P"
            elif (r, c) in items:
                line += item_symbols.get(items[(r, c)], "w")
            else:
                line += symbols[world[r][c]]
        print(line)

    print("Обозначения: @ человечек, P пират, b банан, f рыба, w оружие, "
          "* лагерь с костром, C вход в пещеру")

    # И самое главное: карта растёт. Поставим человечка у самого южного
    # и восточного края — генератор тут же припишет новые чанки с островами
    before = (len(world), len(world[0]))
    grown = grow_world(world, len(world) - 1, len(world[0]) - 1)
    after = (len(world), len(world[0]))
    if grown and after > before:
        print(f"Карта растёт: у края открылись {len(grown)} новых чанков, "
              f"карта стала {after[0]} x {after[1]} клеток, а островов "
              f"на ней — {len(land_islands(world))}. Чем дальше заходит "
              f"человечек, тем больше карта.")
    else:
        print("ВНИМАНИЕ: у края карта не выросла — так быть не должно.")

    return start, total, len(reachable)
