# -*- coding: utf-8 -*-
"""
Быстрая безоконная проверка механики ракетницы (P) и выстрела (X).

Запуск:
    QT_QPA_PLATFORM=offscreen python3 -m island_game.test_patron_fire
"""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from island_game import (
    GameWorld,
    PATRON,
    PATRON_DAMAGE,
    BANANA,
    SAND,
    WATER,
    WALKABLE,
)
from island_game.world import map_inside

EAST = (0, 1)

APP = QApplication.instance() or QApplication(sys.argv)


def _ready(world, dist):
    """Гарантирует, что клеток dist по пути на восток проходимы."""
    for k in range(1, dist + 1):
        r, c = world.player_row, world.player_col + k
        assert map_inside(world.world, r, c), f"клетка {r},{c} вне карты"
        if world.world[r][c] not in WALKABLE:
            world.world[r][c] = SAND


def main():
    checks = 0

    def ok(cond, label):
        nonlocal checks
        assert cond, f"ПРОВАЛ: {label}"
        checks += 1
        print(f"  ok — {label}")

    g = GameWorld()
    _ready(g, 2)

    r = g.player_row
    c = g.player_col

    # --- Сценарий 1: выстрел убивает пирата, роняет банан, тратит ракетницу --
    print("Сценарий 1: попадание и убийство")
    g.inventory = {PATRON: 2}
    g.facing = EAST
    pirate = {"row": r, "col": c + 2, "health": 10, "damage": 5}
    g.pirates = [pirate]
    assert g.fire() is True
    ok(g.inventory.get(PATRON, 0) == 1, "потрачена одна ракетница (2 -> 1)")
    ok(len(g.bullets) == 1, "пуля создана и летит")

    # Прогоняем тики анимации, пока пуля не долетит
    ticks = 0
    while g.bullets and ticks < 50:
        g.on_bullet_tick()
        ticks += 1
    ok(not g.bullets, f"пуля долетела за {ticks} тиков")
    ok(pirate not in g.pirates, "пират повержен и удалён из списка")
    ok(g.items.get((r, c + 2)) == BANANA, "на месте пирата остался банан")
    ok("повержены" in g.message, f"сообщение о победе после убийства: {g.message!r}")

    # --- Сценарий 2: попадание не убивает, снимает ровно PATRON_DAMAGE ------
    print("Сценарий 2: урон без убийства")
    g.inventory = {PATRON: 1}
    g.facing = EAST
    boss = {"row": r, "col": c + 2, "health": 100, "damage": 5}
    g.pirates = [boss]
    assert g.fire() is True
    ok(g.inventory.get(PATRON, 0) == 0, "ракетница потрачена (1 -> 0)")
    ok(len(g.bullets) == 1, "пуля создана и летит")

    ticks = 0
    while g.bullets and ticks < 50:
        g.on_bullet_tick()
        ticks += 1
    ok(not g.bullets, f"пуля долетела за {ticks} тиков")
    ok(boss["health"] == 100 - PATRON_DAMAGE,
       f"урон ровно {PATRON_DAMAGE} (здоровье {boss['health']})")
    ok(boss in g.pirates, "враг жив и остаётся на карте")
    ok("ракетница" in g.message, f"текст выстрела через ракетницу: {g.message!r}")

    # --- Сценарий 3: ракетницы нет — выстрел невозможен --------------------
    print("Сценарий 3: нечего стрелять")
    g.inventory = {}
    g.facing = EAST
    pirate = {"row": r, "col": c + 2, "health": 10, "damage": 5}
    g.pirates = [pirate]
    assert g.fire() is False
    ok(g.inventory.get(PATRON, 0) == 0, "ракетниц нет и тратится нечего")
    ok(pirate["health"] == 10, "враг не пострадал (10)")
    ok("Боезапас" in g.message, f"сообщение про отсутствие боезапаса: {g.message!r}")

    # --- Сценарий 4: цели нет — пуля летит и гаснет в море -------------------
    print("Сценарий 4: выстрел без цели")
    g.inventory = {PATRON: 1}
    g.facing = EAST
    g.pirates = []
    g.rocks = {}                # чтобы пуля не встретила скалу у берега
    assert g.fire() is True
    ok(g.inventory.get(PATRON, 0) == 0, "патрон потрачен (1 -> 0)")
    ok(len(g.bullets) == 1, "пуля создана и летит")

    ticks = 0
    while g.bullets and ticks < 50:
        g.on_bullet_tick()
        ticks += 1
    ok(not g.bullets, f"пуля погасла за {ticks} тиков")
    ok("утонула" in g.message, f"пуля утонула в море: {g.message!r}")

    # --- Сценарий 5: пират за преградой (водой) — пуля тонет раньше --------
    print("Сценарий 5: выстрел перекрыт водой")
    g.inventory = {PATRON: 1}
    g.facing = EAST
    g.world[r][c + 1] = WATER   # вода на клетке впереди
    g.world[r][c + 2] = SAND    # проход за водой, там пират
    pirate = {"row": r, "col": c + 2, "health": 10, "damage": 5}
    g.pirates = [pirate]
    assert g.fire() is True
    ok(g.inventory.get(PATRON, 0) == 0, "патрон потрачен (пуля улетела)")
    ok(len(g.bullets) == 1, "пуля летит к преграде")

    ticks = 0
    while g.bullets and ticks < 50:
        g.on_bullet_tick()
        ticks += 1
    ok(not g.bullets, f"пуля погасла за {ticks} тиков")
    ok("утонула" in g.message, f"сообщение про пулю в воде: {g.message!r}")
    ok(pirate["health"] == 10, "враг за преградой не пострадал (10)")
    ok(pirate in g.pirates, "враг жив за водой")

    print(f"\nВсё хорошо: пройдено проверок: {checks}.")


if __name__ == "__main__":
    main()
