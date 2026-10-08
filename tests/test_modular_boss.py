# -*- coding: utf-8 -*-
"""
pytest-тест на модуль «босс пещеры»: Корешок падает ровно за 8 ударов
кулаками (урон 4 при здоровье 30), а с его клетки выпадает сабля (SABER),
которую человечек подбирает.

Как и вся остальная проверка карты, тест работает без окна (Qt-платформа
offscreen) и гоняет настоящую игру GameWorld напрямую — никаких заглушек.

Запуск:
    pytest tests/test_modular_boss.py
или, если pytest не установлен:
    python3 tests/test_modular_boss.py
"""

import os
import sys

# Корень проекта (папка с island_game/) должен быть в sys.path, чтобы
# импортировались и тестовый пакет tests, и сама игра island_game —
# независимо от того, запущен ли файл как сценарий или через pytest.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from tests.harness import Session                        # noqa: E402
from island_game import (                                # noqa: E402
    PUNCH_DAMAGE,
    PLAYER_MAX_HEALTH,
    SABER,
    SPROUT_BOSS_HEALTH,
)


def test_boss_dies_in_eight_hits_and_drops_saber():
    """Бьём Корешка кулаками и убеждаемся, что он падает ровно на 8-м
    ударе, а вместо него на клетку выпадает сабля, которую мы подбираем."""
    session = Session()
    world = session.world

    # --- Находим пещеру с боссом и убеждаемся, что это Корешок ---------
    boss_caves = [cave for cave in world.caves if cave.get("boss") is not None]
    session.check("на карте ровно одна пещера с боссом", len(boss_caves) == 1)
    assert boss_caves, "пещера с боссом (Корешком) не найдена"

    boss_cave = boss_caves[0]
    boss = boss_cave["boss"]
    session.check("босс — Корешок (is_boss)", boss.get("is_boss") is True)
    session.check("у Корешка здоровье 30", boss.get("health") == SPROUT_BOSS_HEALTH)
    session.check("Корешок дропает саблю", boss.get("drops") == SABER)
    session.check("урон кулаками равен 4", PUNCH_DAMAGE == 4)

    boss_row, boss_col = boss["row"], boss["col"]
    session.check("Корешок стоит на (11, 12)", (boss_row, boss_col) == (11, 12))

    # --- Входим в грот --------------------------------------------------
    session.check("человечек вошёл в грот", world.enter_cave(*boss_cave["mouth"]) is True)
    session.check("человечек в пещере", world.in_cave is True)
    session.check("босс появился в мире", len(world.pirates) == 1)
    session.check("человечек ещё здоров (пассивных ударов нет)",
                  world.health == PLAYER_MAX_HEALTH)

    # --- Встаём вплотную к боссу БЕЗ хода (чтобы не словить хлёст) ------
    # Прямое назначение координат не вызывает step_in_cave и потому
    # не срабатывает cave_boss_strike: человечек подходит «сверху»,
    # и весь последующий урон наносим только мы.
    world.player_row, world.player_col = boss_row, boss_col - 1
    session.check("человечек стоит вплотную к боссу",
                  abs(world.player_row - boss_row) + abs(world.player_col - boss_col) == 1)
    session.check("человечек всё ещё здоров", world.health == PLAYER_MAX_HEALTH)

    # --- Бьём кулаками и считаем, на каком ударе босс пал ---------------
    # boss — тот же словарь, что и world.pirates[0] (enter_cave копирует
    # ссылку), поэтому boss["health"] всегда актуален, даже после того
    # как hit_boss удалит его из world.pirates и дропнёт саблю.
    died_on_hit = None
    for hit in range(1, 13):                      # запас: босс должен пасть к 8-му
        world.attack_ready = True                 # разблокируем кулак перед ударом
        world.attack(0, 1)                        # на восток: из (11, 11) в (11, 12)
        if boss["health"] <= 0:
            died_on_hit = hit
            break
        session.check("удар {}: у Корешка ещё {} HP, он жив".format(hit, boss["health"]),
                      boss in world.pirates)

    session.check("Корешок падает ровно на 8-м ударе", died_on_hit == 8)
    assert died_on_hit == 8, "босс пал на ударе {}, а не на 8-м".format(died_on_hit)
    session.check("убитый босс больше не в мире", len(world.pirates) == 0)
    session.check("на клетке босса лежит сабля",
                  world.items.get((boss_row, boss_col)) == SABER)

    # --- Подбираем саблю -------------------------------------------------
    world.player_row, world.player_col = boss_row, boss_col
    session.check("человечек стоит на клетке с саблей",
                  (world.player_row, world.player_col) == (boss_row, boss_col))
    session.check("сабля подобрана", world.pick_up() is True)
    session.check("сабля есть в сумке", world.inventory.get(SABER, 0) == 1)
    session.check("на полу сабли больше нет",
                  world.items.get((boss_row, boss_col)) is None)
    session.check("человечек до конца не пострадал", world.health == PLAYER_MAX_HEALTH)

    # --- Итог ------------------------------------------------------------
    session.check("всё прошло без единой ошибки", session.failed == 0)
    assert session.failed == 0, "были упавшие проверки: {} шт".format(session.failed)


if __name__ == "__main__":
    test_boss_dies_in_eight_hits_and_drops_saber()
    print("Всё прошло успешно")
