# -*- coding: utf-8 -*-
"""
Автогенерация архипелага: чанки, острова, пальмы, скалы и пещеры.

Карта мира не нарисована целиком заранее: её собирают чанками по
CHUNK_SIZE x CHUNK_SIZE клеток. Домашний архипелаг нарисован вручную
(HOME_MAP), а всё вокруг генератор придумывает сам:

  * в чанке может появиться остров — неровный блин песка и травы
    с пальмами, скалами и, если повезёт, тёмным входом в грот;
  * тут же решается, где лежат бананы (под пальмами), где на берегу
    валяется рыба и где стережёт остров пират;
  * под островом генератор выкапывает пещеру — грот-лабиринт с кладом
    в глубине (generated_cave_map() и cave_loot()).

Всё это детерминировано: у каждого чанка свой генератор случайных чисел
(зерно мира WORLD_SEED плюс номера чанка), поэтому один и тот же мир
получается и при запуске игры, и после клавиши R.

Чем дальше заходит человечек, тем больше карта: когда он подходит к краю
открытого мира, grow_world() в island_game/world.py достраивает чанки
на юге и востоке — и там появляются новые острова и пещеры.
"""

import math
import random

from .config import *                # noqa: F401,F403


# ---------------------------------------------------------------------------
# Общие мелочи: расстояния, соседи и ключи чанков
# ---------------------------------------------------------------------------
def steps_between(first, second):
    """Сколько шагов по клеткам между двумя точками (без диагоналей)."""
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def neighbors4(row, col):
    """Четыре соседние клетки: вверх, вниз, влево и вправо."""
    return ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1))


def chunk_of(row, col):
    """Чанк, в котором лежит клетка карты."""
    return (row // CHUNK_SIZE, col // CHUNK_SIZE)


def chunk_random(seed, chunk_row, chunk_col):
    """Свой генератор случайных чисел для каждого чанка мира."""
    return random.Random(f"{seed}:{chunk_row}:{chunk_col}")




# ---------------------------------------------------------------------------
# Остров: неровный блин травы, пальм, скал и пещеры
# ---------------------------------------------------------------------------
def trim_island(cells, center):
    """
    Оставляет от острова не больше ISLAND_MAX_TILES клеток.

    Так сгенерированный остров никогда не вырастает больше домашнего:
    лишние клетки убираются с самого края, поэтому берег становится
    только ровнее, а не распадается на куски.
    """
    if len(cells) <= ISLAND_MAX_TILES:
        return cells

    cells.sort(key=lambda spot: (-steps_between(spot, center), spot))
    return sorted(cells[:ISLAND_MAX_TILES])


def biggest_part(cells):
    """
    Оставляет самую большую связную часть острова.

    Клетки острова соединяются вверх, вниз, влево и вправо: если берег
    получился с оторванным кусочком, он отбрасывается, чтобы остров
    остался одним куском суши.
    """
    remaining = set(cells)
    best = []

    while remaining:
        start = min(remaining)
        remaining.discard(start)
        part = {start}
        queue = [start]

        while queue:
            row, col = queue.pop()
            for spot in neighbors4(row, col):
                if spot in remaining:
                    remaining.discard(spot)
                    part.add(spot)
                    queue.append(spot)

        if len(part) > len(best):
            best = part

    return sorted(best)


def island_cells(top, left, rnd):
    """
    Придумывает форму острова: неровный блин вокруг середины чанка.

    Берег получается извилистым: радиус клетки колеблется синусоидами
    со случайными амплитудами, поэтому остров не похож на ровный круг.
    Центр держится подальше от краёв чанка, чтобы острова из соседних
    чанков никогда не слиплись в один.
    """
    radius = rnd.randint(ISLAND_MIN_RADIUS, ISLAND_MAX_RADIUS)
    wobble = [(rnd.uniform(0, math.tau), rnd.uniform(0.10, 0.30))
              for _ in range(3)]

    reach = int(math.ceil(radius * 1.35))
    margin = reach + 2          # столько клеток моря остаётся до края чанка
    center = (rnd.randint(margin, CHUNK_SIZE - 1 - margin),
              rnd.randint(margin, CHUNK_SIZE - 1 - margin))

    cells = []
    for drow in range(-reach, reach + 1):
        for dcol in range(-reach, reach + 1):
            distance = math.hypot(drow, dcol)
            angle = math.atan2(drow, dcol)
            edge = float(radius)
            for index, (phase, amplitude) in enumerate(wobble):
                edge += radius * amplitude * math.sin((index + 2) * angle
                                                      + phase)
            if distance <= edge:
                cells.append((top + center[0] + drow,
                              left + center[1] + dcol))

    middle = (top + center[0], left + center[1])
    return biggest_part(trim_island(sorted(cells), middle))


def carve_island(world, top, left, rnd):
    """Высыпает в чанке остров: заливает его травой и возвращает клетки."""
    cells = island_cells(top, left, rnd)
    for row, col in cells:
        world[row][col] = GRASS
    return cells

def cave_key(seed, chunk_row, chunk_col):
    """Ключ пещеры чанка: по нему грот собирается заново после перезапуска."""
    return f"{seed}:cave:{chunk_row}:{chunk_col}"


def empty_plan():
    """Пустой план чанка: в нём только море, ни острова, ни находок."""
    return {"island": [], "trees": [], "rocks": [], "bananas": [],
            "fish": [], "pirates": []}


# ---------------------------------------------------------------------------
# Украшения острова: пальмы, скалы, бананы, рыба и пират
# ---------------------------------------------------------------------------
def walkable_cells(world, cells):
    """Проходимые клетки острова: трава и пол грота (пальмы и скалы — нет)."""
    return {spot for spot in cells if world[spot[0]][spot[1]] in WALKABLE}


def connected(walkable):
    """Правда ли все проходимые клетки острова связаны между собой."""
    if not walkable:
        return True

    start = min(walkable)
    seen = {start}
    queue = [start]

    while queue:
        row, col = queue.pop()
        for spot in neighbors4(row, col):
            if spot in walkable and spot not in seen:
                seen.add(spot)
                queue.append(spot)

    return len(seen) == len(walkable)


def place_decor(world, walkable, blocked, count, tile, spacing, rnd):
    """
    Ставит count украшений (пальм или скал), не разрезая остров надвое.

    Каждая клетка проверяется на связность: если украшение перекрыло бы
    единственную тропинку, оно не ставится. spacing — на сколько клеток
    украшения отстоят друг от друга и от входа в грот.
    """
    spots = []
    free = sorted(walkable - set(blocked))
    rnd.shuffle(free)

    for spot in free:
        if len(spots) >= count:
            break
        if spot not in walkable:
            continue
        if any(steps_between(spot, other) < spacing for other in blocked):
            continue
        if not connected(walkable - {spot}):
            continue            # украшение перекрыло бы тропинку

        world[spot[0]][spot[1]] = tile
        walkable.discard(spot)
        blocked.add(spot)
        spots.append(spot)

    return spots


def decorate(world, cells, rnd, blocked):
    """
    Расставляет на острове пальмы и скалы, не разрезая его надвое.

    Пальмы растут просторно — через клетку, — но если остров маленький,
    они встают теснее: на каждом сгенерированном острове должно вырасти
    ISLAND_TREES пальм, потому что под каждой появится банан. Скалы
    лежат рядом с ними, но так, чтобы к пальмам и ко входу в грот
    оставался проход (это и проверяет place_decor).
    Возвращает клетки пальм.
    """
    walkable = walkable_cells(world, cells)

    trees = place_decor(world, walkable, blocked, ISLAND_TREES, TREE, 2, rnd)
    if len(trees) < ISLAND_TREES:
        trees += place_decor(world, walkable, blocked,
                             ISLAND_TREES - len(trees), TREE, 1, rnd)

    place_decor(world, walkable, blocked, ISLAND_ROCKS, ROCK, 1, rnd)
    return sorted(trees)


def carve_cave(world, cells, rnd):
    """
    Прячет в середине острова тёмный вход в грот.

    Грот — это несколько клеток CAVE, соединённых в одно тёмное пятно:
    шагнув в такую клетку, человечек попадает в отдельную локацию, где
    и спрятан клад. Клетки грота выбираются у самой середины острова
    и растут в стороны от неё, поэтому грот всегда один и всегда
    окружён землёй. Пол грота проходим — остров от него не распадается.
    """
    if rnd.random() >= CAVE_CHANCE:
        return []
    if len(cells) < CAVE_CELLS + ISLAND_TREES + ISLAND_ROCKS:
        return []

    middle = (sum(spot[0] for spot in cells) // len(cells),
              sum(spot[1] for spot in cells) // len(cells))
    center = min(cells, key=lambda spot: (steps_between(spot, middle), spot))

    cave = [center]
    while len(cave) < CAVE_CELLS:
        next_to = sorted({spot for own in cave for spot in neighbors4(*own)
                          if spot in cells and spot not in cave},
                         key=lambda spot: (steps_between(spot, middle), spot))
        if not next_to:
            break
        cave.append(next_to[0])

    for spot in cave:
        world[spot[0]][spot[1]] = CAVE
    return sorted(cave)


def banana_spots(world, trees, blocked):
    """
    Кладёт банан под каждой пальмой.

    Банан лежит на проходимой клетке рядом с пальмой — до него человечек
    дойдёт пешком. Если все соседние клетки заняты, банана тут не будет.
    """
    spots = []
    for row, col in sorted(trees):
        for spot in neighbors4(row, col):
            if spot in blocked or spot in spots:
                continue
            if world[spot[0]][spot[1]] == GRASS:
                spots.append(spot)
                break
    return sorted(spots)


def fish_spots(world, cells, rnd, blocked):
    """
    Раскладывает рыбу на берегу: её выбрасывает на песок морем.

    Берег — это проходимая клетка острова, у которой соседняя клетка —
    море. Рыба на сгенерированных островах такая же, как на домашних.
    """
    beach = [spot for spot in sorted(cells)
             if spot not in blocked
             and world[spot[0]][spot[1]] == GRASS
             and any(world[r][c] == WATER for r, c in neighbors4(*spot))]
    rnd.shuffle(beach)
    return sorted(beach[:ISLAND_FISH])


def pirate_spots(world, cells, rnd, blocked):
    """
    Оставляет на острове пирата — если остров достаточно велик.

    Пират есть не на каждом острове (ISLAND_PIRATE_CHANCE), и стоит он
    на проходимой клетке подальше от старта человечка: ближе
    PIRATE_SPAWN_DISTANCE пираты не появляются, поэтому рядом с лагерем
    на домашнем острове пиратов с генератора не бывает.
    """
    if rnd.random() >= ISLAND_PIRATE_CHANCE:
        return []                   # на этом острове пирата нет
    if len(cells) < ISLAND_MIN_PIRATE_TILES:
        return []

    free = [spot for spot in cells
            if spot not in blocked and world[spot[0]][spot[1]] == GRASS]
    if not free:
        return []

    pirate = sorted(free, key=lambda spot: (-steps_between(spot, START),
                                            spot))[0]
    if steps_between(pirate, START) < PIRATE_SPAWN_DISTANCE:
        return []

    return [pirate for _ in range(ISLAND_PIRATES)]


# ---------------------------------------------------------------------------
# Чанк целиком: остров плюс всё, что на нём нашлось
# ---------------------------------------------------------------------------
def generate_chunk(world, chunk_row, chunk_col, seed=WORLD_SEED):
    """
    Заполняет один чанк карты: море, остров, пальмы, клад и пирата.

    Сначала весь чанк заливается морем, а потом в нём — с шансом
    ISLAND_CHANCE — появляется остров. Возвращается план чанка:

        island  — клетки острова;
        trees   — где растут пальмы;
        rocks   — где лежат скалы (из них берут камни на крафт);
        bananas — где лежат бананы (под пальмами);
        fish    — где на берегу валяется рыба;
        pirates — где стоит пират.

    План складывается в world.plans: по нему build_items() кладёт
    предметы, build_trees() берёт деревья, build_rocks() — скалы,
    а build_pirates() — пиратов.
    """
    top = chunk_row * CHUNK_SIZE
    left = chunk_col * CHUNK_SIZE
    rnd = chunk_random(seed, chunk_row, chunk_col)

    for row in range(top, top + CHUNK_SIZE):
        for col in range(left, left + CHUNK_SIZE):
            world[row][col] = WATER

    plan = empty_plan()
    if rnd.random() >= ISLAND_CHANCE:
        return plan                     # в чанке только открытое море

    cells = carve_island(world, top, left, rnd)
    if not cells:
        return plan

    # Порядок важен: сначала грот, потом рыба на берегу (чтобы её не заняли
    # пальмы), потом сами пальмы и только затем бананы под ними
    blocked = set(carve_cave(world, cells, rnd))

    fish = fish_spots(world, cells, rnd, blocked)
    blocked.update(fish)

    trees = decorate(world, cells, rnd, blocked)
    blocked.update(trees)

    bananas = banana_spots(world, trees, blocked)

    # Скалы уже стоят на карте: генератор отмечает их в плане, чтобы
    # человечек мог их разбить и взять камни на крафт (build_rocks)
    rocks = sorted((row, col) for row, col in cells
                   if world[row][col] == ROCK)

    plan.update({
        "island": cells,
        "trees": trees,
        "rocks": rocks,
        "bananas": bananas,
        "fish": fish,
        "pirates": pirate_spots(world, cells, rnd, blocked | set(bananas)),
    })
    return plan


# ---------------------------------------------------------------------------
# Пещера: грот-лабиринт под сгенерированным островом
# ---------------------------------------------------------------------------
def dig_cell(cave_map, spot):
    """Выкапывает одну клетку грота: True, если это и правда новый ход."""
    if not (1 <= spot[0] < CAVE_ROWS - 1 and 1 <= spot[1] < CAVE_COLS - 1):
        return False                # за краем грота глухая скала
    if spot == (CAVE_EXIT_ROW, CAVE_EXIT_COL):
        return False                # лестницу не заваливает
    if cave_map[spot[0]][spot[1]] != CAVE_WALL:
        return False                # этот ход уже выкопан

    cave_map[spot[0]][spot[1]] = CAVE
    return True


def dig_path(cave_map, start, target, rnd, floor):
    """
    Копает извилистый ход от первой клетки грота к дальнему углу.

    Ход всегда доходит до цели: генератор шагает к ней, а по дороге
    иногда сворачивает вбок — поэтому коридор получается кривым, как
    настоящий ход в скале. Дальний угол и даёт гроту глубину, куда
    потом прячут клад.
    """
    row, col = start
    for _ in range(CAVE_ROWS * CAVE_COLS):
        if (row, col) == target:
            break

        if row != target[0]:
            drow = 1 if row < target[0] else -1
            dcol = 0
            if rnd.random() < 0.35:     # шаг вбок: коридор получается кривым
                drow, dcol = 0, rnd.choice((-1, 1))
        else:
            dcol = 1 if col < target[1] else -1
            drow = 0
            if rnd.random() < 0.35:
                drow, dcol = rnd.choice((-1, 1)), 0

        spot = (row + drow, col + dcol)
        if dig_cell(cave_map, spot):
            row, col = spot
            floor.append(spot)

    return floor


def generated_cave_map(seed_key):
    """
    Выкапывает пещеру: грот-лабиринт с лестницей на выход.

    Пещера — отдельная локация со своей картой CAVE_ROWS x CAVE_COLS.
    Сначала генератор копает ход от лестницы в дальний угол — так в гроте
    точно есть глубина, где прячут клад, — а потом добавляет к ходу
    ответвления. Поэтому каждый грот получается своим, всегда проходимым
    целиком и всегда с кладом в глубине, а не у выхода.
    """
    rnd = random.Random(seed_key)
    cave_map = [[CAVE_WALL] * CAVE_COLS for _ in range(CAVE_ROWS)]
    cave_map[CAVE_EXIT_ROW][CAVE_EXIT_COL] = CAVE_EXIT

    entry = (CAVE_EXIT_ROW, CAVE_EXIT_COL + 1)
    cave_map[entry[0]][entry[1]] = CAVE
    floor = [entry]

    # Дальний угол грота: туда ведёт первый ход, там и будет глубина
    target = (rnd.randint(CAVE_ROWS - 4, CAVE_ROWS - 2),
              rnd.randint(CAVE_COLS - 4, CAVE_COLS - 2))
    dig_path(cave_map, entry, target, rnd, floor)

    # Ответвления от выкопанных клеток: получается грот-лабиринт
    for _ in range(CAVE_DIG_STEPS):
        row, col = rnd.choice(floor[-CAVE_BRANCH:])
        drow, dcol = rnd.choice(((-1, 0), (1, 0), (0, -1), (0, 1)))
        spot = (row + drow, col + dcol)
        if dig_cell(cave_map, spot):
            floor.append(spot)

    return cave_map


def cave_loot(seed_key):
    """Что лежит в сгенерированном гроте: набор из CAVE_LOOT_TABLE."""
    return list(random.Random(seed_key + ":loot").choice(CAVE_LOOT_TABLE))


