# -*- coding: utf-8 -*-
"""
Разделы 21-22. Сумка с предметами.

Клавиша I открывает сумку, слоты идут в одном порядке,
в сумке можно выбрать предмет и использовать его, а сама
сумка и панель со слотами рисуются без ошибок.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import Qt

import island_survival_map as game


def run(session):
    """Прогоняет разделы 21-22: сумка и её отрисовка."""

    print("21. Сумка с предметами прямо на карте")
    session.world.reset_game()
    session.check("сначала сумка пуста", session.world.inventory_order() == [],
          session.world.inventory_order())
    session.check("в пустой сумке нечего выбрать", session.world.selected_item() is None)
    session.check("подсказка для пустой сумки", "пуста" in session.world.item_hint(None),
          session.world.item_hint(None))

    # Клавиша I открывает и закрывает сумку
    session.check("сумка сначала закрыта", session.world.inventory_open is False)
    session.press(Qt.Key_I)
    session.check("I открывает сумку", session.world.inventory_open is True)
    session.press(Qt.Key_I)
    session.check("I закрывает сумку", session.world.inventory_open is False)

    # Собираем разные предметы: банан, рыбу, оружие, бревно и готовое блюдо
    stick_spot = next((r, c) for r, c, weapon in game.WEAPON_SPOTS
                      if weapon == game.STICK)
    session.world.player_row, session.world.player_col = game.BANANA_SPOTS[0]
    session.world.pick_up()
    session.world.player_row, session.world.player_col = game.FISH_SPOTS[0]
    session.world.pick_up()
    session.world.player_row, session.world.player_col = stick_spot
    session.world.pick_up()                       # палка
    session.world.inventory[game.LOG] = 3
    session.world.inventory[game.BAKED_BANANA] = 1

    session.check("предметы в сумке идут по порядку слотов",
          session.world.inventory_order() == [game.BANANA, game.FISH, game.BAKED_BANANA,
                                      game.STICK, game.LOG],
          session.world.inventory_order())
    session.check("первый слот — еда", session.world.selected_item() == game.BANANA,
          session.world.selected_item())
    session.check("подсказка про банан", "E" in session.world.item_hint(game.BANANA),
          session.world.item_hint(game.BANANA))
    session.check("подсказка про рыбу", "костра" in session.world.item_hint(game.FISH),
          session.world.item_hint(game.FISH))
    session.check("подсказка про бревно", "плот" in session.world.item_hint(game.LOG),
          session.world.item_hint(game.LOG))
    session.check("подсказка про оружие", "урон" in session.world.item_hint(game.STICK),
          session.world.item_hint(game.STICK))

    # Пока сумка открыта, клавиши работают по ней, а человечек не ходит
    session.world.inventory_open = True
    steps_before = session.world.steps
    position_before = (session.world.player_row, session.world.player_col)

    session.press(Qt.Key_Right)
    session.check("стрелка вправо листает слоты",
          session.world.selected_item() == game.FISH, session.world.selected_item())
    session.press(Qt.Key_Left)
    session.check("стрелка влево возвращает выбор", session.world.selected_item() == game.BANANA)
    session.press(Qt.Key_D)
    session.check("D тоже листает сумку", session.world.selected_item() == game.FISH)
    session.check("человечек при этом не ходит",
          session.world.steps == steps_before
          and (session.world.player_row, session.world.player_col) == position_before)

    session.press(Qt.Key_3)
    session.check("цифра 3 выбирает третий слот",
          session.world.selected_item() == game.BAKED_BANANA, session.world.selected_item())

    # В сумке можно использовать выбранный предмет
    session.world.health = 50
    session.press(Qt.Key_E)
    session.check("блюдо из сумки съедено",
          session.world.health == 50 + game.DISH_HEAL[game.BAKED_BANANA], session.world.health)
    session.check("блюдо ушло из сумки", game.BAKED_BANANA not in session.world.inventory,
          session.world.inventory)

    session.press(Qt.Key_1)
    session.check("выбор ушёл на первый слот", session.world.selected_item() == game.BANANA)
    session.press(Qt.Key_E, autorep=True)
    session.check("автоповтор E предмет не съедает",
          session.world.inventory.get(game.BANANA) == 1, session.world.inventory)
    session.press(Qt.Key_E)
    session.check("банан из сумки съеден",
          game.BANANA not in session.world.inventory, session.world.inventory)

    session.press(Qt.Key_1)
    session.check("теперь первый слот — рыба", session.world.selected_item() == game.FISH,
          session.world.selected_item())
    session.press(Qt.Key_E)
    session.check("сырую рыбу из сумки не едят", "костр" in session.world.message, session.world.message)
    session.check("рыба осталась в сумке",
          session.world.inventory.get(game.FISH) == 1, session.world.inventory)

    # Сумка пуста: использовать нечего
    session.world.reset_game()
    session.world.inventory_open = True
    session.check("в пустой сумке использовать нечего",
          session.world.use_selected_item() is False)
    session.check("подсказка про пустую сумку", "пуста" in session.world.message, session.world.message)

    print("22. Отрисовка сумки")
    session.paint_errors.clear()
    session.world.reset_game()
    session.world.player_row, session.world.player_col = stick_spot
    session.world.pick_up()                       # палка
    session.world.inventory[game.LOG] = 4
    session.world.inventory[game.FISH] = 2
    session.world.inventory[game.FISHER_FEAST] = 1
    session.render()
    session.check("панель со слотами рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.inventory_open = True
    session.render()
    session.check("большая сумка поверх карты рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    # В сумке могут лежать все предметы игры сразу
    session.paint_errors.clear()
    session.world.reset_game()
    for item in (game.BANANA, game.FISH, game.LOG):
        session.world.inventory[item] = 2
    for weapon in game.WEAPON_DAMAGE:
        session.world.inventory[weapon] = 1
    for dish in game.DISH_HEAL:
        session.world.inventory[dish] = 1
    session.world.inventory_open = True
    session.render()
    session.check("сумка со всеми предметами рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
    session.check("все предметы попали в слоты",
          len(session.world.inventory_order()) == 3 + len(game.WEAPON_DAMAGE)
          + len(game.DISH_HEAL), session.world.inventory_order())
    session.check("слотов хватает на все предметы игры",
          len(session.world.inventory_order()) <= game.INVENTORY_SLOTS,
          len(session.world.inventory_order()))

    # Сумка закрывается, если игра закончилась
    session.world.reset_game()
    session.world.inventory_open = True
    session.world.health = 1
    session.world.pirates = [{"row": session.world.player_row, "col": session.world.player_col + 1,
                      "health": game.PIRATE_HEALTH}]
    session.world.on_pirate_timer()
    session.check("на экране финала сумка закрыта", session.world.inventory_open is False)
    session.check("экран финала с сумкой рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
