# -*- coding: utf-8 -*-
"""
Проверка «карты острова» (шаг 7): рубка деревьев, костёр, плот-лодка,
рыбалка, готовка еды прямо на карте и сумка с предметами.

Тест идёт без графического окна (Qt-платформа offscreen), поэтому его
можно запускать в обычном терминале без дисплея. Он проверяет не только
логику боя, построек и кухни, но и отрисовку: карта рисуется в картинку
в памяти.

Запуск:
    python3 test_island_survival_map.py

Каждая проверка печатает «OK» или «FAIL», а в конце выводится итог.
Если что-то сломалось, тест заканчивается с кодом 1.
"""

import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtGui import QKeyEvent, QPixmap
from PyQt5.QtWidgets import QApplication

import island_survival_map as game

ok = 0
failed = 0


def check(name, condition, extra=""):
    global ok, failed
    if condition:
        ok += 1
        print(f"  OK   {name}")
    else:
        failed += 1
        print(f"  FAIL {name} {extra}")


def press(widget, key, autorep=False):
    event = QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier, "", autorep, 1)
    widget.keyPressEvent(event)


app = QApplication([])
world = game.GameWorld()
player = (world.player_row, world.player_col)

print("1. Стартовое состояние")
check("человечек на стартовой клетке", player == game.find_start(world.world))
check("здоровье 100", world.health == game.PLAYER_MAX_HEALTH)
check("три пирата", len(world.pirates) == 3, world.pirates)
check("все пираты далеко от старта",
      all(game.manhattan((p["row"], p["col"]), player) >= game.PIRATE_SPAWN_DISTANCE
          for p in world.pirates))
check("оружие лежит на карте",
      len([i for i in world.items.values() if i in game.WEAPON_DAMAGE])
      == len(game.WEAPON_SPOTS))
check("топор лежит в лагере", world.items.get((6, 4)) == game.AXE)
check("на острове хватает деревьев на плот",
      len(world.trees) * game.LOGS_PER_TREE >= game.RAFT_LOGS)
check("плот дороже костра", game.RAFT_LOGS > game.SIGNAL_FIRE_LOGS)
check("кулаки дают 4 урона",
      world.attack_damage() == game.PUNCH_DAMAGE and world.weapon_name() == "кулаки")
check("таймер пиратов запущен", world.pirate_timer.isActive())

print("2. Пираты патрулируют остров")
game.random.seed(1)
far_pirate = max(world.pirates,
                 key=lambda p: game.manhattan((p["row"], p["col"]), player))
start_position = (far_pirate["row"], far_pirate["col"])
step = game.patrol_step(world.world, start_position, {player})
check("патрульный шаг ведёт на проходимую клетку",
      step in game.neighbor_tiles(world.world, *start_position), step)
world.pirates = [dict(far_pirate)]
world.on_pirate_timer()
moved = (world.pirates[0]["row"], world.pirates[0]["col"])
check("пират вне радиуса обнаружения бродит",
      game.manhattan(moved, start_position) == 1, moved)

print("3. Пират идёт к человечку и бьёт его")
world.reset_game()
world.pirates = [{"row": 7, "col": 4, "health": game.PIRATE_HEALTH}]
check("пират начинает на расстоянии 3", game.manhattan((7, 4), player) == 3)
world.on_pirate_timer()
check("первый шаг навстречу человечку",
      (world.pirates[0]["row"], world.pirates[0]["col"]) == (7, 5),
      world.pirates[0])
world.on_pirate_timer()
check("второй шаг вплотную",
      (world.pirates[0]["row"], world.pirates[0]["col"]) == (7, 6),
      world.pirates[0])
check("до удара здоровье не тронуто", world.health == 100)
world.on_pirate_timer()
check("пират ударил человечка рядом",
      world.health == 100 - game.PIRATE_DAMAGE, world.health)
check("пират не встал на клетку человечка",
      (world.pirates[0]["row"], world.pirates[0]["col"]) == (7, 6))

print("4. Человечек бьёт пирата")
world.reset_game()
world.pirates = [{"row": 7, "col": 8, "health": game.PIRATE_HEALTH}]
check("удар в пирата засчитан", world.attack(0, 1) is True)
check("пират получил 4 урона",
      world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE,
      world.pirates[0])
check("следующий удар пока недоступен", world.attack(0, 1) is False)
world.attack_ready = True
check("шаг в пирата это удар, а не шаг",
      world.try_move(0, 1) is True
      and (world.player_row, world.player_col) == player)
check("человечек смотрит вправо", world.facing == (0, 1))
world.attack_ready = True
check("удар по воздуху ничего не ломает", world.attack(0, -1) is False)
check("человечек посмотрел влево", world.facing == (0, -1))

print("5. Оружие усиливает удар")
# Оружие подбирается от слабого к сильному: в руках остаётся самое
# сильное из найденного, и урон совпадает с очередным оружием
for spot, weapon, damage in (((3, 7), game.STICK, 8), ((4, 9), game.SPEAR, 12),
                             ((6, 4), game.AXE, 14), ((9, 6), game.SABER, 20)):
    world.player_row, world.player_col = spot
    check(f"на клетке {spot} лежит {weapon}", world.pick_up() is True)
    check(f"{weapon}: урон {damage}", world.attack_damage() == damage,
          world.attack_damage())
    check(f"в руках {weapon}", world.weapon_name() == weapon)

check("в инвентаре всё оружие с карты",
      sum(1 for item in world.inventory if item in game.WEAPON_DAMAGE)
      == len(game.WEAPON_SPOTS))
check("текст инвентаря собирается", game.SABER in world.inventory_text(),
      world.inventory_text())

print("6. Побеждённый пират оставляет банан")
world.pirates = [{"row": 7, "col": 8, "health": game.WEAPON_DAMAGE[game.SABER]}]
world.player_row, world.player_col = player
bananas_before = world.inventory.get(game.BANANA, 0)
world.attack_ready = True
check("один удар саблей убивает пирата", world.attack(0, 1) is True)
check("пират исчез с карты", world.pirates == [])
check("счётчик побеждённых пиратов", world.defeated == 1)
check("на месте боя лежит банан", world.items.get((7, 8)) == game.BANANA)
check("бананы в инвентаре не изменились",
      world.inventory.get(game.BANANA, 0) == bananas_before)

print("7. Проигрыш и рестарт")
world.reset_game()
world.pirates = [{"row": 7, "col": 8, "health": game.PIRATE_HEALTH}]
world.health = 5
world.on_pirate_timer()
check("здоровье не ушло ниже нуля", world.health == 0)
check("игра окончена", world.game_over is True)
check("пираты остановлены", not world.pirate_timer.isActive())
check("шаги после проигрыша не работают", world.try_move(0, -1) is False)
check("удары после проигрыша не работают", world.attack(0, 1) is False)
check("в сообщении подсказка про R", "R" in world.message, world.message)

press(world, Qt.Key_R)
check("R начинает игру заново",
      world.game_over is False and world.health == game.PLAYER_MAX_HEALTH)
check("пираты вернулись", len(world.pirates) == 3)
check("предметы вернулись на карту",
      len(world.items) == (len(game.BANANA_SPOTS) + len(game.FISH_SPOTS)
                           + len(game.WEAPON_SPOTS)))
check("инвентарь пуст после рестарта", world.inventory == {})
check("таймер пиратов снова запущен", world.pirate_timer.isActive())

print("8. Удар по Space и F")
world.pirates = [{"row": player[0], "col": player[1] + 1,
                  "health": game.PIRATE_HEALTH}]
world.facing = (0, 1)
press(world, Qt.Key_Space)
check("Space бьёт в сторону взгляда",
      world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE,
      world.pirates)
world.attack_ready = True
press(world, Qt.Key_Space, autorep=True)
check("автоповтор клавиши удар не повторяет",
      world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE)
world.attack_ready = True
press(world, Qt.Key_F)
check("F тоже бьёт",
      world.pirates[0]["health"] == game.PIRATE_HEALTH - 2 * game.PUNCH_DAMAGE)

print("9. Пираты не наступают друг на друга")
world.reset_game()
for _ in range(60):
    world.on_pirate_timer()
positions = [(p["row"], p["col"]) for p in world.pirates]
check("позиции пиратов уникальны", len(positions) == len(set(positions)), positions)
check("пираты не стоят на клетке человечка",
      (world.player_row, world.player_col) not in positions, positions)
check("пираты догнали человечка за 60 ходов",
      min(game.manhattan(p, (world.player_row, world.player_col))
          for p in positions) == 1, positions)

print("10. Отрисовка")

# Ошибки внутри paintEvent Qt печатает сама и не останавливает программу,
# поэтому перехватываем их через sys.excepthook и проверяем сами.
paint_errors = []


def catch_paint_errors(exc_type, exc_value, exc_tb):
    paint_errors.append("".join(
        traceback.format_exception(exc_type, exc_value, exc_tb)))


sys.excepthook = catch_paint_errors


def render():
    """Рисует окно в картинку: прогоняет весь код paintEvent."""
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    return pixmap


# Сначала убеждаемся, что ошибки отрисовки вообще ловятся: ломаем отрисовку
# оружия и проверяем, что тест это замечает.
saved_draw_weapon = world.draw_weapon
world.draw_weapon = None
world.reset_game()
render()
world.draw_weapon = saved_draw_weapon
check("тест замечает ошибки отрисовки", bool(paint_errors))

# Теперь настоящая отрисовка
paint_errors.clear()
world.reset_game()
render()
check("карта с пиратами и оружием рисуется без ошибок",
      not paint_errors, paint_errors[:1])

world.game_over = True
world.health = 0
paint_errors.clear()
render()
check("экран проигрыша рисуется без ошибок", not paint_errors, paint_errors[:1])

# Отрисовка в разных местах карты: видны и оружие, и пираты
world.game_over = False
paint_errors.clear()
for spot in ((2, 4), (4, 9), (9, 6), (13, 6)):
    world.player_row, world.player_col = spot
    render()
check("отрисовка в разных точках карты без ошибок",
      not paint_errors, paint_errors[:1])

print("11. Рубка деревьев")
world.reset_game()
world.inventory[game.AXE] = 1
check("топор в руках", world.weapon_name() == game.AXE)
check("топор валит дерево с одного удара",
      game.WEAPON_DAMAGE[game.AXE] * game.AXE_TREE_BONUS >= game.TREE_STRENGTH)

tree_spot = (8, 7)          # дерево прямо под стартовой клеткой
world.player_row, world.player_col = player
world.facing = (1, 0)
world.attack_ready = True
check("удар по дереву засчитан", world.attack(1, 0) is True)
check("дерево исчезло из списка деревьев", tree_spot not in world.trees)
check("клетка дерева стала травой",
      world.world[tree_spot[0]][tree_spot[1]] == game.GRASS)
check("за дерево дали брёвна",
      world.inventory.get(game.LOG) == game.LOGS_PER_TREE, world.inventory)
check("всего заготовлено брёвен", world.wood_collected == game.LOGS_PER_TREE)
check("срубленное дерево открыло проход",
      world.try_move(1, 0) is True
      and (world.player_row, world.player_col) == tree_spot)

# Палкой дерево валится не сразу: её урона не хватает
world.reset_game()
world.inventory[game.STICK] = 1
world.player_row, world.player_col = player
world.facing = (1, 0)
world.attack_ready = True
world.attack(1, 0)
check("палка только надрубает дерево",
      world.trees.get(tree_spot)
      == game.TREE_STRENGTH - game.WEAPON_DAMAGE[game.STICK],
      world.trees.get(tree_spot))

print("12. Сборка плота")
world.reset_game()
beach = (7, 11)             # пляж, за которым сразу море
world.player_row, world.player_col = beach
world.facing = (0, 1)
check("без брёвен плот не собрать", world.build() is False)
check("подсказка, сколько брёвен нужно",
      str(game.RAFT_LOGS) in world.message, world.message)

world.inventory[game.LOG] = game.RAFT_LOGS
check("у моря плот собирается", world.build() is True)
check("плот встал на воду", world.world[7][12] == game.RAFT,
      world.world[7][12])
check("место плота запомнено", world.raft_spot == (7, 12))
check("брёвна ушли на плот", game.LOG not in world.inventory,
      world.inventory)
check("человечек остался на берегу",
      (world.player_row, world.player_col) == beach)
check("второй плот не собрать", world.build() is False)
check("в панели видно, что плот готов",
      "готов" in world.wood_progress_text(), world.wood_progress_text())

# Плот строят только у самой воды
world.reset_game()
world.inventory[game.LOG] = game.RAFT_LOGS
world.player_row, world.player_col = player
world.facing = (0, 1)
check("в глубине острова плот не собрать", world.build() is False)
check("плот не появился на карте", world.world[7][8] != game.RAFT)

print("13. Плот — настоящая лодка")
world.reset_game()
world.player_row, world.player_col = beach
world.facing = (0, 1)

# Пешком по морю не пройти: воду переплывают только на плоту
check("пешком по морю не пройти", world.try_move(0, 1) is False)
check("человечек остался на берегу",
      (world.player_row, world.player_col) == beach)

world.inventory[game.LOG] = game.RAFT_LOGS
check("у моря плот собирается", world.build() is True)
check("плот встал на воду перед человечком",
      world.world[7][12] == game.RAFT)

# Шаг в плот — это посадка на борт, а не конец игры
check("шаг в плот — посадка на борт", world.try_move(0, 1) is True)
check("человечек на борту", world.on_raft is True)
check("человечек стоит на клетке плота",
      (world.player_row, world.player_col) == (7, 12))
check("место плота запомнено", world.raft_spot == (7, 12))
check("посадка на плот игру не заканчивает", world.game_over is False)
check("в панели видно, что человечек на борту",
      "на борту" in world.raft_state_text(), world.raft_state_text())

# Рыбалка с плота: улов и промах
saved_random = game.random.random
game.random.random = lambda: 0.1          # рыба клюёт
check("с плота ловится рыба", world.fish_from_raft() is True)
check("рыба попала в сумку",
      world.inventory.get(game.FISH) == 1, world.inventory)
check("улов посчитан", world.fish_caught == 1, world.fish_caught)
game.random.random = lambda: 0.9          # рыба срывается
check("иногда рыба срывается с крючка", world.fish_from_raft() is False)
check("промах рыбу не добавляет",
      world.inventory.get(game.FISH) == 1, world.inventory)
game.random.random = saved_random

# На плоту человечек гребёт по морю: плот плывёт вместе с ним
check("шаг вправо по морю — плот гребёт", world.try_move(0, 1) is True)
check("плот уплыл с прежней клетки",
      world.world[7][12] == game.WATER, world.world[7][12])
check("плот стоит на новой клетке", world.world[7][13] == game.RAFT,
      world.world[7][13])
check("место плота обновилось", world.raft_spot == (7, 13))
check("человечек плывёт на борту",
      (world.player_row, world.player_col) == (7, 13)
      and world.on_raft is True)

check("грести можно и назад", world.try_move(0, -1) is True)
check("плот вернулся к берегу", world.raft_spot == (7, 12))
check("человечек вернулся на плот", world.world[7][12] == game.RAFT)

# Шаг с плота на берег: человечек сходит на сушу, плот остаётся у берега
check("шаг с плота на берег", world.try_move(0, -1) is True)
check("человечек снова на суше", world.on_raft is False)
check("человечек встал на берег",
      (world.player_row, world.player_col) == beach)
check("плот остался у берега", world.raft_spot == (7, 12))
check("плот стоит на воде", world.world[7][12] == game.RAFT)
check("в панели видно, где плот",
      "(12, 7)" in world.raft_state_text(), world.raft_state_text())

# Пираты по воде не ходят, поэтому на плоту человечек в безопасности
for _ in range(20):
    world.on_pirate_timer()
check("пираты не заходят в море",
      all(world.world[p["row"]][p["col"]] in game.WALKABLE
          for p in world.pirates),
      [world.world[p["row"]][p["col"]] for p in world.pirates])

# Плот уходит за край карты — человечек уплывает домой
world.reset_game()
world.pirates = []
world.inventory[game.LOG] = game.RAFT_LOGS
world.player_row, world.player_col = beach
world.facing = (0, 1)
world.build()
world.try_move(0, 1)          # взошёл на плот: (7, 12)
world.try_move(0, 1)          # (7, 13)
world.try_move(0, 1)          # (7, 14) — последняя вода в ряду
check("человечек у края карты",
      (world.player_row, world.player_col) == (7, 14))
check("за краем карты плот уплывает домой", world.try_move(0, 1) is True)
check("человечек победил", world.won is True)
check("причина победы — плот", world.win_reason == game.WIN_RAFT)
check("игра окончена", world.game_over is True)
check("пираты остановлены", not world.pirate_timer.isActive())
check("в сообщении подсказка про R", "R" in world.message, world.message)
check("после победы шагов нет", world.try_move(0, -1) is False)
check("после победы построек нет", world.build() is False)

print("14. Сигнальный костёр в лагере")
world.reset_game()
camps = [spot for spot in game.reachable_tiles(world.world, player)
         if world.world[spot[0]][spot[1]] == game.FIRE]
check("в лагере есть костёр", len(camps) == 1, camps)

world.player_row, world.player_col = camps[0]
world.facing = (0, 1)
world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS - 1
check("мало брёвен для костра", world.build() is False)
check("подсказка, сколько брёвен нужно",
      str(game.SIGNAL_FIRE_LOGS) in world.message, world.message)
check("костёр ещё не сложен", world.signal_fire is False)

world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS
check("костёр сложен", world.build() is True)
check("костёр отмечен в игре", world.signal_fire is True)
check("человечка забрали спасатели",
      world.won is True and world.win_reason == game.WIN_FIRE)
check("брёвна ушли на костёр", game.LOG not in world.inventory,
      world.inventory)

print("15. Отрисовка плота и экрана победы")
paint_errors.clear()
world.reset_game()
world.inventory[game.LOG] = game.RAFT_LOGS
world.player_row, world.player_col = beach
world.facing = (0, 1)
world.build()
render()
check("карта с плотом рисуется без ошибок", not paint_errors, paint_errors[:1])

paint_errors.clear()
check("шаг в плот — посадка на борт", world.try_move(0, 1) is True)
check("грести по морю", world.try_move(0, 1) is True)
render()
check("карта с человечком на плоту рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
check("за краем карты плот уплывает домой", world.try_move(0, 1) is True)
render()
check("экран победы с плотом рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
world.reset_game()
world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS
world.player_row, world.player_col = camps[0]
world.facing = (0, 1)
world.build()
render()
check("экран победы у костра рисуется без ошибок",
      not paint_errors, paint_errors[:1])

print("16. Рыба на берегу")
world.reset_game()
check("рыба лежит на карте",
      len([i for i in world.items.values() if i == game.FISH])
      == len(game.FISH_SPOTS))
check("вся рыба лежит у самой воды",
      all(game.sea_neighbors(world.world, *spot) for spot in game.FISH_SPOTS),
      game.FISH_SPOTS)
check("до каждой рыбы можно дойти",
      all(spot in game.reachable_tiles(world.world, player)
          for spot in game.FISH_SPOTS), game.FISH_SPOTS)

world.player_row, world.player_col = game.FISH_SPOTS[0]
check("рыбу можно подобрать", world.pick_up() is True)
check("рыба попала в инвентарь",
      world.inventory.get(game.FISH) == 1, world.inventory)
check("в инвентаре видно рыбу",
      "рыба" in world.inventory_text(), world.inventory_text())

print("17. Сырую рыбу не едят")
world.health = 50
check("сырая рыба не съедается", world.eat() is False)
check("рыба осталась в сумке",
      world.inventory.get(game.FISH) == 1, world.inventory)
check("подсказка про костёр", "костр" in world.message, world.message)
check("здоровье не изменилось", world.health == 50, world.health)


print("18. Готовка прямо на карте, у костра")
world.reset_game()
camps = [spot for spot in game.reachable_tiles(world.world, player)
         if world.world[spot[0]][spot[1]] == game.FIRE]
kitchen = camps[0]

# Готовят только там, где на карте есть костёр
world.player_row, world.player_col = player
world.inventory[game.BANANA] = 2
world.inventory[game.LOG] = 1
check("вдали от костра готовить нельзя", world.cook() is False)
check("подсказка про костёр на карте", "костр" in world.message, world.message)
check("подсказка, куда встать",
      "повернитесь" in world.message, world.message)
check("вдалеке ничего не потрачено",
      world.inventory.get(game.BANANA) == 2
      and world.inventory.get(game.LOG) == 1, world.inventory)
check("котелок вдали от костра пуст", world.cooking is None)

# Продукты нужны обязательно
world.player_row, world.player_col = kitchen
world.inventory.pop(game.BANANA)
check("без продуктов готовить не из чего", world.cook() is False)
check("подсказка про продукты", "не из чего" in world.message, world.message)

# И огонь: на каждое блюдо уходит бревно
world.inventory[game.BANANA] = 2
world.inventory.pop(game.LOG)
check("без брёвен блюдо не сварить", world.cook() is False)
check("подсказка, сколько брёвен нужно",
      str(game.COOK_LOGS) in world.message, world.message)
check("продукты остались целы",
      world.inventory.get(game.BANANA) == 2, world.inventory)

# Костёр — плита прямо на карте: котелок ставят на огонь и он варится
world.inventory[game.LOG] = 1
check("котелок поставлен на костёр", world.cook() is True)
check("в котелке варится печёный банан",
      world.cooking is not None
      and world.cooking["dish"] == game.BAKED_BANANA, world.cooking)
check("блюдо ещё не готово",
      world.inventory.get(game.BAKED_BANANA, 0) == 0, world.inventory)
check("бананы ушли в котелок",
      game.BANANA not in world.inventory, world.inventory)
check("бревно сгорело в костре",
      game.LOG not in world.inventory, world.inventory)
check("таймер готовки запущен", world.cook_timer.isActive())
check("второй котелок на огонь не поставить", world.cook() is False)
check("подсказка, что варка уже идёт",
      "уже варится" in world.message, world.message)
check("в панели видно, что варится",
      "варится в котелке" in world.kitchen_text(), world.kitchen_text())
check("в панели видно, сколько осталось",
      1 <= world.cook_left_seconds() <= game.COOK_TIME_MS // 1000,
      world.kitchen_text())

# Пока котелок кипит на костре, карта с паром рисуется без ошибок
paint_errors.clear()
render()
check("котелок с паром на карте рисуется без ошибок",
      not paint_errors, paint_errors[:1])

check("блюдо доварилось на костре", world.finish_cooking() is True)
check("получился печёный банан",
      world.inventory.get(game.BAKED_BANANA) == 1, world.inventory)
check("котелок освободился", world.cooking is None)
check("счётчик блюд вырос", world.cooked == 1, world.cooked)
check("в сообщении есть название блюда",
      game.BAKED_BANANA in world.message, world.message)
check("варка завершилась, второй котелок можно ставить",
      world.cook_timer.isActive() is False)

# Костёр рядом: человечек готовит, стоя на соседней клетке и глядя на огонь
world.reset_game()
neighbour = game.neighbor_tiles(world.world, *kitchen)[0]
world.player_row, world.player_col = neighbour
world.facing = (kitchen[0] - neighbour[0], kitchen[1] - neighbour[1])
world.inventory[game.BANANA] = 2
world.inventory[game.LOG] = 1
check("костёр на карте виден рядом с человечком",
      world.fire_tile() == kitchen, world.fire_tile())
check("готовить можно, стоя рядом с костром", world.cook() is True)
world.finish_cooking()
check("блюдо из котелка попало в сумку",
      world.inventory.get(game.BAKED_BANANA) == 1, world.inventory)

world.facing = (-world.facing[0], -world.facing[1])
check("спиной к костру готовить нельзя", world.cook() is False)

# Из рыбы и бананов выходит самое сытное блюдо
world.reset_game()
world.player_row, world.player_col = kitchen
world.inventory[game.FISH] = 1
world.inventory[game.BANANA] = 2
world.inventory[game.LOG] = 2
check("котелок с пиром рыбака варится",
      world.cook() is True
      and world.cooking["dish"] == game.FISHER_FEAST, world.cooking)
check("потрачено только одно бревно", world.inventory.get(game.LOG) == 1)
check("продукты ушли в котелок",
      world.inventory.get(game.FISH, 0) == 0
      and world.inventory.get(game.BANANA, 0) == 0, world.inventory)
world.finish_cooking()
check("пир рыбака готов",
      world.inventory.get(game.FISHER_FEAST) == 1, world.inventory)
check("готовить больше не из чего", world.cook() is False)

world.inventory[game.FISH] = 1
check("из одной рыбы варится жареная рыба", world.cook() is True)
world.finish_cooking()
check("жареная рыба готова",
      world.inventory.get(game.FRIED_FISH) == 1, world.inventory)
check("брёвен на острове хватит и на готовку, и на плот",
      len(world.trees) * game.LOGS_PER_TREE
      >= game.RAFT_LOGS + game.COOK_LOGS * 2, len(world.trees))
check("блюда видны в тексте инвентаря",
      game.FISHER_FEAST in world.inventory_text()
      and game.FRIED_FISH in world.inventory_text(), world.inventory_text())
check("в панели видно, сколько блюд готово",
      "Блюд готово: 2" in world.kitchen_text(), world.kitchen_text())

print("19. Еда возвращает здоровье")
world.reset_game()
world.health = 40
world.inventory[game.BAKED_BANANA] = 1
check("блюдо съедено", world.eat() is True)
check("здоровье выросло по рецепту",
      world.health == 40 + game.DISH_HEAL[game.BAKED_BANANA], world.health)
check("блюдо ушло из сумки", game.BAKED_BANANA not in world.inventory)
check("счётчик еды вырос", world.meals == 1, world.meals)

world.inventory[game.BAKED_BANANA] = 1
world.inventory[game.FISHER_FEAST] = 1
check("лучшим блюдом считается самое сытное",
      world.best_dish() == game.FISHER_FEAST, world.best_dish())
world.health = 50
world.eat()
check("пир рыбака сытнее банана",
      world.health == 50 + game.DISH_HEAL[game.FISHER_FEAST], world.health)
check("слабое блюдо осталось в сумке",
      world.inventory.get(game.BAKED_BANANA) == 1, world.inventory)

world.health = game.PLAYER_MAX_HEALTH - 5
world.eat()
check("здоровье не выше максимума",
      world.health == game.PLAYER_MAX_HEALTH, world.health)

world.inventory[game.BANANA] = 1
world.health = 60
check("сырой банан съедобен", world.eat() is True)
check("сырой банан даёт мало здоровья",
      world.health == 60 + game.RAW_BANANA_HEAL, world.health)
check("сырой банан кончился", game.BANANA not in world.inventory)

world.health = 60
check("без еды не поесть", world.eat() is False)
check("подсказка, что еды нет", "нет еды" in world.message, world.message)
check("здоровье не тронуто", world.health == 60, world.health)

print("20. Клавиши C и E, отрисовка кухни")
world.reset_game()
world.player_row, world.player_col = kitchen
world.inventory[game.FISH] = 1
world.inventory[game.BANANA] = 2
world.inventory[game.LOG] = 1
press(world, Qt.Key_C)
check("клавиша C ставит котелок на костёр",
      world.cooking is not None
      and world.cooking["dish"] == game.FISHER_FEAST, world.cooking)
press(world, Qt.Key_C, autorep=True)
check("автоповтор C второй котелок не ставит",
      world.cooking is not None and world.cooked == 0, world.cooking)
world.finish_cooking()
check("блюдо из котелка готово",
      world.inventory.get(game.FISHER_FEAST) == 1, world.inventory)
press(world, Qt.Key_E)
check("клавиша E съедает блюдо",
      game.FISHER_FEAST not in world.inventory, world.inventory)
check("здоровье вернулось к максимуму",
      world.health == game.PLAYER_MAX_HEALTH, world.health)

# Отрисовка: сначала котелок кипит на костре, потом блюдо лежит в сумке
paint_errors.clear()
world.reset_game()
world.player_row, world.player_col = kitchen
world.inventory[game.FISH] = 1
world.inventory[game.BANANA] = 2
world.inventory[game.LOG] = 1
world.cook()
world.health = game.PLAYER_MAX_HEALTH - 20
render()
check("панель с варкой в котелке рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
world.finish_cooking()
render()
check("панель с готовым блюдом рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
world.player_row, world.player_col = game.FISH_SPOTS[1]
render()
check("карта с рыбой на берегу рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
world.game_over = True
world.health = 0
world.cooked = 3
world.meals = 2
render()
check("экран финала со статистикой кухни рисуется без ошибок",
      not paint_errors, paint_errors[:1])

print("21. Сумка с предметами прямо на карте")
world.reset_game()
check("сначала сумка пуста", world.inventory_order() == [],
      world.inventory_order())
check("в пустой сумке нечего выбрать", world.selected_item() is None)
check("подсказка для пустой сумки", "пуста" in world.item_hint(None),
      world.item_hint(None))

# Клавиша I открывает и закрывает сумку
check("сумка сначала закрыта", world.inventory_open is False)
press(world, Qt.Key_I)
check("I открывает сумку", world.inventory_open is True)
press(world, Qt.Key_I)
check("I закрывает сумку", world.inventory_open is False)

# Собираем разные предметы: банан, рыбу, оружие, бревно и готовое блюдо
world.player_row, world.player_col = game.BANANA_SPOTS[0]
world.pick_up()
world.player_row, world.player_col = game.FISH_SPOTS[0]
world.pick_up()
world.player_row, world.player_col = (3, 7)
world.pick_up()                       # палка
world.inventory[game.LOG] = 3
world.inventory[game.BAKED_BANANA] = 1

check("предметы в сумке идут по порядку слотов",
      world.inventory_order() == [game.BANANA, game.FISH, game.BAKED_BANANA,
                                  game.STICK, game.LOG],
      world.inventory_order())
check("первый слот — еда", world.selected_item() == game.BANANA,
      world.selected_item())
check("подсказка про банан", "E" in world.item_hint(game.BANANA),
      world.item_hint(game.BANANA))
check("подсказка про рыбу", "костра" in world.item_hint(game.FISH),
      world.item_hint(game.FISH))
check("подсказка про бревно", "плот" in world.item_hint(game.LOG),
      world.item_hint(game.LOG))
check("подсказка про оружие", "урон" in world.item_hint(game.STICK),
      world.item_hint(game.STICK))

# Пока сумка открыта, клавиши работают по ней, а человечек не ходит
world.inventory_open = True
steps_before = world.steps
position_before = (world.player_row, world.player_col)

press(world, Qt.Key_Right)
check("стрелка вправо листает слоты",
      world.selected_item() == game.FISH, world.selected_item())
press(world, Qt.Key_Left)
check("стрелка влево возвращает выбор", world.selected_item() == game.BANANA)
press(world, Qt.Key_D)
check("D тоже листает сумку", world.selected_item() == game.FISH)
check("человечек при этом не ходит",
      world.steps == steps_before
      and (world.player_row, world.player_col) == position_before)

press(world, Qt.Key_3)
check("цифра 3 выбирает третий слот",
      world.selected_item() == game.BAKED_BANANA, world.selected_item())

# В сумке можно использовать выбранный предмет
world.health = 50
press(world, Qt.Key_E)
check("блюдо из сумки съедено",
      world.health == 50 + game.DISH_HEAL[game.BAKED_BANANA], world.health)
check("блюдо ушло из сумки", game.BAKED_BANANA not in world.inventory,
      world.inventory)

press(world, Qt.Key_1)
check("выбор ушёл на первый слот", world.selected_item() == game.BANANA)
press(world, Qt.Key_E, autorep=True)
check("автоповтор E предмет не съедает",
      world.inventory.get(game.BANANA) == 1, world.inventory)
press(world, Qt.Key_E)
check("банан из сумки съеден",
      game.BANANA not in world.inventory, world.inventory)

press(world, Qt.Key_1)
check("теперь первый слот — рыба", world.selected_item() == game.FISH,
      world.selected_item())
press(world, Qt.Key_E)
check("сырую рыбу из сумки не едят", "костр" in world.message, world.message)
check("рыба осталась в сумке",
      world.inventory.get(game.FISH) == 1, world.inventory)

# Сумка пуста: использовать нечего
world.reset_game()
world.inventory_open = True
check("в пустой сумке использовать нечего",
      world.use_selected_item() is False)
check("подсказка про пустую сумку", "пуста" in world.message, world.message)

print("22. Отрисовка сумки")
paint_errors.clear()
world.reset_game()
world.player_row, world.player_col = (3, 7)
world.pick_up()                       # палка
world.inventory[game.LOG] = 4
world.inventory[game.FISH] = 2
world.inventory[game.FISHER_FEAST] = 1
render()
check("панель со слотами рисуется без ошибок",
      not paint_errors, paint_errors[:1])

paint_errors.clear()
world.inventory_open = True
render()
check("большая сумка поверх карты рисуется без ошибок",
      not paint_errors, paint_errors[:1])

# В сумке могут лежать все предметы игры сразу
paint_errors.clear()
world.reset_game()
for item in (game.BANANA, game.FISH, game.LOG):
    world.inventory[item] = 2
for weapon in game.WEAPON_DAMAGE:
    world.inventory[weapon] = 1
for dish in game.DISH_HEAL:
    world.inventory[dish] = 1
world.inventory_open = True
render()
check("сумка со всеми предметами рисуется без ошибок",
      not paint_errors, paint_errors[:1])
check("все предметы попали в слоты",
      len(world.inventory_order()) == 3 + len(game.WEAPON_DAMAGE)
      + len(game.DISH_HEAL), world.inventory_order())
check("слотов хватает на все предметы игры",
      len(world.inventory_order()) <= game.INVENTORY_SLOTS,
      len(world.inventory_order()))

# Сумка закрывается, если игра закончилась
world.reset_game()
world.inventory_open = True
world.health = 1
world.pirates = [{"row": world.player_row, "col": world.player_col + 1,
                  "health": game.PIRATE_HEALTH}]
world.on_pirate_timer()
check("на экране финала сумка закрыта", world.inventory_open is False)
check("экран финала с сумкой рисуется без ошибок",
      not paint_errors, paint_errors[:1])

print(f"\nИтог: успешно {ok}, провалено {failed}")
sys.exit(1 if failed else 0)

