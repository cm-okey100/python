# -*- coding: utf-8 -*-
"""
Раздел 38. Браузерное ядро: игра без Qt (Pyodide).

BrowserGame собирает те же миксины, что и оконная игра, но без Qt:
таймеры — PyTimer, управление — строками клавиш, рендер — snapshot()
для JavaScript. Здесь проверяется, что ядро живёт без окон: ходьба,
бой, крафт, пауза, сохранение в файл (в браузере — localStorage)
и JSON-снимок состояния.

Раздел работает с отдельным BrowserGame и временной папкой сохранений,
чтобы не трогать общую сцену и настоящий файл.
"""

import json
import os
import tempfile

import island_game.saves as saves
from island_game.browser_core import BrowserGame, PyTimer
from island_game import config as game


def run(session):
    """Проверяет ядро браузерной версии без Qt."""
    print("38. Браузерное ядро")
    world = BrowserGame()

    tmp = tempfile.mkdtemp()
    saves.SAVE_DIR = tmp
    saves.SAVE_PATH = os.path.join(tmp, "savegame.json")

    # 1) Ядро собралось без Qt: мир, пираты, деревья, жители на месте.
    session.check("мир собран без Qt",
                  len(world.world) > 0 and len(world.pirates) > 0
                  and len(world.trees) > 0)
    session.check("таймеры — PyTimer, а не Qt",
                  isinstance(world.pirate_timer, PyTimer)
                  and world.pirate_timer.isActive())

    # 2) Снимок для JavaScript сериализуется в JSON целиком.
    snap = world.snapshot()
    text = json.dumps(snap, ensure_ascii=False)
    session.check("снимок сериализуется в JSON", len(text) > 1000)
    session.check("в снимке есть карта, игрок и панель",
                  len(snap["tiles"]) == 15 and len(snap["tiles"][0]) == 21
                  and "player" in snap and "hotbar" in snap)

    # 3) Клавиши строками: движение и удар.
    start = (world.player_row, world.player_col)
    world.press("right")
    session.check("press(right) двигает человечка",
                  (world.player_row, world.player_col)
                  == (start[0], start[1] + 1))
    session.check("человечек смотрит вправо", world.facing == (0, 1))
    world.release("right")
    session.check("release останавливает движение",
                  world.move_dx == 0 and not world.timer.isActive())

    # 4) Удержание клавиши: тик таймера делает шаг.
    world.press("up")
    row_before = world.player_row
    world.tick(200)     # больше MOVE_DELAY_MS — таймер сделал шаг
    session.check("тик таймера двигает при удержании",
                  world.player_row < row_before)
    world.release("up")

    # 5) Бой и добыча: удар по дереву строкой «space».
    tree = sorted(world.trees)[0]
    world.player_row, world.player_col = tree[0], tree[1] - 1
    world.facing = (0, 1)
    strength = world.trees[tree]
    world.press("space")
    session.check("space рубит дерево",
                  tree not in world.trees
                  or world.trees[tree] < strength)

    # 6) Выстрел: патроны в сумке, клавиша «x».
    world.inventory = {game.PATRON: 1}
    world.facing = (0, 1)
    world.press("x")
    session.check("x выстреливает патрон",
                  world.inventory.get(game.PATRON, 0) == 0
                  and len(world.bullets) == 1)

    # 7) Мастерская и сумка открываются строками «k» и «i».
    world.press("k")
    session.check("k открывает мастерскую", world.craft_open is True)
    world.press("esc")
    session.check("esc закрывает мастерскую", world.craft_open is False)
    world.press("i")
    session.check("i открывает сумку", world.inventory_open is True)
    world.press("esc")
    session.check("esc закрывает сумку", world.inventory_open is False)

    # 8) Пауза: мир замирает, тики не тратят сытость.
    world.pause_game()
    hunger = world.hunger
    world.tick(6000)
    session.check("на паузе сытость не падает", world.hunger == hunger)
    world.resume_game()
    world.tick(6000)
    session.check("после паузы сытость снова падает",
                  world.hunger < hunger)

    # 9) Сохранение и загрузка без Qt (на компьютере — файл,
    #    в браузере — localStorage).
    world.health = 55
    session.check("save_game сохраняет", world.save_game() is True)
    world.reset_game()
    session.check("load_game возвращает партию",
                  world.load_game() is True and world.health == 55,
                  world.health)

    # 10) Esc без меню: пауза и сигнал наружу (его слушает JavaScript).
    calls = []
    world.on_exit = lambda: calls.append(1)
    world.press("esc")
    session.check("esc ставит паузу и зовёт меню",
                  world.paused is True and calls == [1])
    world.resume_game()

    # 11) Пещера Стража: вход, тики и снимок не падают. Регрессия:
    # snapshot() звал cave_light_radius() из оконной отрисовки, которой
    # в браузере нет, — игра замирала при входе в любую пещеру.
    guard_cave = next(c for c in world.caves
                      if c.get("boss", {}).get("kind") == "guard")
    row, col = sorted(guard_cave["cells"])[0]
    world.player_row, world.player_col = row, col - 1
    world.press("d")
    session.check("человечек вошёл в пещеру Стража", world.in_cave is True)
    for _ in range(10):
        world.tick(100)
    snap = world.snapshot()
    session.check("снимок грота: босс и свет факела",
                  snap["boss"]["kind"] == "guard"
                  and snap["light_radius"] > 0,
                  snap.get("boss"))
    for key in ("w", "a", "s", "d"):
        world.press(key)
        world.tick(100)
    session.check("движение по гроту не роняет снимок",
                  world.snapshot()["in_cave"] is True)

    # 12) Проигрыш от Стража называет Стража, а не пиратов.
    boss = world.cave.get("boss")
    world.player_row, world.player_col = boss["row"] + 1, boss["col"]
    world.health = 1
    world.cave_boss_strike()     # Страж хлещет вплотную подошедшего
    snap = world.snapshot()
    session.check("Страж одолел — и заголовок про Стража",
                  world.game_over is True
                  and snap["defeat_title"] == "Страж одолел человечка!",
                  snap.get("defeat_title"))

    # 13) Спут со слугами виден в снимке грота: раньше список pirates
    #     в пещере рендер не рисовал, и враги кусали невидимками.
    world.reset_game()
    spurt_cave = next(c for c in world.caves if c.get("spurt"))
    row, col = sorted(spurt_cave["cells"])[0]
    world.player_row, world.player_col = row, col - 1
    world.press("d")
    snap = world.snapshot()
    kinds = [(p["spurt"], p["minion"]) for p in snap["pirates"]]
    session.check("человечек в банановом гроте", world.in_cave is True)
    session.check("в снимке Спут и две слуги с флагами",
                  kinds.count((True, False)) == 1
                  and kinds.count((False, True)) == 2, kinds)
