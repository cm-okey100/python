# -*- coding: utf-8 -*-
"""
Разделы 11-15. Рубка, плот, костёр и экраны победы.

Человечек рубит деревья и получает брёвна, собирает плот
у моря, плавает на нём, рыбачит, перебирается на плоту
на дальний остров и складывает сигнальный костёр в лагере —
это единственный путь домой: за край карты на плоту не уплыть.
Здесь же рисуются карта с плотом и экран победы.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def east_beach(session):
    """
    Ищет на домашнем острове берег: проходимую клетку, за которой
    на восток сразу море. С такого пляжа человечек и столкнёт плот.
    """
    row, col = session.player
    while session.world.world[row][col + 1] != game.WATER:
        col += 1
    return (row, col)


def shore_landing(session, island):
    """
    Ищет на острове место для причала: берег и морскую клетку рядом.

    Возвращает (берег, вода): с этой морской клетки человечек на плоту
    сходит на берег острова.
    """
    for tile in sorted(island):
        if session.world.world[tile[0]][tile[1]] not in game.WALKABLE:
            continue

        water = game.sea_neighbors(session.world.world, *tile)
        if water:
            drow, dcol = water[0]
            return tile, (tile[0] + drow, tile[1] + dcol)

    return None, None


def run(session):
    """Прогоняет разделы 11-15: рубка, плот и сигнальный костёр."""

    print("11. Рубка деревьев")
    session.world.reset_game()
    session.world.inventory[game.AXE] = 1
    session.check("топор в руках", session.world.weapon_name() == game.AXE)
    session.check("топор валит дерево с одного удара",
          game.WEAPON_DAMAGE[game.AXE] * game.AXE_TREE_BONUS >= game.TREE_STRENGTH)

    # Дерево прямо под стартовой клеткой: под человечком растёт пальма
    tree_spot = (session.player[0] + 1, session.player[1])
    session.check("под стартовой клеткой растёт пальма",
          session.world.trees.get(tree_spot) is not None, tree_spot)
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
    beach = east_beach(session)         # пляж, за которым сразу море
    raft_cell = (beach[0], beach[1] + 1)
    session.check("берег найден у самой воды",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.WATER, beach)
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)
    session.check("без брёвен плот не собрать", session.world.build() is False)
    session.check("подсказка, сколько брёвен нужно",
          str(game.RAFT_LOGS) in session.world.message, session.world.message)

    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.check("у моря плот собирается", session.world.build() is True)
    session.check("плот встал на воду",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.RAFT,
          session.world.world[raft_cell[0]][raft_cell[1]])
    session.check("место плота запомнено", session.world.raft_spot == raft_cell)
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
    inland = (session.player[0], session.player[1] + 1)
    session.check("в глубине острова плот не собрать", session.world.build() is False)
    session.check("плот не появился на карте",
          session.world.world[inland[0]][inland[1]] != game.RAFT)

    print("13. Плот — настоящая лодка")
    session.world.reset_game()
    beach = east_beach(session)
    raft_cell = (beach[0], beach[1] + 1)
    session.world.player_row, session.world.player_col = beach
    session.world.facing = (0, 1)

    # Пешком по морю не пройти: воду переплывают только на плоту
    session.check("пешком по морю не пройти", session.world.try_move(0, 1) is False)
    session.check("человечек остался на берегу",
          (session.world.player_row, session.world.player_col) == beach)

    session.world.inventory[game.LOG] = game.RAFT_LOGS
    session.check("у моря плот собирается", session.world.build() is True)
    session.check("плот встал на воду перед человечком",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.RAFT)

    # Шаг в плот — это посадка на борт, а не конец игры
    session.check("шаг в плот — посадка на борт", session.world.try_move(0, 1) is True)
    session.check("человечек на борту", session.world.on_raft is True)
    session.check("человечек стоит на клетке плота",
          (session.world.player_row, session.world.player_col) == raft_cell)
    session.check("место плота запомнено", session.world.raft_spot == raft_cell)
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
    next_cell = (raft_cell[0], raft_cell[1] + 1)
    session.check("шаг вправо по морю — плот гребёт", session.world.try_move(0, 1) is True)
    session.check("плот уплыл с прежней клетки",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.WATER,
          session.world.world[raft_cell[0]][raft_cell[1]])
    session.check("плот стоит на новой клетке",
          session.world.world[next_cell[0]][next_cell[1]] == game.RAFT,
          session.world.world[next_cell[0]][next_cell[1]])
    session.check("место плота обновилось", session.world.raft_spot == next_cell)
    session.check("человечек плывёт на борту",
          (session.world.player_row, session.world.player_col) == next_cell
          and session.world.on_raft is True)

    session.check("грести можно и назад", session.world.try_move(0, -1) is True)
    session.check("плот вернулся к берегу", session.world.raft_spot == raft_cell)
    session.check("человечек вернулся на плот",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.RAFT)

    # Шаг с плота на берег: человечек сходит на сушу, плот остаётся у берега
    session.check("шаг с плота на берег", session.world.try_move(0, -1) is True)
    session.check("человечек снова на суше", session.world.on_raft is False)
    session.check("человечек встал на берег",
          (session.world.player_row, session.world.player_col) == beach)
    session.check("плот остался у берега", session.world.raft_spot == raft_cell)
    session.check("плот стоит на воде",
          session.world.world[raft_cell[0]][raft_cell[1]] == game.RAFT)
    session.check("в панели видно, где плот",
          f"({raft_cell[1]}, {raft_cell[0]})" in session.world.raft_state_text(),
          session.world.raft_state_text())

    # Пираты по воде не ходят, поэтому на плоту человечек в безопасности
    for _ in range(20):
        session.world.on_pirate_timer()
    session.check("пираты не заходят в море",
          all(session.world.world[p["row"]][p["col"]] in game.WALKABLE
              for p in session.world.pirates),
          [session.world.world[p["row"]][p["col"]] for p in session.world.pirates])

    # Плот перевозит на дальние острова: пешком туда не дойти
    islands = game.land_islands(session.world.world)
    foot = game.reachable_tiles(session.world.world, session.player)
    far_islands = [island for island in islands if island.isdisjoint(foot)]
    session.check("на карте есть дальние острова", len(far_islands) >= 3,
          len(far_islands))

    landing, water_cell = shore_landing(session, far_islands[0])
    session.check("на дальнем острове есть берег для причала",
          landing is not None and water_cell is not None, (landing, water_cell))
    session.world.world[water_cell[0]][water_cell[1]] = game.RAFT
    session.world.player_row, session.world.player_col = water_cell
    session.world.on_raft = True
    session.world.raft_spot = water_cell
    drow = landing[0] - water_cell[0]
    dcol = landing[1] - water_cell[1]
    session.check("человечек причалил к дальнему острову",
          session.world.try_move(drow, dcol) is True)
    session.check("человечек сошёл на берег дальнего острова",
          (session.world.player_row, session.world.player_col) == landing
          and session.world.on_raft is False)
    session.check("плот остался на воде у берега",
          session.world.world[water_cell[0]][water_cell[1]] == game.RAFT)
    session.check("по дальнему острову можно ходить пешком",
          len(game.reachable_tiles(session.world.world, landing)) > 1,
          len(game.reachable_tiles(session.world.world, landing)))

    # У восточного края открытой карты мир растёт: чем дальше плывёшь,
    # тем больше карта — и впереди появляются новые острова и пещеры
    session.world.reset_game()
    session.world.pirates = []
    last_col = max(len(row) for row in session.world.world) - 1
    edge = (beach[0], last_col)
    session.check("у восточного края открытой карты море",
          session.world.world[edge[0]][edge[1]] == game.WATER, edge)
    session.world.world[edge[0]][edge[1]] = game.RAFT
    session.world.player_row, session.world.player_col = edge
    session.world.on_raft = True
    session.world.raft_spot = edge
    before = (len(session.world.world), len(session.world.world[0]),
              session.world.island_count)

    session.check("плот у восточного края плывёт дальше: карта растёт",
          session.world.try_move(0, 1) is True)
    session.check("человечек уплыл на новую часть карты",
          (session.world.player_row, session.world.player_col)
          == (edge[0], edge[1] + 1))
    session.check("карта стала больше, и островов на ней прибавилось",
          (len(session.world.world), len(session.world.world[0]),
           session.world.island_count) > before, session.world.map_text())
    session.check("подсказка про рост карты",
          "выросла" in session.world.message, session.world.message)
    session.check("игра не окончена: домой на плоту не уплыть",
          session.world.game_over is False)
    session.check("победы нет", session.world.won is False)

    # Северный край карты тоже растёт: карта растёт во все стороны
    north = (0, edge[1])
    session.world.world[edge[0]][edge[1]] = game.WATER
    session.world.world[north[0]][north[1]] = game.RAFT
    session.world.player_row, session.world.player_col = north
    session.world.raft_spot = north
    before_rows = len(session.world.world)
    session.check("плот у северного края плывёт дальше: карта растёт на север",
          session.world.try_move(-1, 0) is True)
    session.check("карта выросла на север, а координаты не сдвинулись",
          len(session.world.world) > before_rows
          and session.world.player_row == north[0] - 1
          and session.world.world[game.START[0]][game.START[1]] in game.WALKABLE,
          (len(session.world.world), before_rows, session.world.player_row))
    session.check("человечек остался на плоту у нового края карты",
          session.world.on_raft is True
          and session.world.world[session.world.player_row][session.world.player_col]
          == game.RAFT)

    print("14. Сигнальный костёр в лагере")
    session.world.reset_game()
    camps = [spot for spot in game.reachable_tiles(session.world.world, session.player)
             if session.world.world[spot[0]][spot[1]] == game.FIRE]
    session.check("в лагере есть костёр", len(camps) == 1, camps)
    session.check("костёр — единственный путь домой: победы за плот нет",
          game.WIN_FIRE in game.WIN_TITLES and "плот" not in game.WIN_TITLES,
          game.WIN_TITLES)
    session.check("у плота нет победной концовки", not hasattr(game, "WIN_RAFT"))
    session.check("плот — лодка, а не спасение: концовки за него нет",
          not hasattr(session.world, "sail_away"))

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

    # Плот у края открытой карты: к востоку карта растёт, поэтому плот
    # плывёт дальше — впереди открываются новые острова
    session.paint_errors.clear()
    last_col = max(len(row) for row in session.world.world) - 1
    edge = (beach[0], last_col)
    session.world.world[session.world.raft_spot[0]][session.world.raft_spot[1]] = game.WATER
    session.world.world[edge[0]][edge[1]] = game.RAFT
    session.world.player_row, session.world.player_col = edge
    session.world.raft_spot = edge
    before = max(len(row) for row in session.world.world)
    session.check("у края карта растёт: плот плывёт дальше",
          session.world.try_move(0, 1) is True
          and max(len(row) for row in session.world.world) > before,
          (before, max(len(row) for row in session.world.world)))
    session.render()
    session.check("карта с плотом у края карты рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
    session.check("это не победа: игра не окончена",
          session.world.game_over is False and session.world.won is False)

    session.paint_errors.clear()
    session.world.reset_game()
    session.world.inventory[game.LOG] = game.SIGNAL_FIRE_LOGS
    session.world.player_row, session.world.player_col = camps[0]
    session.world.facing = (0, 1)
    session.world.build()
    session.render()
    session.check("экран победы у костра рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])
