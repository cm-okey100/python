# -*- coding: utf-8 -*-
"""Headless-проверка: в гроте шаг навстречу Спут/слуге бьёт, как пират на острове."""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication

app = QApplication([])

from island_game import GameWorld, WALKABLE

w = GameWorld()

# Грот Спут — единственная пещера, где стоит отряд "spurt"
cave = next(c for c in w.caves if "spurt" in c)
entry_row, entry_col = next(iter(cave["cells"]))
assert w.enter_cave(entry_row, entry_col) is True
assert w.in_cave, "should be in cave"

spurt = next(p for p in w.pirates if p.get("is_spurt"))
minion = next(p for p in w.pirates if p.get("is_minion"))

# Спут стоит на ходимой клетке пола (иначе его нельзя бы было достать)
assert w.world[spurt["row"]][spurt["col"]] in WALKABLE, \
    "spurt must stand on walkable cave floor"

# Ставим человечка вплотную слева от Спут и смотрим вправо
w.player_row, w.player_col = spurt["row"], spurt["col"] - 1
w.facing = (0, 1)

# 1) Шаг навстречу боссу = удар (как на острове), игрок не заходит на его клетку
spurt_hp = spurt["health"]
moved = w.try_move(0, 1)
assert moved is True, "walk toward spurt should be handled"
assert spurt["health"] < spurt_hp, \
    f"spurt should take damage: {spurt_hp} -> {spurt['health']}"
assert (w.player_row, w.player_col) == (spurt["row"], spurt["col"] - 1), \
    "player must not step onto the spurt cell"

# 2) Шаг навстречу слуге тоже бьёт
#    (в headless-режиме нет event loop, чтобы таймер сбросил кулдаун —
#     снимаем его вручную, как это делает игра через QTimer)
w.ready_to_attack()
w.player_row, w.player_col = minion["row"], minion["col"] - 1
minion_hp = minion["health"]
assert w.try_move(0, 1) is True
assert minion["health"] < minion_hp, \
    f"minion should take damage: {minion_hp} -> {minion['health']}"

# 3) Space в сторону босса тоже бьёт (проверка без прохода сквозь)
w.ready_to_attack()
w.player_row, w.player_col = spurt["row"], spurt["col"] - 1
w.facing = (0, 1)
hp = spurt["health"]
assert w.attack(0, 1) is True
assert spurt["health"] <= hp, "space attack should hit the spurt"

# 4) Регрессия: шаг на пустую ходимую клетку грота всё ещё двигает игрока
#    (не упирается в проверку пирата)
empty = None
for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    r, c = w.player_row + dr, w.player_col + dc
    if not (0 <= r < len(w.world) and 0 <= c < len(w.world[0])):
        continue
    tile = w.world[r][c]
    if tile in WALKABLE and w.pirate_at(r, c) is None:
        empty = (dr, dc, r, c)
        break
if empty is not None:
    dr, dc, r, c = empty
    before = (w.player_row, w.player_col)
    assert w.try_move(dr, dc) is True
    assert (w.player_row, w.player_col) == (r, c), "should step onto empty cave tile"
    assert before != (r, c), "test must pick a different tile"

print("ALL_CAVE_ATTACK_TESTS_OK")
app.quit()
sys.exit(0)
