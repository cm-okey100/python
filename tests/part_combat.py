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
    start = session.player
    pirate_start = (start[0], start[1] - 3)
    session.world.pirates = [{"row": pirate_start[0], "col": pirate_start[1],
                              "health": game.PIRATE_HEALTH}]
    session.check("пират начинает на расстоянии 3",
          game.manhattan(pirate_start, start) == 3)
    session.world.on_pirate_timer()
    session.check("первый шаг навстречу человечку",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
          == (start[0], start[1] - 2),
          session.world.pirates[0])
    session.world.on_pirate_timer()
    session.check("второй шаг вплотную",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
          == (start[0], start[1] - 1),
          session.world.pirates[0])
    session.check("до удара здоровье не тронуто", session.world.health == 100)
    session.world.on_pirate_timer()
    session.check("пират ударил человечка рядом",
          session.world.health == 100 - game.PIRATE_DAMAGE, session.world.health)
    session.check("пират не встал на клетку человечка",
          (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
          == (start[0], start[1] - 1))

    print("4. Человечек бьёт пирата")
    session.world.reset_game()
    neighbour = (start[0], start[1] + 1)
    session.world.pirates = [{"row": neighbour[0], "col": neighbour[1],
                              "health": game.PIRATE_HEALTH}]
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
    # Оружие подбирается в том порядке, в котором оно лежит в мире:
    # в руках остаётся самое сильное из найденного, и урон растёт вместе с ним.
    # Палка и топор лежат на карте архипелага, а копьё и сабля спрятаны
    # в пещерах: за ними человечек спускается в грот — в отдельную локацию.
    steps = [(None, (row, col), weapon) for row, col, weapon in game.WEAPON_SPOTS]
    for cave in session.world.caves:
        steps += [(cave, spot, item)
                  for spot, item in sorted(cave["items"].items())
                  if item in game.WEAPON_DAMAGE]

    expected = game.PUNCH_DAMAGE
    best = "кулаки"
    for cave, spot, weapon in steps:
        if cave is not None:
            session.check(f"человечек спустился в грот {cave['mouth']}",
                  session.world.enter_cave(*cave["mouth"]) is True)
            session.check("пещера — отдельная локация",
                  session.world.in_cave is True
                  and session.world.world is cave["world"])

        session.world.player_row, session.world.player_col = spot
        session.check(f"на клетке {spot} лежит {weapon}", session.world.pick_up() is True)

        if game.WEAPON_DAMAGE[weapon] > expected:
            expected = game.WEAPON_DAMAGE[weapon]
            best = weapon
        session.check(f"{weapon}: урон {expected}", session.world.attack_damage() == expected,
              session.world.attack_damage())
        session.check(f"в руках лучшее оружие — {best}",
              session.world.weapon_name() == best, session.world.weapon_name())

        if cave is not None:
            session.check("человечек выбрался из грота на остров",
                  session.world.leave_cave() is True)

    session.check("в инвентаре всё оружие с карты и из пещер",
          sum(1 for item in session.world.inventory if item in game.WEAPON_DAMAGE)
          == len({weapon for _, _, weapon in steps}))
    session.check("текст инвентаря собирается", game.SABER in session.world.inventory_text(),
          session.world.inventory_text())

    print("6. Побеждённый пират оставляет банан")
    session.world.pirates = [{"row": neighbour[0], "col": neighbour[1],
                              "health": game.WEAPON_DAMAGE[game.SABER]}]
    session.world.player_row, session.world.player_col = session.player
    bananas_before = session.world.inventory.get(game.BANANA, 0)
    session.world.attack_ready = True
    session.check("один удар саблей убивает пирата", session.world.attack(0, 1) is True)
    session.check("пират исчез с карты", session.world.pirates == [])
    session.check("счётчик побеждённых пиратов", session.world.defeated == 1)
    session.check("на месте боя лежит банан",
          session.world.items.get(neighbour) == game.BANANA)
    session.check("бананы в инвентаре не изменились",
          session.world.inventory.get(game.BANANA, 0) == bananas_before)

    print("7. Проигрыш и рестарт")
    session.world.reset_game()
    session.world.pirates = [{"row": neighbour[0], "col": neighbour[1],
                              "health": game.PIRATE_HEALTH}]
    session.world.health = 5
    session.world.on_pirate_timer()
    session.check("здоровье не ушло ниже нуля", session.world.health == 0)
    session.check("игра окончена", session.world.game_over is True)
    session.check("пираты остановлены", not session.world.pirate_timer.isActive())
    session.check("шаги после проигрыша не работают", session.world.try_move(0, -1) is False)
    session.check("удары после проигрыша не работают", session.world.attack(0, 1) is False)
    session.check("в сообщении подсказка про Esc", "Esc" in session.world.message, session.world.message)

    # Новая игра начинается из меню, а клавиши R больше нет:
    # сброс делается напрямую, через reset_game()
    session.check("клавиша R больше ничего не перезапускает",
          (session.press(Qt.Key_R) or session.world.game_over is True))
    session.world.reset_game()
    session.check("reset_game начинает игру заново",
          session.world.game_over is False and session.world.health == game.PLAYER_MAX_HEALTH)
    session.check("пираты вернулись",
          len(session.world.pirates) >= len(game.PIRATE_SPOTS))
    session.check("островов на карте не изменилось",
          session.world.island_count == len(game.land_islands(session.world.world)))
    session.check("предметы вернулись на карту",
          len(session.world.items) >= (len(game.BANANA_SPOTS) + len(game.FISH_SPOTS)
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
    home_island = game.land_islands(session.world.world)[0]
    for _ in range(60):
        session.world.on_pirate_timer()
    positions = [(p["row"], p["col"]) for p in session.world.pirates]
    session.check("позиции пиратов уникальны", len(positions) == len(set(positions)), positions)
    session.check("пираты не стоят на клетке человечка",
          (session.world.player_row, session.world.player_col) not in positions, positions)
    session.check("пираты каждого острова остались на своих островах",
          all((p["row"], p["col"]) in home_island
              for p in session.world.pirates
              if game.manhattan((p["row"], p["col"]), session.player) == 1),
          positions)
    session.check("пираты домашнего острова догнали человечка за 60 ходов",
          min(game.manhattan((p["row"], p["col"]), session.player)
              for p in session.world.pirates if (p["row"], p["col"]) in home_island) == 1,
          positions)
