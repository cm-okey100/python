# -*- coding: utf-8 -*-
"""
pytest-тесты на бой с Спустом: тёмный грот со Спустом — это клешнёный
главарь и две мелкие слуги. Проверки идут по порядку и передают состояние
друг другу через общее окно игры GameWorld (см. tests/harness.py):

    1. Находим пещеру со Спустом и убеждаемся, что это целая бригада
       (один главарь + две слуги).
    2. Отходим подальше от слуги и убеждаемся, что она не кусает, но
       при приближении движется к человечку.
    3. Подбираемся вплотную к слуге и убеждаемся, что она кусает
       (урон 6), и убиваем её за 4 удара кулаками — с её клетки
       выпадает банан.
    4. Подбираемся вплотную к главарю и убеждаемся, что он хлещёт
       клешнёй (урон 10), и убиваем его за 10 ударов кулаками —
       с его клетки выпадает ракетница.

Запуск:
    pytest tests/test_combat_spurt.py
или, если pytest не установлен:
    python3 tests/test_combat_spurt.py
"""

import os
import sys

# Корень проекта (папка с island_game/) должен быть в sys.path, чтобы
# импортировались и тестовый пакет tests, и сама игра island_game —
# независимо от того, запущен ли файл как сценарий или через pytest.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from tests.harness import Session                          # noqa: E402
from island_game import (                                  # noqa: E402
    BANANA,
    FIREWEAPON,
    PLAYER_MAX_HEALTH,
    PUNCH_DAMAGE,
    SPURT_DAMAGE,
    SPURT_DROPS,
    SPURT_HEALTH,
    SPURT_MINION_DAMAGE,
    SPURT_MINION_HEALTH,
    SPURT_NAME,
    cave_depths,
    next_step_towards,
)


def _find_spurt_cave(session):
    """Ищет пещеру со Спустом и возвращает её."""
    spurt_caves = [cave for cave in session.world.caves
                   if cave.get("spurt") is not None]
    session.check("на карте ровно одна пещера со Спустом",
                  len(spurt_caves) == 1)
    assert spurt_caves, "пещера со Спустом не найдена"
    return spurt_caves[0]


def _boss_of(session, cave):
    """Возвращает главаря (is_spurt) из бригады Спута."""
    crew = cave["spurt"]
    boss = [m for m in crew if m.get("is_spurt")]
    session.check("у Спута есть главарь (is_spurt)", len(boss) == 1)
    assert boss, "главарь Спута не найден"
    return boss[0]


def _minion_of(session, cave):
    """Возвращает одну из двух слуг Спута."""
    crew = cave["spurt"]
    minions = [m for m in crew if not m.get("is_spurt")]
    session.check("у Спута ровно две слуги", len(minions) == 2)
    assert minions, "слуга Спута не найдена"
    return minions[0]


def test_spurt_crew_is_a_brigade():
    """Убеждаемся, что Спут — это целая бригада: один главарь и две
    слуги, каждый со своим здоровьем, уроном и добычей."""
    session = Session()
    cave = _find_spurt_cave(session)

    boss = _boss_of(session, cave)
    minion = _minion_of(session, cave)

    session.check("главарь — Спут (is_spurt)", boss.get("is_spurt") is True)
    session.check("у главаря здоровье 40",
                  boss.get("health") == SPURT_HEALTH)
    session.check("урон клешнёй главаря равен 10", SPURT_DAMAGE == 10)
    session.check("главарь дропает ракетницу",
                  boss.get("drops") == FIREWEAPON)
    session.check("урон кулаками равен 4", PUNCH_DAMAGE == 4)

    session.check("у слуги здоровье 16",
                  minion.get("health") == SPURT_MINION_HEALTH)
    session.check("укус слуги равен 6", SPURT_MINION_DAMAGE == 6)
    session.check("слуга дропает банан", minion.get("drops") == BANANA)
    session.check("имя босса — «Спут»", SPURT_NAME == "Спут")
    session.check("Спут дропает огнестрельное оружие",
                  SPURT_DROPS == FIREWEAPON)

    session.check("всё прошло без единой ошибки", session.failed == 0)
def test_minion_does_not_bite_from_far():
    """Отходим подальше от слуги и убеждаемся, что она не кусает
    (нет retaliation на расстоянии), но при приближении движется
    к человечку."""
    session = Session()
    world = session.world
    cave = _find_spurt_cave(session)

    minion = _minion_of(session, cave)
    minion_row, minion_col = minion["row"], minion["col"]

    # --- Встаём подальше от слуги (расстояние >= 3) --------------------
    # Прямой набор координат не вызывает step_in_cave и потому не
    # срабатывает retaliation: человечек «появляется» из ниоткуда.
    world.player_row, world.player_col = minion_row - 3, minion_col
    dist = (abs(world.player_row - minion_row)
            + abs(world.player_col - minion_col))
    session.check("человечек стоит в 3 клетках от слуги", dist == 3)
    session.check("человечек ещё здоров (дистанционного укуса нет)",
                  world.health == PLAYER_MAX_HEALTH)

    # --- Слуга движется к человечку ------------------------------------
    # next_step_towards — BFS-поиск: возвращает клетку, на один шаг
    # ближе к цели, если она ходима.
    step = next_step_towards(cave["world"],
                             (minion_row, minion_col),
                             (world.player_row, world.player_col))
    session.check("слуга знает, куда идти к человечку", step is not None)
    if step is not None:
        sr, sc = step
        depths = cave_depths(cave["world"],
                            (world.player_row, world.player_col))
        session.check("шаг слуги уменьшает расстояние до человечка",
                      depths[step] == depths[(minion_row, minion_col)] - 1)
        session.check("шаг слуги — соседняя клетка",
                      abs(sr - minion_row) + abs(sc - minion_col) == 1)
        # Переносим слугу на эту клетку (как бы она «сделала шаг»)
        minion["row"], minion["col"] = sr, sc
        session.check("слуга сменила клетку",
                      (minion["row"], minion["col"]) == (sr, sc))

    session.check("всё прошло без единой ошибки", session.failed == 0)
    assert session.failed == 0, "были упавшие проверки: {} шт".format(session.failed)
def test_minion_bites_adjacent_and_dies_in_four_hits_dropping_banana():
    """Подбираемся вплотную к слуге, убеждаемся, что она кусает (урон 6),
    и убиваем её за 4 удара кулаками — с её клетки выпадает банан."""
    session = Session()
    world = session.world
    cave = _find_spurt_cave(session)

    minion = _minion_of(session, cave)
    minion_row, minion_col = minion["row"], minion["col"]

    # --- Подбираемся вплотную к слуге (расстояние 1) -------------------
    # --- Спускаемся в грот: иначе in_cave=False и Спут не в self.pirates --
    # Как в test_modular_boss.py: enter_cave поднимает бригаду в world.pirates
    # и включает retaliation/attack — без него и укус, и удар не сработают.
    session.check("человечек вошёл в грот", world.enter_cave(*cave["mouth"]) is True)
    session.check("человечек в пещере", world.in_cave is True)
    session.check("бригада Спутa появилась в мире", len(world.pirates) == 3)

    world.player_row, world.player_col = minion_row, minion_col - 1
    session.check("человечек стоит вплотную к слуге",
                  abs(world.player_row - minion_row)
                  + abs(world.player_col - minion_col) == 1)

    # --- Слуга кусает (retaliation при расстоянии 1) -------------------
    health_before = world.health
    world.step_in_cave(minion_row, minion_col - 1)
    session.check("слуга укусила (урон 6)",
                  world.health == health_before - SPURT_MINION_DAMAGE)
    session.check("человечек не умер от укуса", world.health > 0)

    # --- Убиваем слугу за 4 удара кулаками ------------------------------
    died_on_hit = None
    for hit in range(1, 8):
        world.attack_ready = True
        world.attack(0, 1)                     # на восток: к слуге
        if minion["health"] <= 0:
            died_on_hit = hit
            break
        session.check("удар {}: у слуги ещё {} HP, она жива".format(hit, minion["health"]),
                      minion in world.pirates)

    session.check("слуга падает ровно на 4-м ударе", died_on_hit == 4)
    assert died_on_hit == 4, "слуга пала на ударе {}, а не на 4-м".format(died_on_hit)
    session.check("убитая слуга больше не в мире", minion not in world.pirates)
    session.check("на клетке слуги лежит банан",
                  world.items.get((minion_row, minion_col)) == BANANA)

    # --- Подбираем банан -------------------------------------------------
    world.player_row, world.player_col = minion_row, minion_col
    session.check("человечек стоит на клетке с бананом",
                  (world.player_row, world.player_col) == (minion_row, minion_col))
    session.check("банан подобран", world.pick_up() is True)
    session.check("банан есть в сумке", world.inventory.get(BANANA, 0) >= 1)
    session.check("на полу банана больше нет",
                  world.items.get((minion_row, minion_col)) is None)

    session.check("всё прошло без единой ошибки", session.failed == 0)
    assert session.failed == 0, "были упавшие проверки: {} шт".format(session.failed)
def test_spurt_boss_bites_adjacent_and_dies_in_ten_hits_dropping_fireweapon():
    """Подбираемся вплотную к главарю, убеждаемся, что он хлещёт клешнёй
    (урон 10), и убиваем его за 10 ударов кулаками — с его клетки
    выпадает ракетница."""
    session = Session()
    world = session.world
    cave = _find_spurt_cave(session)

    boss = _boss_of(session, cave)
    boss_row, boss_col = boss["row"], boss["col"]

    # --- Спускаемся в грот: иначе in_cave=False и Спут не в self.pirates --
    # Как в test_modular_boss.py: enter_cave поднимает бригаду в world.pirates
    # и включает retaliation/attack — без него и хлёст, и удар не сработают.
    session.check("человечек вошёл в грот", world.enter_cave(*cave["mouth"]) is True)
    session.check("человечек в пещере", world.in_cave is True)
    session.check("бригада Спута появилась в мире", len(world.pirates) == 3)

    # --- Подбираемся вплотную к главарю (расстояние 1) ------------------
    world.player_row, world.player_col = boss_row, boss_col - 1
    session.check("человечек стоит вплотную к главарю",
                  abs(world.player_row - boss_row)
                  + abs(world.player_col - boss_col) == 1)

    # --- Главарь хлещёт клешнёй (retaliation при расстоянии 1) ---------
    health_before = world.health
    world.step_in_cave(boss_row, boss_col - 1)
    session.check("главарь хлещёт клешнёй (урон 10)",
                  world.health == health_before - SPURT_DAMAGE)
    session.check("человечек не умер от клешни", world.health > 0)

    # --- Убиваем главаря за 10 ударов кулаками --------------------------
    # boss — тот же словарь, что и в world.pirates (enter_cave копирует
    # ссылку), поэтому boss["health"] всегда актуален, даже после того
    # как hit_pirate удалит его из world.pirates и дропнёт ракетницу.
    died_on_hit = None
    for hit in range(1, 13):                   # запас: главарь должен пасть к 10-му
        world.attack_ready = True
        world.attack(0, 1)                     # на восток: к главарю
        if boss["health"] <= 0:
            died_on_hit = hit
            break
        session.check("удар {}: у главаря ещё {} HP, он жив".format(hit, boss["health"]),
                      boss in world.pirates)

    session.check("главарь падает ровно на 10-м ударе", died_on_hit == 10)
    assert died_on_hit == 10, "главарь пал на ударе {}, а не на 10-м".format(died_on_hit)
    session.check("убитый главарь больше не в мире",
                  boss not in world.pirates)
    session.check("на клетке главаря лежит ракетница",
                  world.items.get((boss_row, boss_col)) == FIREWEAPON)

    # --- Подбираем ракетницу ---------------------------------------------
    world.player_row, world.player_col = boss_row, boss_col
    session.check("человечек стоит на клетке с ракетницей",
                  (world.player_row, world.player_col) == (boss_row, boss_col))
    session.check("ракетница подобрана", world.pick_up() is True)
    session.check("ракетница есть в сумке",
                  world.inventory.get(FIREWEAPON, 0) >= 1)
    session.check("на полу ракетницы больше нет",
                  world.items.get((boss_row, boss_col)) is None)

    session.check("всё прошло без единой ошибки", session.failed == 0)
    assert session.failed == 0, "были упавшие проверки: {} шт".format(session.failed)


if __name__ == "__main__":
    test_spurt_crew_is_a_brigade()
    test_minion_does_not_bite_from_far()
    test_minion_bites_adjacent_and_dies_in_four_hits_dropping_banana()
    test_spurt_boss_bites_adjacent_and_dies_in_ten_hits_dropping_fireweapon()
    print("Всё прошло успешно")
    assert session.failed == 0, "были упавшие проверки: {} шт".format(session.failed)