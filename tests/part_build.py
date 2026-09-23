# -*- coding: utf-8 -*-
"""
Разделы 11-15. Рубка, плот, костёр и экраны победы.

Человечек рубит деревья и получает брёвна, собирает плот
у моря, плавает на нём, рыбачит, складывает сигнальный
костёр в лагере и уплывает домой. Здесь же рисуются карта
с плотом и экраны победы.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def run(session):
    """Прогоняет разделы 11-15: рубка, плот и сигнальный костёр."""

    print("11. Рубка деревьев")
    session.world.reset_game()
    session.world.inventory[game.AXE] = 1
    session.check("топор в руках", session.world.weapon_name() == game.AXE)
    session.check("топор валит дерево с одного удара",
          game.WEAPON_DAMAGE[game.AXE] * game.AXE_TREE_BONUS >= game.TREE_STRENGTH)

    tree_spot = (8, 7)          # дерево прямо под стартовой клеткой
    session.world.player_row, session.world.player_col = session.player
    session.world.facing = (1, 0)
    session.world.attack_ready = True
    session.check("удар по дереву засчитан", session.world.attack(1, 0) is True)
    session.check("дерево исчезло из списка деревьев", tree_spot not in session.world.trees)
    session.check("клетка дерева стала травой",
          session.world.world[tree_spot[0]][tree_spot[1]] == game.GRASS)
    session.check("за дерево дали брёвна",
          session.world.inventory.get(game.LOG) == game.LOGS_PER_TREE, session.world.inventory)
    session.check("всего заготовлено брёвен", session.world.wood_collected == game.LOGS_PER_TREE)
    session.check("срубленное дерево открыло проход",
          session.world.try_move(1, 0) is True
          and (session.world.player_row, session.world.player_col) == tree_spot)

    # Палкой дерево валится не сразу: её урона не хватает
    session.world.reset_game()
    session.world.inventory[game.STICK] = 1
    session.world.player_row, session.world.player_col = session.player
    session.world.facing = (1, 0)
    session.world.attack_ready = True
    session.world.attack(1, 0)
    session.check("палка только надрубает дерево",
          session.world.trees.get(tree_spot)
          == game.TREE_STRENGTH - game.WEAPON_DAMAGE[game.STICK],
          session.world.trees.get(tree_spot))

    print("12. Сборка плота")
    session.world.reset_game()
    beach = (7, 11)             # пляж, за которым сразу море
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)
    session.check("без брёвен плот не собрать", session.world.build() is False)
    session.check("подсказка, сколько брёвен нужно",
          str(game.RAFT_LOGS) in session.world.message, session.world.message)

    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.check("у моря плот собирается", session.world.build() is True)
    session.check("плот встал на воду", session.world.world[7][12] == game.RAFT,
          session.world.world[7][12])
    session.check("место плота запомнено", session.world.raft_spot == (7, 12))
    session.check("брёвна ушли на плот", game.LOG not in session.world.inventory,
          session.world.inventory)
    session.check("человечек остался на берегу",
          (session.world.player_row, session.world.player_col) == beach)
    session.check("второй плот не собрать", session.world.build() is False)
    session.check("в панели видно, что плот готов",
          "готов" in session.world.wood_progress_text(), session.world.wood_progress_text())

    # Плот строят только у самой воды
    session.world.reset_game()
    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.world.player_row, session.world.player_col = session.player
    session.world.facing = (0, 1)
    session.check("в глубине острова плот не собрать", session.world.build() is False)
    session.check("плот не появился на карте", session.world.world[7][8] != game.RAFT)

    print("13. Плот — настоящая лодка")
    session.world.reset_game()
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)

    # Пешком по морю не пройти: воду переплывают только на плоту
    session.check("пешком по морю не пройти", session.world.try_move(0, 1) is False)
    session.check("человечек остался на берегу",
          (session.world.player_row, session.world.player_col) == beach)

    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.check("у моря плот собирается", session.world.build() is True)
    session.check("плот встал на воду перед человечком",
          session.world.world[7][12] == game.RAFT)

    # Шаг в плот — это посадка на борт, а не конец игры
    session.check("шаг в плот — посадка на борт", session.world.try_move(0, 1) is True)
    session.check("человечек на борту", session.world.on_raft is True)
    session.check("человечек стоит на клетке плота",
          (session.world.player_row, session.world.player_col) == (7, 12))
    session.check("место плота запомнено", session.world.raft_spot == (7, 12))
    session.check("посадка на плот игру не заканчивает", session.world.game_over is False)
    session.check("в панели видно, что человечек на борту",
          "на борту" in session.world.raft_state_text(), session.world.raft_state_text())

    # Рыбалка с плота: улов и промах
    saved_random = game.random.random
    game.random.random = lambda: 0.1          # рыба клюёт
    session.check("с плота ловится рыба", session.world.fish_from_raft() is True)
    session.check("рыба попала в сумку",
          session.world.inventory.get(game.FISH) == 1, session.world.inventory)
    session.check("улов посчитан", session.world.fish_caught == 1, session.world.fish_caught)
    game.random.random = lambda: 0.9          # рыба срывается
    session.check("иногда рыба срывается с крючка", session.world.fish_from_raft() is False)
    session.check("промах рыбу не добавляет",
          session.world.inventory.get(game.FISH) == 1, session.world.inventory)
    game.random.random = saved_random

    # На плоту человечек гребёт по морю: плот плывёт вместе с ним
    session.check("шаг вправо по морю — плот гребёт", session.world.try_move(0, 1) is True)
    session.check("плот уплыл с прежней клетки",
          session.world.world[7][12] == game.WATER, session.world.world[7][12])
    session.check("плот стоит на новой клетке", session.world.world[7][13] == game.RAFT,
          session.world.world[7][13])
    session.check("место плота обновилось", session.world.raft_spot == (7, 13))
    session.check("человечек плывёт на борту",
          (session.world.player_row, session.world.player_col) == (7, 13)
          and session.world.on_raft is True)

    session.check("грести можно и назад", session.world.try_move(0, -1) is True)
    session.check("плот вернулся к берегу", session.world.raft_spot == (7, 12))
    session.check("человечек вернулся на плот", session.world.world[7][12] == game.RAFT)

    # Шаг с плота на берег: человечек сходит на сушу, плот остаётся у берега
    session.check("шаг с плота на берег", session.world.try_move(0, -1) is True)
    session.check("человечек снова на суше", session.world.on_raft is False)
    session.check("человечек встал на берег",
          (session.world.player_row, session.world.player_col) == beach)
    session.check("плот остался у берега", session.world.raft_spot == (7, 12))
    session.check("плот стоит на воде", session.world.world[7][12] == game.RAFT)
    session.check("в панели видно, где плот",
          "(12, 7)" in session.world.raft_state_text(), session.world.raft_state_text())

    # Пираты по воде не ходят, поэтому на плоту человечек в безопасности
    for _ in range(20):
        session.world.on_pirate_timer()
    session.check("пираты не заходят в море",
          all(session.world.world[p["row"]][p["col"]] in game.WALKABLE
              for p in session.world.pirates),
          [session.world.world[p["row"]][p["col"]] for p in session.world.pirates])

    # Плот уходит за край карты — человечек уплывает домой
    session.world.reset_game()
    session.world.pirates = []
    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)
    session.world.build()
    session.world.try_move(0, 1)          # взошёл на плот: (7, 12)
    session.world.try_move(0, 1)          # (7, 13)
    session.world.try_move(0, 1)          # (7, 14) — последняя вода в ряду
    session.check("человечек у края карты",
          (session.world.player_row, session.world.player_col) == (7, 14))
    session.check("за краем карты плот уплывает домой", session.world.try_move(0, 1) is True)
    session.check("человечек победил", session.world.won is True)
    session.check("причина победы — плот", session.world.win_reason == game.WIN_RAFT)
    session.check("игра окончена", session.world.game_over is True)
    session.check("пираты остановлены", not session.world.pirate_timer.isActive())
    session.check("в сообщении подсказка про R", "R" in session.world.message, session.world.message)
    session.check("после победы шагов нет", session.world.try_move(0, -1) is False)
    session.check("после победы построек нет", session.world.build() is False)

    print("14. Сигнальный костёр в лагере")
    session.world.reset_game()
    camps = [spot for spot in game.reachable_tiles(session.world.world, session.player)
             if session.world.world[spot[0]][spot[1]] == game.FIRE]
    session.check("в лагере есть костёр", len(camps) == 1, camps)

    session.world.player_row, session.world.player_col = camps[0]
    session.world.facing = (0, 1)
    session.world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS - 1
    session.check("мало брёвен для костра", session.world.build() is False)
    session.check("подсказка, сколько брёвен нужно",
          str(game.SIGNAL_FIRE_LOGS) in session.world.message, session.world.message)
    session.check("костёр ещё не сложен", session.world.signal_fire is False)

    session.world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS
    session.check("костёр сложен", session.world.build() is True)
    session.check("костёр отмечен в игре", session.world.signal_fire is True)
    session.check("человечка забрали спасатели",
          session.world.won is True and session.world.win_reason == game.WIN_FIRE)
    session.check("брёвна ушли на костёр", game.LOG not in session.world.inventory,
          session.world.inventory)

    print("15. Отрисовка плота и экрана победы")
    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)
    session.world.build()
    session.render()
    session.check("карта с плотом рисуется без ошибок", not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.check("шаг в плот — посадка на борт", session.world.try_move(0, 1) is True)
    session.check("грести по морю", session.world.try_move(0, 1) is True)
    session.render()
    session.check("карта с человечком на плоту рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.check("за краем карты плот уплывает домой", session.world.try_move(0, 1) is True)
    session.render()
    session.check("экран победы с плотом рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS
    session.world.player_row, session.world.player_col = camps[0]
    session.world.facing = (0, 1)
    session.world.build()
    session.render()
    session.check("экран победы у костра рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
