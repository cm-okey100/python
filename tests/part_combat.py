# -*- coding: utf-8 -*-
"""
Разделы 3-9. Бой, оружие, проигрыш и рестарт.

Пират идёт к человечку и бьёт его, человечек бьёт в ответ
и подбирает оружие, побеждённый пират оставляет банан,
игра заканчивается проигрышем, а клавиша R начинает её
заново. Пираты не наступают друг на друга.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

from PyQt5.QtCore import Qt

import island_survival_map as game


def run(session):
    """Прогоняет разделы 3-9: бой с пиратами и перезапуск игры."""

    print("3. Пират идёт к человечку и бьёт его")
    session.world.reset_game()
    session.world.pirates = [{"row": 7, "col": 4, "health": game.PIRATE_HEALTH}]
    session.check("пират начинает на расстоянии 3", game.manhattan((7, 4), session.player) == 3)
    session.world.on_pirate_timer()
    session.check("первый шаг навстречу человечку",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"]) == (7, 5),
          session.world.pirates[0])
    session.world.on_pirate_timer()
    session.check("второй шаг вплотную",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"]) == (7, 6),
          session.world.pirates[0])
    session.check("до удара здоровье не тронуто", session.world.health == 100)
    session.world.on_pirate_timer()
    session.check("пират ударил человечка рядом",
          session.world.health == 100 - game.PIRATE_DAMAGE, session.world.health)
    session.check("пират не встал на клетку человечка",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"]) == (7, 6))

    print("4. Человечек бьёт пирата")
    session.world.reset_game()
    session.world.pirates = [{"row": 7, "col": 8, "health": game.PIRATE_HEALTH}]
    session.check("удар в пирата засчитан", session.world.attack(0, 1) is True)
    session.check("пират получил 4 урона",
          session.world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE,
          session.world.pirates[0])
    session.check("следующий удар пока недоступен", session.world.attack(0, 1) is False)
    session.world.attack_ready = True
    session.check("шаг в пирата это удар, а не шаг",
          session.world.try_move(0, 1) is True
          and (session.world.player_row, session.world.player_col) == session.player)
    session.check("человечек смотрит вправо", session.world.facing == (0, 1))
    session.world.attack_ready = True
    session.check("удар по воздуху ничего не ломает", session.world.attack(0, -1) is False)
    session.check("человечек посмотрел влево", session.world.facing == (0, -1))

    print("5. Оружие усиливает удар")
    # Оружие подбирается от слабого к сильному: в руках остаётся самое
    # сильное из найденного, и урон совпадает с очередным оружием
    for spot, weapon, damage in (((3, 7), game.STICK, 8), ((4, 9), game.SPEAR, 12),
                                 ((6, 4), game.AXE, 14), ((9, 6), game.SABER, 20)):
        session.world.player_row, session.world.player_col = spot
        session.check(f"на клетке {spot} лежит {weapon}", session.world.pick_up() is True)
        session.check(f"{weapon}: урон {damage}", session.world.attack_damage() == damage,
              session.world.attack_damage())
        session.check(f"в руках {weapon}", session.world.weapon_name() == weapon)

    session.check("в инвентаре всё оружие с карты",
          sum(1 for item in session.world.inventory if item in game.WEAPON_DAMAGE)
          == len(game.WEAPON_SPOTS))
    session.check("текст инвентаря собирается", game.SABER in session.world.inventory_text(),
          session.world.inventory_text())

    print("6. Побеждённый пират оставляет банан")
    session.world.pirates = [{"row": 7, "col": 8, "health": game.WEAPON_DAMAGE[game.SABER]}]
    session.world.player_row, session.world.player_col = session.player
    bananas_before = session.world.inventory.get(game.BANANA, 0)
    session.world.attack_ready = True
    session.check("один удар саблей убивает пирата", session.world.attack(0, 1) is True)
    session.check("пират исчез с карты", session.world.pirates == [])
    session.check("счётчик побеждённых пиратов", session.world.defeated == 1)
    session.check("на месте боя лежит банан", session.world.items.get((7, 8)) == game.BANANA)
    session.check("бананы в инвентаре не изменились",
          session.world.inventory.get(game.BANANA, 0) == bananas_before)

    print("7. Проигрыш и рестарт")
    session.world.reset_game()
    session.world.pirates = [{"row": 7, "col": 8, "health": game.PIRATE_HEALTH}]
    session.world.health = 5
    session.world.on_pirate_timer()
    session.check("здоровье не ушло ниже нуля", session.world.health == 0)
    session.check("игра окончена", session.world.game_over is True)
    session.check("пираты остановлены", not session.world.pirate_timer.isActive())
    session.check("шаги после проигрыша не работают", session.world.try_move(0, -1) is False)
    session.check("удары после проигрыша не работают", session.world.attack(0, 1) is False)
    session.check("в сообщении подсказка про R", "R" in session.world.message, session.world.message)

    session.press(Qt.Key_R)
    session.check("R начинает игру заново",
          session.world.game_over is False and session.world.health == game.PLAYER_MAX_HEALTH)
    session.check("пираты вернулись", len(session.world.pirates) == 3)
    session.check("предметы вернулись на карту",
          len(session.world.items) == (len(game.BANANA_SPOTS) + len(game.FISH_SPOTS)
                               + len(game.WEAPON_SPOTS)))
    session.check("инвентарь пуст после рестарта", session.world.inventory == {})
    session.check("таймер пиратов снова запущен", session.world.pirate_timer.isActive())

    print("8. Удар по Space и F")
    session.world.pirates = [{"row": session.player[0], "col": session.player[1] + 1,
                      "health": game.PIRATE_HEALTH}]
    session.world.facing = (0, 1)
    session.press(Qt.Key_Space)
    session.check("Space бьёт в сторону взгляда",
          session.world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE,
          session.world.pirates)
    session.world.attack_ready = True
    session.press(Qt.Key_Space, autorep=True)
    session.check("автоповтор клавиши удар не повторяет",
          session.world.pirates[0]["health"] == game.PIRATE_HEALTH - game.PUNCH_DAMAGE)
    session.world.attack_ready = True
    session.press(Qt.Key_F)
    session.check("F тоже бьёт",
          session.world.pirates[0]["health"] == game.PIRATE_HEALTH - 2 * game.PUNCH_DAMAGE)

    print("9. Пираты не наступают друг на друга")
    session.world.reset_game()
    for _ in range(60):
        session.world.on_pirate_timer()
    positions = [(p["row"], p["col"]) for p in session.world.pirates]
    session.check("позиции пиратов уникальны", len(positions) == len(set(positions)), positions)
    session.check("пираты не стоят на клетке человечка",
          (session.world.player_row, session.world.player_col) not in positions, positions)
    session.check("пираты догнали человечка за 60 ходов",
          min(game.manhattan(p, (session.world.player_row, session.world.player_col))
              for p in positions) == 1, positions)
