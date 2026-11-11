# -*- coding: utf-8 -*-
"""
Разделы 23-24. Панель быстрого доступа (хотбар) как в Minecraft.

Панель показывает первые девять слотов сумки, слот выбирают
клавишами 1..9, колесом мыши и щелчком, предмет из слота
используют клавишей E или правой кнопкой мыши, а сама панель
и название выбранного предмета рисуются без ошибок.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QMouseEvent, QWheelEvent

import island_survival_map as game


def collect_everything(session):
    """Кладёт в сумку все предметы игры: три продукта, оружие и блюда."""
    for item in (game.BANANA, game.FISH, game.LOG):
        session.world.inventory[item] = 1
    for weapon in game.WEAPON_DAMAGE:
        session.world.inventory[weapon] = 1
    for dish in game.DISH_HEAL:
        session.world.inventory[dish] = 1


def wheel(step):
    """Создаёт событие колеса мыши: step < 0 — вращение вниз, на себя."""
    return QWheelEvent(QPointF(0, 0), QPointF(0, 0), QPoint(0, 0),
                       QPoint(0, 120 * step), Qt.NoButton, Qt.NoModifier,
                       Qt.ScrollUpdate, False)


def click(x, y, button=Qt.LeftButton):
    """Создаёт событие нажатия кнопки мыши в точке (x, y)."""
    return QMouseEvent(QEvent.MouseButtonPress, QPointF(x, y),
                       button, button, Qt.NoModifier)


def run(session):
    """Прогоняет разделы 23-24: слоты панели и её отрисовка."""

    print("23. Слоты панели быстрого доступа")
    session.check("в панели девять слотов, как в Minecraft",
          game.HOTBAR_SLOTS == 9, game.HOTBAR_SLOTS)

    session.world.reset_game()
    session.check("панель пуста, пока человечек ничего не нашёл",
          session.world.hotbar_items() == [], session.world.hotbar_items())
    session.check("в пустой панели ничего не выбрано",
          session.world.hotbar_selected() == -1
          and session.world.hotbar_item() is None)
    session.check("подпись над пустой панелью",
          "пуста" in session.world.hotbar_title(), session.world.hotbar_title())

    # Собираем предметы: банан и палку с карты, брёвна кладём в сумку
    stick_spot = next((r, c) for r, c, weapon in game.WEAPON_SPOTS
                      if weapon == game.STICK)
    session.world.player_row, session.world.player_col = game.BANANA_SPOTS[0]
    session.world.pick_up()
    session.world.player_row, session.world.player_col = stick_spot
    session.world.pick_up()                       # палка
    session.world.inventory[game.LOG] = 4

    session.check("панель показывает первые слоты сумки",
          session.world.hotbar_items() == session.world.inventory_order(),
          session.world.hotbar_items())
    session.check("первым выбран банан",
          session.world.hotbar_item() == game.BANANA, session.world.hotbar_item())
    session.check("подпись над панелью — название с числом",
          session.world.hotbar_title() == "1 банан", session.world.hotbar_title())

    # Клавиша 2 выбирает второй слот, а пустой слот панели не выбирается
    steps_before = session.world.steps
    session.press(Qt.Key_2)
    session.check("цифра 2 выбирает второй слот",
          session.world.hotbar_item() == game.STICK, session.world.hotbar_item())
    session.check("от цифр человечек не ходит",
          session.world.steps == steps_before, session.world.steps)

    session.press(Qt.Key_9)
    session.check("пустой слот панели не выбирается",
          session.world.hotbar_item() == game.STICK, session.world.hotbar_item())
    session.check("подсказка про пустой слот",
          "пуст" in session.world.message, session.world.message)

    # Колесо мыши листает панель по кругу: в панели три предмета
    session.world.inv_cursor = 0
    session.check("колесо листает панель", session.world.scroll_hotbar(1) is True)
    session.check("после листания выбран второй слот",
          session.world.hotbar_selected() == 1, session.world.hotbar_selected())
    session.world.scroll_hotbar(2)
    session.check("по кругу панель вернулась к первому слоту",
          session.world.hotbar_selected() == 0, session.world.hotbar_selected())

    session.world.wheelEvent(wheel(-1))
    session.check("колесо мыши вниз листает вперёд",
          session.world.hotbar_selected() == 1, session.world.hotbar_selected())
    session.world.wheelEvent(wheel(1))
    session.check("колесо мыши вверх листает назад",
          session.world.hotbar_selected() == 0, session.world.hotbar_selected())

    # Щелчки по панели: где она нарисована и куда попадают
    left, top, size, step = session.world.hotbar_layout()
    bottom = game.VIEW_ROWS * game.TILE_SIZE
    session.check("панель лежит внутри карты по ширине",
          left >= 0 and left + game.HOTBAR_SLOTS * step <= session.world.width(),
          (left, size, step))
    session.check("панель прижата к низу карты, поверх поля",
          bottom - game.HOTBAR_SLOT_SIZE <= top + size <= bottom,
          (top, size))

    third = (left + 2 * step + size / 2.0, top + size / 2.0)
    session.check("щелчок попадает в третий слот",
          session.world.hotbar_slot_at(QPointF(*third)) == 2,
          session.world.hotbar_slot_at(QPointF(*third)))
    session.check("щелчок мимо панели попадает на карту",
          session.world.hotbar_slot_at(QPointF(left, top - size)) is None)

    session.world.mousePressEvent(click(*third))
    session.check("щелчок левой кнопкой выбирает слот",
          session.world.hotbar_selected() == 2, session.world.hotbar_selected())

    # В сумку влезает больше предметов, чем есть слотов в панели
    session.world.reset_game()
    collect_everything(session)
    session.check("все предметы игры лежат в сумке",
          len(session.world.inventory_order())
          == 3 + len(game.WEAPON_DAMAGE) + len(game.DISH_HEAL),
          session.world.inventory_order())
    session.check("в панель попадают только девять слотов",
          len(session.world.hotbar_items()) == game.HOTBAR_SLOTS,
          session.world.hotbar_items())
    session.check("панель показывает начало сумки",
          session.world.hotbar_items()
          == session.world.inventory_order()[:game.HOTBAR_SLOTS])

    session.world.inv_cursor = game.HOTBAR_SLOTS    # предмет из десятого слота
    session.check("предмет вне панели в панели не подсвечен",
          session.world.hotbar_selected() == -1
          and session.world.hotbar_item() is None,
          session.world.hotbar_item())
    session.check("в панели видно, что выбран предмет из сумки",
          "дальше девятого" in session.world.hotbar_slot_text(),
          session.world.hotbar_slot_text())

    print("24. Использование предмета из панели и её отрисовка")

    # Блюдо из выбранного слота съедается правой кнопкой мыши
    session.world.reset_game()
    session.world.inventory[game.BANANA] = 1
    session.world.inventory[game.FISHER_FEAST] = 1
    session.world.health = 50
    session.press(Qt.Key_2)
    session.check("цифра 2 выбрала пир рыбака",
          session.world.hotbar_item() == game.FISHER_FEAST,
          session.world.hotbar_item())

    session.press(Qt.Key_E, autorep=True)
    session.check("автоповтор E сумку не открывает",
          session.world.inventory_open is False)

    session.world.use_hotbar_item()
    session.check("использование съедает блюдо из выбранного слота",
          session.world.health == 50 + game.DISH_HEAL[game.FISHER_FEAST],
          session.world.health)
    session.check("блюдо ушло из панели",
          session.world.hotbar_items() == [game.BANANA],
          session.world.hotbar_items())

    # E — сумка, как в Minecraft: открывает окно предметов
    session.press(Qt.Key_E)
    session.check("E открывает сумку, как в Minecraft",
          session.world.inventory_open is True)
    session.press(Qt.Key_Escape)
    session.check("Esc сумку закрывает, как в Minecraft",
          session.world.inventory_open is False)

    # Q — выбросить предмет из выбранного слота под ноги
    session.world.reset_game()
    session.world.inventory[game.BANANA] = 2
    session.press(Qt.Key_1)
    session.press(Qt.Key_Q)
    player_cell = (session.world.player_row, session.world.player_col)
    session.check("Q выбрасывает предмет под ноги",
          session.world.items.get(player_cell) == game.BANANA
          and session.world.inventory.get(game.BANANA) == 1,
          (session.world.items, session.world.inventory))
    session.world.try_move(-1, 0)
    session.world.try_move(1, 0)
    session.check("выброшенное подбирается шагом по клетке",
          session.world.inventory.get(game.BANANA) == 2
          and player_cell not in session.world.items,
          session.world.inventory)

    # Сырую рыбу, брёвна и оружие из панели не съедают
    session.world.reset_game()
    session.world.inventory[game.FISH] = 1
    session.press(Qt.Key_1)
    session.world.use_hotbar_item()
    session.check("сырую рыбу из панели не едят",
          "костр" in session.world.message, session.world.message)
    session.check("рыба осталась в панели",
          session.world.hotbar_item() == game.FISH, session.world.hotbar_item())

    session.world.reset_game()
    session.world.inventory[game.LOG] = 2
    session.press(Qt.Key_1)
    session.world.use_hotbar_item()
    session.check("бревно подсказывает про плот и костёр",
          "плот" in session.world.message and "костёр" in session.world.message,
          session.world.message)
    session.check("бревно осталось в панели",
          session.world.hotbar_item() == game.LOG, session.world.hotbar_item())

    session.world.reset_game()
    session.world.inventory[game.STICK] = 1
    session.press(Qt.Key_1)
    session.world.use_hotbar_item()
    session.check("оружие из панели подсказывает урон",
          "урон" in session.world.message, session.world.message)

    # Левая кнопка мыши бьёт в сторону курсора — как удар в Minecraft
    session.world.reset_game()
    neighbour = (session.world.player_row, session.world.player_col + 1)
    session.world.pirates = [{"row": neighbour[0], "col": neighbour[1],
                              "health": game.PIRATE_HEALTH}]
    origin_col, origin_row = session.world.camera_origin()
    px = (session.world.player_col - origin_col) * game.TILE_SIZE
    py = (session.world.player_row - origin_row) * game.TILE_SIZE
    session.world.mousePressEvent(
        click(px + game.TILE_SIZE + 20, py + game.TILE_SIZE // 2,
              Qt.LeftButton))
    session.check("ЛКМ по карте бьёт в сторону курсора",
          session.world.pirates[0]["health"]
          == game.PIRATE_HEALTH - game.PUNCH_DAMAGE,
          session.world.pirates)
    session.check("удар ЛКМ повернул человечка к цели",
          session.world.facing == (0, 1), session.world.facing)

    # Правая кнопка мыши делает то же, что клавиша E
    session.world.reset_game()
    session.world.inventory[game.BAKED_BANANA] = 1
    session.world.health = 60
    left, top, size, step = session.world.hotbar_layout()
    session.world.mousePressEvent(
        click(left + size / 2.0, top + size / 2.0, Qt.RightButton))
    session.check("правая кнопка мыши использует предмет из панели",
          session.world.health == 60 + game.DISH_HEAL[game.BAKED_BANANA],
          session.world.health)

    # Если в панели предмет не выбран, использование ест лучшее блюдо
    session.world.reset_game()
    collect_everything(session)
    session.world.inv_cursor = game.HOTBAR_SLOTS
    session.world.health = 50
    session.world.use_hotbar_item()
    session.check("без выбранного слота использование ест самое сытное блюдо",
          session.world.health == 50 + game.DISH_HEAL[game.FISHER_FEAST],
          session.world.health)

    # На экране финала панель предметы не тратит
    session.world.reset_game()
    session.world.inventory[game.BAKED_BANANA] = 1
    session.world.finish_game()
    session.press(Qt.Key_E)
    session.check("на экране финала E блюдо не трогает",
          session.world.inventory.get(game.BAKED_BANANA) == 1,
          session.world.inventory)
    session.check("подсказка финала с R на месте",
          "R" in session.world.message, session.world.message)

    session.press(Qt.Key_2)
    session.check("на экране финала цифры панель не листают",
          "R" in session.world.message, session.world.message)

    # Отрисовка панели во всех состояниях
    session.paint_errors.clear()
    session.world.reset_game()
    session.world.finish_game()
    session.render()
    session.check("экран финала с панелью рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.reset_game()
    session.render()
    session.check("пустая панель рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.player_row, session.world.player_col = game.BANANA_SPOTS[0]
    session.world.pick_up()
    session.world.inventory[game.LOG] = 4
    session.world.inventory[game.FISH] = 2
    session.world.inventory[game.FISHER_FEAST] = 1
    session.press(Qt.Key_3)
    session.check("выбран третий слот панели",
          session.world.hotbar_item() == game.FISHER_FEAST,
          session.world.hotbar_item())
    session.render()
    session.check("панель с предметами и рамкой рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.inventory_open = True
    session.render()
    session.check("панель под открытой сумкой рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
    session.check("выбор слота общий у панели и сумки",
          session.world.hotbar_item() == session.world.selected_item(),
          (session.world.hotbar_item(), session.world.selected_item()))

    session.paint_errors.clear()
    session.world.reset_game()
    collect_everything(session)
    session.world.inv_cursor = game.HOTBAR_SLOTS
    session.render()
    session.check("панель без подсвеченного слота рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
