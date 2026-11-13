# -*- coding: utf-8 -*-
"""
Раздел 32. Свободная стрельба: пули бьют не только врагов.

Выстрел (X) больше не требует цели: пуля летит вдоль взгляда и бьёт
первое, что встретится — пирата, дерево или скалу. Срубленное выстрелом
дерево по-прежнему даёт брёвна, расколотая скала — камни, а в пустую
клетку или в море пуля просто гаснет. Патрон тратится за любой выстрел.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы.
"""

import island_survival_map as game


def _fly_all_bullets(world):
    """Гоняет тики анимации, пока все пули не долетят."""
    ticks = 0
    while world.bullets and ticks < 100:
        world.on_bullet_tick()
        ticks += 1


def _line_east(world, length):
    """Ставит сцену выстрела: сумку, путь на восток и линию взгляда."""
    world.reset_game()
    world.facing = (0, 1)
    row, col = world.player_row, world.player_col
    for k in range(1, length + 1):
        if world.world[row][col + k] not in game.WALKABLE:
            world.world[row][col + k] = game.SAND
    return row, col


def run(session):
    """Проверяет выстрелы по дереву, скале, в пустоту и в море."""
    print("32. Свободная стрельба")
    world = game.GameWorld()

    # 1) Выстрел в дерево: прочность падает, срубленное дерево даёт брёвна.
    row, col = _line_east(world, game.FIRE_RANGE)
    tree_col = col + 3
    world.world[row][tree_col] = game.TREE
    world.trees[(row, tree_col)] = game.TREE_STRENGTH
    world.inventory = {game.PATRON: 2}
    session.check("выстрел в дерево разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("дерево срублено одной пулей",
                  (row, tree_col) not in world.trees
                  and world.world[row][tree_col] == game.GRASS)
    session.check("брёвна от выстрела в сумке",
                  world.inventory.get(game.LOG, 0) == game.LOGS_PER_TREE)
    session.check("патрон за выстрел потрачен",
                  world.inventory.get(game.PATRON, 0) == 1)

    # 2) Выстрел в скалу: первая пуля трещит, вторая раскалывает.
    row, col = _line_east(world, game.FIRE_RANGE)
    rock_col = col + 3
    world.world[row][rock_col] = game.ROCK
    world.rocks[(row, rock_col)] = game.ROCK_STRENGTH
    world.inventory = {game.PATRON: 2}
    session.check("первый выстрел в скалу разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("скала держит первую пулю",
                  world.rocks.get((row, rock_col))
                  == game.ROCK_STRENGTH - game.PATRON_DAMAGE,
                  world.rocks.get((row, rock_col)))
    session.check("второй выстрел в скалу разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("скала расколота второй пулей",
                  (row, rock_col) not in world.rocks
                  and world.world[row][rock_col] == game.GRASS)
    session.check("камни от выстрела в сумке",
                  world.inventory.get(game.STONE, 0) == game.STONES_PER_ROCK)

    # 3) Очередь автомата срубает дерево, лишние пули догорают молча.
    row, col = _line_east(world, game.AUTOMATIC_RANGE)
    tree_col = col + 3
    world.world[row][tree_col] = game.TREE
    world.trees[(row, tree_col)] = game.TREE_STRENGTH
    world.inventory = {game.AUTOMATIC: 1, game.PATRON: 3}
    session.check("очередь в дерево разрешена", world.fire() is True)
    session.check("очередь потратила три патрона",
                  world.inventory.get(game.PATRON, 0) == 0)
    _fly_all_bullets(world)
    session.check("очередь срубила дерево", (row, tree_col) not in world.trees)
    session.check("брёвна от очереди в сумке",
                  world.inventory.get(game.LOG, 0) == game.LOGS_PER_TREE)

    # 4) Выстрел в пустоту: пуля гаснет на пределе дальности, патрон тратится.
    _line_east(world, game.FIRE_RANGE)
    world.inventory = {game.PATRON: 1}
    session.check("выстрел вдаль без цели разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("пуля погасла, ничего не задев", not world.bullets)
    session.check("патрон за выстрел потрачен",
                  world.inventory.get(game.PATRON, 0) == 0)

    # 5) Выстрел по морю: пуля тонет в первой же воде.
    _line_east(world, 4)        # путь до воды: уберёт скалу у берега
    world.inventory = {game.PATRON: 1}
    session.check("выстрел по морю разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("пуля утонула в море", "утонула" in world.message,
                  world.message)
    session.check("патрон за выстрел в воду потрачен",
                  world.inventory.get(game.PATRON, 0) == 0)

    # 6) Лук со стрелами: дальний бой без патронов.
    row, col = _line_east(world, game.BOW_RANGE)
    pirate = {"row": row, "col": col + 3, "health": 100, "damage": 5}
    world.pirates = [pirate]
    world.inventory = {game.BOW: 1, game.ARROW: 2}
    session.check("дальность лука — 10 клеток",
                  world.fire_range() == game.BOW_RANGE)
    session.check("выстрел из лука разрешён", world.fire() is True)
    session.check("стрела ушла из колчана",
                  world.inventory.get(game.ARROW, 0) == 1)
    _fly_all_bullets(world)
    session.check("стрела бьёт по 15",
                  pirate["health"] == 100 - game.ARROW_DAMAGE,
                  pirate["health"])
    session.check("подпись выстрела — лук",
                  "лук" in world.message, world.message)

    # 7) Стрелы без лука не пускают, без боезапаса стрелять нечем.
    world.inventory = {game.ARROW: 1}
    session.check("без лука стрелы не пускают",
                  world.fire() is False
                  and world.inventory.get(game.ARROW, 0) == 1)
    world.inventory = {}
    session.check("без патронов и стрел стрелять нечем",
                  world.fire() is False
                  and "Боезапас" in world.message, world.message)
