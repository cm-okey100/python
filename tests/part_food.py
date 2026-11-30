# -*- coding: utf-8 -*-
"""
Разделы 16-20. Рыба, готовка и еда.

Рыба лежит на берегу у самой воды — и на домашнем острове,
и на дальних, куда перебираются на плоту. Сырую её не едят,
а у костра в лагере из неё и бананов варят блюда прямо на
карте; съеденное блюдо возвращает здоровье. Клавиши C и E
ставят котелок и едят, а кухня видна на панели.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import Qt

import island_survival_map as game


def run(session):
    """Прогоняет разделы 16-20: рыбалка, готовка и еда."""

    print("16. Рыба на берегу")
    session.world.reset_game()
    session.check("рыба лежит на карте",
          len([i for i in session.world.items.values() if i == game.FISH])
          >= len(game.FISH_SPOTS))
    session.check("вся рыба лежит у самой воды",
          all(game.sea_neighbors(session.world.world, *spot) for spot in game.FISH_SPOTS),
          game.FISH_SPOTS)

    # До домашнего берега доходят пешком, а на дальние острова
    # за рыбой перебираются на плоту
    foot = game.reachable_tiles(session.world.world, session.player)
    boat = game.reachable_by_boat(session.world.world, session.player)
    far_fish = [spot for spot in game.FISH_SPOTS if spot not in foot]
    session.check("до каждой рыбы можно добраться — пешком или на плоту",
          all(spot in boat for spot in game.FISH_SPOTS),
          [spot for spot in game.FISH_SPOTS if spot not in boat])
    session.check("часть рыбы лежит на дальних островах — за ней и плывут",
          len(far_fish) >= 3, far_fish)

    session.world.player_row, session.world.player_col = game.FISH_SPOTS[0]
    session.check("рыбу можно подобрать", session.world.pick_up() is True)
    session.check("рыба попала в инвентарь",
          session.world.inventory.get(game.FISH) == 1, session.world.inventory)
    session.check("в инвентаре видно рыбу",
          "рыба" in session.world.inventory_text(), session.world.inventory_text())

    print("17. Сырую рыбу не едят")
    session.world.health = 50
    session.check("сырая рыба не съедается", session.world.eat() is False)
    session.check("рыба осталась в сумке",
          session.world.inventory.get(game.FISH) == 1, session.world.inventory)
    session.check("подсказка про костёр", "костр" in session.world.message, session.world.message)
    session.check("здоровье не изменилось", session.world.health == 50, session.world.health)


    print("18. Готовка прямо на карте, у костра")
    session.world.reset_game()
    camps = [spot for spot in game.reachable_tiles(session.world.world, session.player)
             if session.world.world[spot[0]][spot[1]] == game.FIRE]
    kitchen = camps[0]

    # Готовят только там, где на карте есть костёр
    session.world.player_row, session.world.player_col = session.player
    session.world.inventory[game.BANANA] = 2
    session.world.inventory[game.LOG] = 1
    session.check("вдали от костра готовить нельзя", session.world.cook() is False)
    session.check("подсказка про костёр на карте", "костр" in session.world.message, session.world.message)
    session.check("подсказка, куда встать",
          "повернитесь" in session.world.message, session.world.message)
    session.check("вдалеке ничего не потрачено",
          session.world.inventory.get(game.BANANA) == 2
          and session.world.inventory.get(game.LOG) == 1, session.world.inventory)
    session.check("котелок вдали от костра пуст", session.world.cooking is None)

    # Продукты нужны обязательно
    session.world.player_row, session.world.player_col = kitchen
    session.world.inventory.pop(game.BANANA)
    session.check("без продуктов готовить не из чего", session.world.cook() is False)
    session.check("подсказка про продукты", "не из чего" in session.world.message, session.world.message)

    # И огонь: на каждое блюдо уходит бревно
    session.world.inventory[game.BANANA] = 2
    session.world.inventory.pop(game.LOG)
    session.check("без брёвен блюдо не сварить", session.world.cook() is False)
    session.check("подсказка, сколько брёвен нужно",
          str(game.COOK_LOGS) in session.world.message, session.world.message)
    session.check("продукты остались целы",
          session.world.inventory.get(game.BANANA) == 2, session.world.inventory)

    # Костёр — плита прямо на карте: котелок ставят на огонь и он варится
    session.world.inventory[game.LOG] = 1
    session.check("котелок поставлен на костёр", session.world.cook() is True)
    session.check("в котелке варится печёный банан",
          session.world.cooking is not None
          and session.world.cooking["dish"] == game.BAKED_BANANA, session.world.cooking)
    session.check("блюдо ещё не готово",
          session.world.inventory.get(game.BAKED_BANANA, 0) == 0, session.world.inventory)
    session.check("бананы ушли в котелок",
          game.BANANA not in session.world.inventory, session.world.inventory)
    session.check("бревно сгорело в костре",
          game.LOG not in session.world.inventory, session.world.inventory)
    session.check("таймер готовки запущен", session.world.cook_timer.isActive())
    session.check("второй котелок на огонь не поставить", session.world.cook() is False)
    session.check("подсказка, что варка уже идёт",
          "уже варится" in session.world.message, session.world.message)
    session.check("в панели видно, что варится",
          "варится в котелке" in session.world.kitchen_text(), session.world.kitchen_text())
    session.check("в панели видно, сколько осталось",
          1 <= session.world.cook_left_seconds() <= game.COOK_TIME_MS // 1000,
          session.world.kitchen_text())

    # Пока котелок кипит на костре, карта с паром рисуется без ошибок
    session.paint_errors.clear()
    session.render()
    session.check("котелок с паром на карте рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.check("блюдо доварилось на костре", session.world.finish_cooking() is True)
    session.check("получился печёный банан",
          session.world.inventory.get(game.BAKED_BANANA) == 1, session.world.inventory)
    session.check("котелок освободился", session.world.cooking is None)
    session.check("счётчик блюд вырос", session.world.cooked == 1, session.world.cooked)
    session.check("в сообщении есть название блюда",
          game.BAKED_BANANA in session.world.message, session.world.message)
    session.check("варка завершилась, второй котелок можно ставить",
          session.world.cook_timer.isActive() is False)

    # Костёр рядом: человечек готовит, стоя на соседней клетке и глядя на огонь
    session.world.reset_game()
    neighbour = game.neighbor_tiles(session.world.world, *kitchen)[0]
    session.world.player_row, session.world.player_col = neighbour
    session.world.facing = (kitchen[0] - neighbour[0], kitchen[1] - neighbour[1])
    session.world.inventory[game.BANANA] = 2
    session.world.inventory[game.LOG] = 1
    session.check("костёр на карте виден рядом с человечком",
          session.world.fire_tile() == kitchen, session.world.fire_tile())
    session.check("готовить можно, стоя рядом с костром", session.world.cook() is True)
    session.world.finish_cooking()
    session.check("блюдо из котелка попало в сумку",
          session.world.inventory.get(game.BAKED_BANANA) == 1, session.world.inventory)

    session.world.facing = (-session.world.facing[0], -session.world.facing[1])
    session.check("спиной к костру готовить нельзя", session.world.cook() is False)

    # Из рыбы и бананов выходит самое сытное блюдо
    session.world.reset_game()
    session.world.player_row, session.world.player_col = kitchen
    session.world.inventory[game.FISH] = 1
    session.world.inventory[game.BANANA] = 2
    session.world.inventory[game.LOG] = 2
    session.check("котелок с пиром рыбака варится",
          session.world.cook() is True
          and session.world.cooking["dish"] == game.FISHER_FEAST, session.world.cooking)
    session.check("потрачено только одно бревно", session.world.inventory.get(game.LOG) == 1)
    session.check("продукты ушли в котелок",
          session.world.inventory.get(game.FISH, 0) == 0
          and session.world.inventory.get(game.BANANA, 0) == 0, session.world.inventory)
    session.world.finish_cooking()
    session.check("пир рыбака готов",
          session.world.inventory.get(game.FISHER_FEAST) == 1, session.world.inventory)
    session.check("готовить больше не из чего", session.world.cook() is False)

    session.world.inventory[game.FISH] = 1
    session.check("из одной рыбы варится жареная рыба", session.world.cook() is True)
    session.world.finish_cooking()
    session.check("жареная рыба готова",
          session.world.inventory.get(game.FRIED_FISH) == 1, session.world.inventory)
    session.check("брёвен на острове хватит и на готовку, и на плот",
          len(session.world.trees) * game.LOGS_PER_TREE
          >= game.RAFT_LOGS + game.COOK_LOGS * 2, len(session.world.trees))
    session.check("блюда видны в тексте инвентаря",
          game.FISHER_FEAST in session.world.inventory_text()
          and game.FRIED_FISH in session.world.inventory_text(), session.world.inventory_text())
    session.check("в панели видно, сколько блюд готово",
          "Блюд готово: 2" in session.world.kitchen_text(), session.world.kitchen_text())

    print("19. Еда возвращает здоровье")
    session.world.reset_game()
    session.world.health = 40
    session.world.inventory[game.BAKED_BANANA] = 1
    session.check("блюдо съедено", session.world.eat() is True)
    session.check("здоровье выросло по рецепту",
          session.world.health == 40 + game.DISH_HEAL[game.BAKED_BANANA], session.world.health)
    session.check("блюдо ушло из сумки", game.BAKED_BANANA not in session.world.inventory)
    session.check("счётчик еды вырос", session.world.meals == 1, session.world.meals)

    session.world.inventory[game.BAKED_BANANA] = 1
    session.world.inventory[game.FISHER_FEAST] = 1
    session.check("лучшим блюдом считается самое сытное",
          session.world.best_dish() == game.FISHER_FEAST, session.world.best_dish())
    session.world.health = 50
    session.world.eat()
    session.check("пир рыбака сытнее банана",
          session.world.health == 50 + game.DISH_HEAL[game.FISHER_FEAST], session.world.health)
    session.check("слабое блюдо осталось в сумке",
          session.world.inventory.get(game.BAKED_BANANA) == 1, session.world.inventory)

    session.world.health = game.PLAYER_MAX_HEALTH - 5
    session.world.eat()
    session.check("здоровье не выше максимума",
          session.world.health == game.PLAYER_MAX_HEALTH, session.world.health)

    session.world.inventory[game.BANANA] = 1
    session.world.health = 60
    session.check("сырой банан съедобен", session.world.eat() is True)
    session.check("сырой банан даёт мало здоровья",
          session.world.health == 60 + game.RAW_BANANA_HEAL, session.world.health)
    session.check("сырой банан кончился", game.BANANA not in session.world.inventory)

    session.world.health = 60
    session.check("без еды не поесть", session.world.eat() is False)
    session.check("подсказка, что еды нет", "нет еды" in session.world.message, session.world.message)
    session.check("здоровье не тронуто", session.world.health == 60, session.world.health)

    print("20. Клавиши C и E, отрисовка кухни")
    session.world.reset_game()
    session.world.player_row, session.world.player_col = kitchen
    session.world.inventory[game.FISH] = 1
    session.world.inventory[game.BANANA] = 2
    session.world.inventory[game.LOG] = 1
    session.press(Qt.Key_C)
    session.check("клавиша C ставит котелок на костёр",
          session.world.cooking is not None
          and session.world.cooking["dish"] == game.FISHER_FEAST, session.world.cooking)
    session.press(Qt.Key_C, autorep=True)
    session.check("автоповтор C второй котелок не ставит",
          session.world.cooking is not None and session.world.cooked == 0, session.world.cooking)
    session.world.finish_cooking()
    session.check("блюдо из котелка готово",
          session.world.inventory.get(game.FISHER_FEAST) == 1, session.world.inventory)
    session.world.use_hotbar_item()
    session.check("блюдо из панели съедено",
          game.FISHER_FEAST not in session.world.inventory, session.world.inventory)
    session.check("здоровье вернулось к максимуму",
          session.world.health == game.PLAYER_MAX_HEALTH, session.world.health)

    # Голод: сытость падает с тиками, еда её восстанавливает,
    # а на пустом желудке здоровье тоже падает.
    session.world.reset_game()
    session.check("сытость полная в начале",
                  session.world.hunger == game.HUNGER_MAX)
    session.world.on_hunger_tick()
    session.check("сытость падает с каждым тиком",
                  session.world.hunger == game.HUNGER_MAX - game.HUNGER_LOSS)

    session.world.hunger = 30
    session.world.health = 50
    session.world.inventory[game.BAKED_BANANA] = 1
    session.world.eat_dish(game.BAKED_BANANA)
    session.check("еда восстановила и здоровье, и сытость",
                  session.world.hunger == 30 + game.DISH_HEAL[game.BAKED_BANANA]
                  and session.world.health == 50 + game.DISH_HEAL[game.BAKED_BANANA],
                  (session.world.hunger, session.world.health))

    session.world.reset_game()
    session.world.hunger = 1
    session.world.on_hunger_tick()
    session.check("на пустом желудке здоровье падает",
                  session.world.hunger == 0
                  and session.world.health
                  == game.PLAYER_MAX_HEALTH - game.STARVE_DAMAGE,
                  (session.world.hunger, session.world.health))
    session.check("о голоде сказали прямо",
                  "голодает" in session.world.message, session.world.message)

    # R — снадобье из сумки: сначала аптечка, потом отвар, потом бинт.
    session.world.reset_game()
    session.world.health = 40
    session.world.inventory[game.BANDAGE] = 1
    session.world.inventory[game.FIRST_AID] = 1
    session.press(Qt.Key_R)
    session.check("R применил снадобье посильнее",
                  session.world.inventory.get(game.FIRST_AID, 0) == 0
                  and session.world.health
                  == 40 + game.CRAFT_HEAL[game.FIRST_AID],
                  (session.world.inventory, session.world.health))
    session.press(Qt.Key_R)
    session.check("R применил бинт следом",
                  session.world.inventory.get(game.BANDAGE, 0) == 0
                  and session.world.health
                  == 40 + game.CRAFT_HEAL[game.FIRST_AID]
                  + game.CRAFT_HEAL[game.BANDAGE],
                  session.world.health)
    session.press(Qt.Key_R)
    session.check("без снадобий R напоминает про мастерскую",
                  "мастерск" in session.world.message, session.world.message)

    # Отрисовка: сначала котелок кипит на костре, потом блюдо лежит в сумке
    session.paint_errors.clear()
    session.world.reset_game()
    session.world.player_row, session.world.player_col = kitchen
    session.world.inventory[game.FISH] = 1
    session.world.inventory[game.BANANA] = 2
    session.world.inventory[game.LOG] = 1
    session.world.cook()
    session.world.health = game.PLAYER_MAX_HEALTH - 20
    session.render()
    session.check("панель с варкой в котелке рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.finish_cooking()
    session.render()
    session.check("панель с готовым блюдом рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.player_row, session.world.player_col = game.FISH_SPOTS[1]
    session.render()
    session.check("карта с рыбой на берегу рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.game_over = True
    session.world.health = 0
    session.world.cooked = 3
    session.world.meals = 2
    session.render()
    session.check("экран финала со статистикой кухни рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
