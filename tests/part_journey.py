# -*- coding: utf-8 -*-
"""
Раздел 25. Сквозное прохождение: к дальнему острову и обратно.

Человечек проходит игру целиком, как игрок: находит топор,
рубит лес, сколачивает плот на берегу, гребёт по морю на
дальний остров архипелага, собирает там бананы, возвращается
домой и складывает в лагере сигнальный костёр — только так
его забирают спасатели. Так проверяется вся новая карта:
до дальних островов не дойти пешком, но плот их связывает.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


class Journey:
    """Человечек, который сам ходит по карте: шаг за шагом, как игрок."""

    def __init__(self, session):
        self.world = session.world
        self.world.reset_game()
        self.world.pirates = []      # пираты не мешают сквозной проверке

    def position(self):
        """Где человечек стоит сейчас: (строка, столбец)."""
        return (self.world.player_row, self.world.player_col)

    def _go(self, target, view, limit):
        """Шагает по карте view к клетке target, пока не дойдёт."""
        for _ in range(limit):
            if self.position() == target:
                return True

            step = game.next_step_towards(view, self.position(), target)
            if step is None:
                return False

            if not self.world.try_move(step[0] - self.world.player_row,
                                       step[1] - self.world.player_col):
                return False

        return self.position() == target

    def walk(self, target, limit=400):
        """Идёт к клетке по суше: деревья и скалы поиск пути обходит."""
        return self._go(target, self.world.world, limit)

    def walk_avoiding_caves(self, target, limit=400):
        """
        Идёт по острову, не заходя по дороге в пещеры.

        Поиск пути идёт по карте, на которой входы в гроты считаются
        глухой скалой: иначе человечек свернул бы в тёмную пещеру
        и оказался бы в другой локации, не дойдя до цели.
        """
        view = [[game.ROCK if tile == game.CAVE else tile for tile in row]
                for row in self.world.world]
        return self._go(target, view, limit)

    def walk_in_cave(self, target, limit=400):
        """
        Идёт по гроту, не наступая на лестницу.

        Шаг на клетку с лестницей выводит из пещеры на остров, поэтому
        для поиска пути она считается глухой скалой: так человечек
        обходит весь грот и не выходит наружу раньше времени.
        """
        view = [[game.CAVE_WALL if tile == game.CAVE_EXIT else tile
                 for tile in row] for row in self.world.world]
        return self._go(target, view, limit)

    def sail(self, target, limit=400):
        """
        Гребёт к морской клетке — так же, как игрок гребит стрелками.

        Для поиска пути вода считается проходимой, а клетка с плотом
        «водой» становится специально: с неё человечек и отчаливает.
        """
        water = [[game.GRASS if tile == game.WATER else game.ROCK
                  for tile in row] for row in self.world.world]
        row, col = self.world.raft_spot
        water[row][col] = game.GRASS
        return self._go(target, water, limit)

    def step(self, target):
        """Делает один шаг к соседней клетке: это посадка на плот или сход."""
        return self.world.try_move(target[0] - self.world.player_row,
                                   target[1] - self.world.player_col)

    def chop_until(self, logs_needed):
        """Рубит деревья рядом, пока в сумке не станет хватать брёвен."""
        while self.world.logs_in_inventory() < logs_needed:
            position = self.position()
            trees = [spot for spot in self.world.trees
                     if game.manhattan(spot, position) <= 10]
            if not trees:
                return False

            spot = min(trees, key=lambda tile: game.manhattan(tile, position))
            approach = game.neighbor_tiles(self.world.world, *spot)
            if not approach or not self.walk(approach[0]):
                return False

            if not self.world.attack(spot[0] - self.world.player_row,
                                     spot[1] - self.world.player_col):
                return False

            self.world.attack_ready = True        # пауза между ударами кончилась

        return True


def home_shore(world):
    """
    Ищет берег рядом с домашним лагерем и морскую клетку перед ним.

    Возвращает (берег, вода): на берегу человечек собирает плот,
    а морская клетка — то место, куда плот встанет.
    """
    foot = game.reachable_tiles(world.world, game.START)

    for spot in game.beach_raft_spots(world.world, foot):
        water = game.sea_neighbors(world.world, *spot)
        if water and game.manhattan(spot, game.START) <= 12:
            drow, dcol = water[0]
            return spot, (spot[0] + drow, spot[1] + dcol)

    return None, None


def gate_on_island(world, island):
    """
    Ищет причал на острове: берег и морскую клетку рядом.

    Возвращает (берег, вода): с этой морской клетки человечек на плоту
    сходит на берег острова. Если берега нет, возвращает (None, None).
    """
    for tile in sorted(island):
        if world.world[tile[0]][tile[1]] not in game.WALKABLE:
            continue

        water = game.sea_neighbors(world.world, *tile)
        if water:
            drow, dcol = water[0]
            return tile, (tile[0] + drow, tile[1] + dcol)

    return None, None


def far_gate(world):
    """
    Ищет причал на дальнем острове — до него пешком не дойти.

    Возвращает (остров, берег, вода): туда добираются только на плоту.
    """
    home = game.reachable_tiles(world.world, game.START)
    far_islands = [island for island in game.land_islands(world.world)
                   if island.isdisjoint(home)]

    for island in far_islands:
        landing, water_cell = gate_on_island(world, island)
        if landing is not None:
            return island, landing, water_cell

    return None, None, None


def run(session):
    """Прогоняет раздел 25: плот, дальний остров и сигнальный костёр."""

    print("25. Сквозное прохождение: к дальнему острову и домой")
    journey = Journey(session)
    world = journey.world

    # 1. Топор и лес: на плот и сигнальный костёр нужно 12 брёвен
    need = game.RAFT_LOGS + game.SIGNAL_FIRE_LOGS
    axe_spot = next((r, c) for r, c, weapon in game.WEAPON_SPOTS
                    if weapon == game.AXE)
    session.check("человечек дошёл до топора", journey.walk(axe_spot) is True)
    session.check("топор в руках", world.weapon_name() == game.AXE)
    session.check("лес заготовлен и на плот, и на костёр",
          journey.chop_until(need) is True, world.trees.keys())
    session.check(f"брёвен в сумке не меньше {need}",
          world.logs_in_inventory() >= need, world.logs_in_inventory())

    # 2. Плот на берегу рядом с лагерем
    beach, raft_cell = home_shore(world)
    session.check("рядом с лагерем есть берег, откуда столкнуть плот",
          beach is not None and raft_cell is not None, (beach, raft_cell))
    session.check("человечек дошёл до берега", journey.walk(beach) is True)

    world.facing = (raft_cell[0] - beach[0], raft_cell[1] - beach[1])
    session.check("плот собран", world.build() is True, world.message)
    session.check("плот встал на воду",
          world.world[raft_cell[0]][raft_cell[1]] == game.RAFT, raft_cell)
    session.check("человечек взошёл на плот",
          journey.step(raft_cell) is True and world.on_raft is True)

    # 3. Дальний остров: пешком туда не дойти, только на плоту
    island, landing, water_cell = far_gate(world)
    session.check("на дальнем острове есть причал",
          island is not None and landing is not None, (landing, water_cell))
    session.check("человечек доплыл до дальнего острова",
          journey.sail(water_cell) is True, journey.position())
    session.check("человечек сошёл на дальний берег",
          journey.step(landing) is True and world.on_raft is False)

    bananas = [spot for spot in game.BANANA_SPOTS if spot in island]
    session.check("на дальнем острове растут бананы", len(bananas) >= 3, bananas)
    session.check("человечек дошёл до банана", journey.walk(bananas[0]) is True)
    session.check("банан с дальнего острова попал в сумку",
          world.inventory.get(game.BANANA, 0) >= 1, world.inventory)

    # 4. Домой — на том же плоту, который ждёт у берега
    session.check("человечек вернулся к плоту", journey.walk(landing) is True)
    session.check("человечек снова на борту",
          journey.step(water_cell) is True and world.on_raft is True)
    session.check("человечек доплыл домой", journey.sail(raft_cell) is True,
          journey.position())
    session.check("человечек сошёл на домашний берег",
          journey.step(beach) is True and world.on_raft is False)

    # 5. Сигнальный костёр: единственный путь домой
    camps = [spot for spot in game.reachable_tiles(world.world,
                                                   journey.position())
             if world.world[spot[0]][spot[1]] == game.FIRE]
    session.check("до лагеря с костром можно дойти", journey.walk(camps[0]) is True)
    session.check("брёвен на костёр хватает",
          world.logs_in_inventory() >= game.SIGNAL_FIRE_LOGS,
          world.logs_in_inventory())

    world.facing = (0, 1)
    session.check("сигнальный костёр сложен", world.build() is True, world.message)
    session.check("человечка забрали спасатели",
          world.won is True and world.win_reason == game.WIN_FIRE)
    session.check("игра окончена", world.game_over is True)
