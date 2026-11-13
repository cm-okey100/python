# -*- coding: utf-8 -*-
"""
Раздел 28. Мастерская: добыча камня и крафт оружия (клавиша K).

Скалы на карте разбивают ударом, как деревья: из расколотой скалы
человечек достаёт камни. В мастерской он мастерит из брёвен, палок
и камней оружие. Доступные рецепты подсвечены, недоступные — нет,
выбранный рецепт собирают клавишей E или Enter, а сама мастерская
рисуется поверх карты без ошибок.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import Qt

import island_survival_map as game


def rock_spot_with_neighbor(session):
    """
    Ищет скалу и проходимую клетку рядом с ней.

    Возвращает (скала, сосед, направление взгляда): человечка ставят
    на соседнюю клетку и бьют в сторону скалы.
    """
    world = session.world.world
    for rock in sorted(session.world.rocks):
        for drow, dcol in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (rock[0] + drow, rock[1] + dcol)
            if not game.map_inside(world, *neighbor):
                continue
            if world[neighbor[0]][neighbor[1]] not in game.WALKABLE:
                continue
            if session.world.pirate_at(*neighbor) is not None:
                continue
            return rock, neighbor, (-drow, -dcol)
    return None, None, None


def run(session):
    """Прогоняет раздел 28: добыча камня, рецепты и мастерская."""

    print("28. Мастерская: добыча камня и крафт оружия")
    session.check("в config есть камень", game.STONE == "камень")
    session.check("в мире есть скалы", len(session.world.rocks) > 0,
          len(session.world.rocks))
    session.check("рецепты крафта заданы", len(game.CRAFT_RECIPES) >= 3,
          game.CRAFT_RECIPES)
    # В мастерской делают не только оружие, но и материалы, инструменты
    # и снадобья: результат любого рецепта — один из предметов мастерской.
    session.check("все рецепты дают предмет мастерской",
          all(recipe["item"] in game.CRAFTED_ITEMS
              for recipe in game.CRAFT_RECIPES),
          [recipe["item"] for recipe in game.CRAFT_RECIPES])
    session.check("саблю скрафтить нельзя",
          all(recipe["item"] != game.SABER for recipe in game.CRAFT_RECIPES))
    session.check("у каждого рецепта есть полка мастерской",
          all(game.craft_group(recipe["item"]) is not None
              for recipe in game.CRAFT_RECIPES),
          [recipe["item"] for recipe in game.CRAFT_RECIPES
           if game.craft_group(recipe["item"]) is None])
    session.check("патрон — материалы мастерской",
          game.craft_group(game.PATRON) == "материалы")
    session.check("лук и стрелы есть в рецептах",
          any(r["item"] == game.BOW for r in game.CRAFT_RECIPES)
          and any(r["item"] == game.ARROW for r in game.CRAFT_RECIPES))
    session.check("стрелы — материалы мастерской",
          game.craft_group(game.ARROW) == "материалы")
    session.check("шлем — доспехи мастерской",
          game.craft_group(game.HELMET) == "доспехи")

    # --- Разбиваем скалу: сначала слабым оружием, потом сильным ---------
    session.world.reset_game()
    rock, neighbor, facing = rock_spot_with_neighbor(session)
    session.check("нашлась скала с проходимой клеткой рядом",
          rock is not None, rock)
    if rock is None:
        return

    session.world.player_row, session.world.player_col = neighbor
    session.world.facing = facing
    session.world.inventory[game.STICK] = 1

    session.world.attack_ready = True
    session.check("удар по скале засчитан",
          session.world.attack(*facing) is True)
    session.check("палка скалу только надкалывает",
          session.world.rocks.get(rock)
          == game.ROCK_STRENGTH - game.WEAPON_DAMAGE[game.STICK],
          session.world.rocks.get(rock))
    session.check("скала ещё стоит на карте",
          session.world.world[rock[0]][rock[1]] == game.ROCK)

    # Топором скала раскалывается: клетка становится травой, а человечек
    # забирает камни — из них и мастерят копьё с топором
    session.world.inventory.pop(game.STICK, None)
    session.world.inventory[game.AXE] = 1
    hits = 0
    while rock in session.world.rocks and hits < 10:
        session.world.attack_ready = True
        session.world.attack(*facing)
        hits += 1

    session.check("сильное оружие раскалывает скалу",
          rock not in session.world.rocks)
    session.check("клетка скалы стала травой",
          session.world.world[rock[0]][rock[1]] == game.GRASS)
    session.check("за скалу дали камни",
          session.world.inventory.get(game.STONE) == game.STONES_PER_ROCK,
          session.world.inventory)
    session.check("камни посчитаны в статистике",
          session.world.stone_collected == game.STONES_PER_ROCK,
          session.world.stone_collected)
    session.check("в инвентаре видно камень",
          "камн" in session.world.inventory_text(),
          session.world.inventory_text())

    # Расколотая скала открыла проход — по клетке можно ходить
    session.check("расколотая скала открыла проход",
          session.world.try_move(*facing) is True
          and (session.world.player_row, session.world.player_col) == rock)

    # --- Камень в сумке идёт после брёвен, а подсказка ведёт в мастерскую
    session.world.reset_game()
    session.world.inventory[game.LOG] = 1
    session.world.inventory[game.STONE] = 1
    order = session.world.inventory_order()
    session.check("камень лежит в сумке после брёвен",
          order.index(game.LOG) < order.index(game.STONE), order)
    session.check("подсказка про камень ведёт в мастерскую",
          "(K)" in session.world.item_hint(game.STONE),
          session.world.item_hint(game.STONE))
    session.check("подсказка про палку ведёт в мастерскую",
          "мастерск" in session.world.item_hint(game.STICK),
          session.world.item_hint(game.STICK))

    # --- Рецепты: что доступно и что лучшего можно собрать --------------
    session.world.reset_game()
    session.check("из пустой сумки мастерить нечего",
          session.world.available_crafts() == []
          and session.world.best_craft() is None)
    session.check("подсказка, что не из чего мастерить",
          "не из чего" in session.world.craft_text(),
          session.world.craft_text())

    session.world.inventory[game.LOG] = 1
    session.check("из бревна можно нащепать палок",
          session.world.best_craft() == game.CRAFT_RECIPES[0],
          session.world.best_craft())
    session.world.inventory[game.STICK] = 1
    session.world.inventory[game.STONE] = 2
    session.check("с камнями доступны четыре рецепта",
          len(session.world.available_crafts()) == 4,
          session.world.available_crafts())
    session.world.inventory[game.STONE] = 1
    session.check("лучший рецепт — копьё: на топор камней не хватает",
          session.world.best_craft() == game.CRAFT_RECIPES[1],
          session.world.best_craft())

    # --- Крафт: материалы списываются, предмет попадает в сумку ---------
    session.world.reset_game()
    session.world.inventory[game.LOG] = 1
    session.check("смастерить палки можно",
          session.world.craft(game.CRAFT_RECIPES[0]) is True)
    session.check("палки попали в сумку",
          session.world.inventory.get(game.STICK) == 2, session.world.inventory)
    session.check("бревно ушло на палки",
          game.LOG not in session.world.inventory, session.world.inventory)
    session.check("счётчик крафта растёт", session.world.crafted == 1,
          session.world.crafted)

    session.world.inventory[game.STONE] = 1
    session.check("смастерить копьё можно",
          session.world.craft(game.CRAFT_RECIPES[1]) is True)
    session.check("копьё стало лучшим оружием",
          session.world.inventory.get(game.SPEAR) == 1
          and session.world.weapon_name() == game.SPEAR,
          (session.world.inventory, session.world.weapon_name()))
    session.check("палка и камень ушли на копьё",
          session.world.inventory.get(game.STICK, 0) == 1
          and game.STONE not in session.world.inventory,
          session.world.inventory)

    # Не хватает материалов: ничего не тратится
    session.world.reset_game()
    session.world.inventory[game.STONE] = 1
    session.check("без палки копьё не собрать",
          session.world.craft(game.CRAFT_RECIPES[1]) is False)
    session.check("камни не потрачены на неудачу",
          session.world.inventory.get(game.STONE) == 1, session.world.inventory)
    session.check("подсказка, чего не хватает",
          "Не хватает" in session.world.message, session.world.message)

    session.world.inventory[game.STICK] = 1
    session.check("с палкой и камнем топор всё ещё не собрать",
          session.world.craft(game.CRAFT_RECIPES[2]) is False)
    session.world.inventory[game.STONE] = 2
    session.check("с двумя камнями топор получается",
          session.world.craft(game.CRAFT_RECIPES[2]) is True)
    session.check("топор попал в сумку",
          session.world.inventory.get(game.AXE) == 1, session.world.inventory)
    session.check("топор усилил удар человечка",
          session.world.weapon_name() == game.AXE
          and session.world.attack_damage() == game.WEAPON_DAMAGE[game.AXE],
          session.world.attack_damage())

    # --- Кирка: сестра топора, но для скал -------------------------------
    session.world.reset_game()
    session.world.inventory[game.STICK] = 2
    session.world.inventory[game.STONE] = 2
    pickaxe_recipe = next(r for r in game.CRAFT_RECIPES
                          if r["item"] == game.PICKAXE)
    session.check("кирку можно смастерить из двух палок и двух камней",
          session.world.craft(pickaxe_recipe) is True)
    session.check("кирка лежит в сумке",
          session.world.inventory.get(game.PICKAXE) == 1,
          session.world.inventory)

    rock, neighbor, facing = rock_spot_with_neighbor(session)
    session.check("нашлась ещё одна скала рядом", rock is not None, rock)
    session.world.player_row, session.world.player_col = neighbor
    session.world.facing = facing
    session.world.attack_ready = True
    session.check("киркой по скале ударили",
          session.world.attack(*facing) is True)
    session.check("кирка расколола скалу с одного удара",
          rock not in session.world.rocks)
    session.check("кирка выбила камни из скалы",
          session.world.inventory.get(game.STONE, 0) == game.STONES_PER_ROCK,
          session.world.inventory)


    # --- Окно мастерской: открытие, выбор и сборка клавишей ------------
    session.world.reset_game()
    session.check("мастерская сначала закрыта",
          session.world.craft_open is False)
    session.press(Qt.Key_K)
    session.check("K открывает мастерскую", session.world.craft_open is True)
    session.press(Qt.Key_K)
    session.check("K закрывает мастерскую", session.world.craft_open is False)

    # Сумку и мастерскую разом не открывают
    session.press(Qt.Key_I)
    session.check("I открывает сумку", session.world.inventory_open is True)
    session.press(Qt.Key_K)
    session.check("K закрывает сумку и открывает мастерскую",
          session.world.craft_open is True
          and session.world.inventory_open is False,
          (session.world.craft_open, session.world.inventory_open))
    session.press(Qt.Key_I)
    session.check("I закрывает мастерскую и открывает сумку",
          session.world.inventory_open is True
          and session.world.craft_open is False,
          (session.world.craft_open, session.world.inventory_open))
    session.press(Qt.Key_I)     # закрыть сумку

    # Стрелки и цифры листают рецепты, человечек при этом не ходит
    session.press(Qt.Key_K)
    steps_before = session.world.steps
    session.check("выбран первый рецепт",
          session.world.selected_recipe() == game.CRAFT_RECIPES[0],
          session.world.selected_recipe())
    session.press(Qt.Key_Down)
    session.check("стрелка вниз листает рецепты",
          session.world.selected_recipe() == game.CRAFT_RECIPES[1],
          session.world.selected_recipe())
    session.press(Qt.Key_Up)
    session.check("стрелка вверх возвращает выбор",
          session.world.selected_recipe() == game.CRAFT_RECIPES[0])
    session.press(Qt.Key_3)
    session.check("цифра 3 выбирает третий рецепт",
          session.world.selected_recipe() == game.CRAFT_RECIPES[2],
          session.world.selected_recipe())
    session.check("от клавиш мастерской человечек не ходит",
          session.world.steps == steps_before, session.world.steps)

    # E собирает выбранный рецепт, автоповтор — нет
    session.world.inventory[game.LOG] = 1
    session.world.craft_index = 0
    session.press(Qt.Key_E, autorep=True)
    session.check("автоповтор E ничего не мастерит",
          game.STICK not in session.world.inventory, session.world.inventory)
    session.press(Qt.Key_E)
    session.check("E мастерит выбранный рецепт",
          session.world.inventory.get(game.STICK) == 2, session.world.inventory)
    session.check("бревно ушло на палки",
          game.LOG not in session.world.inventory)

    # На экране финала мастерская не открывается и не мастерит
    session.world.reset_game()
    session.world.finish_game()
    session.press(Qt.Key_K)
    session.check("на экране финала мастерская не открывается",
          session.world.craft_open is False)
    session.check("подсказка финала с Esc на месте",
          "Esc" in session.world.message, session.world.message)

    session.world.reset_game()
    session.world.craft_open = True
    session.world.finish_game()
    session.check("на экране финала мастерская закрыта",
          session.world.craft_open is False)


    # --- Отрисовка: окно мастерской, камень в сумке и финал -------------
    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.LOG] = 2
    session.world.inventory[game.STICK] = 1
    session.world.inventory[game.STONE] = 2
    session.world.craft_open = True
    session.world.craft_index = 1
    session.render()
    session.check("окно мастерской с материалами рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.reset_game()
    session.world.craft_open = True
    session.render()
    session.check("мастерская без материалов рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.STONE] = 3
    session.render()
    session.check("камень в сумке и на панели рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.AXE] = 1
    session.world.inventory[game.PICKAXE] = 1
    session.world.crafted = 2
    session.world.stone_collected = 4
    session.render()
    session.check("панель со статистикой мастерской рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

