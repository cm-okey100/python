# -*- coding: utf-8 -*-
"""
Разделы 1-2. Стартовое состояние и патрули пиратов.

Проверяем, что человечек появляется на стартовой клетке
с полным здоровьем, предметы лежат на карте, а пираты
стоят далеко от старта и бродят по острову, пока не
заметили человечка.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def run(session):
    """Прогоняет разделы 1-2: старт игры и патрули пиратов."""

    print("1. Стартовое состояние")
    session.check("человечек на стартовой клетке", session.player == game.find_start(session.world.world))
    session.check("здоровье 100", session.world.health == game.PLAYER_MAX_HEALTH)
    session.check("три пирата", len(session.world.pirates) == 3, session.world.pirates)
    session.check("все пираты далеко от старта",
          all(game.manhattan((p["row"], p["col"]), session.player) >= game.PIRATE_SPAWN_DISTANCE
              for p in session.world.pirates))
    session.check("оружие лежит на карте",
          len([i for i in session.world.items.values() if i in game.WEAPON_DAMAGE])
          == len(game.WEAPON_SPOTS))
    session.check("топор лежит в лагере", session.world.items.get((6, 4)) == game.AXE)
    session.check("на острове хватает деревьев на плот",
          len(session.world.trees) * game.LOGS_PER_TREE >= game.RAFT_LOGS)
    session.check("плот дороже костра", game.RAFT_LOGS > game.SIGNAL_FIRE_LOGS)
    session.check("кулаки дают 4 урона",
          session.world.attack_damage() == game.PUNCH_DAMAGE and session.world.weapon_name() == "кулаки")
    session.check("таймер пиратов запущен", session.world.pirate_timer.isActive())

    print("2. Пираты патрулируют остров")
    game.random.seed(1)
    far_pirate = max(session.world.pirates,
                     key=lambda p: game.manhattan((p["row"], p["col"]), session.player))
    start_position = (far_pirate["row"], far_pirate["col"])
    step = game.patrol_step(session.world.world, start_position, {session.player})
    session.check("патрульный шаг ведёт на проходимую клетку",
          step in game.neighbor_tiles(session.world.world, *start_position), step)
    session.world.pirates = [dict(far_pirate)]
    session.world.on_pirate_timer()
    moved = (session.world.pirates[0]["row"], session.world.pirates[0]["col"])
    session.check("пират вне радиуса обнаружения бродит",
          game.manhattan(moved, start_position) == 1, moved)
