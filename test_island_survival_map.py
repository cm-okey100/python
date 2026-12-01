# -*- coding: utf-8 -*-
"""
Проверка «карты архипелага»: рубка деревьев, костёр, плот-лодка,
рыбалка, готовка еды прямо на карте, сумка с предметами, хотбар,
пещеры как отдельные локации с кладом, автогенерация островов и
пещер и рост карты (чем дальше заходит человечек, тем больше мир).

Тест идёт без графического окна (Qt-платформа offscreen), поэтому его
можно запускать в обычном терминале без дисплея. Он проверяет не только
логику боя, построек и кухни, но и отрисовку: карта рисуется в картинку
в памяти.

Сам тест разбит на разделы — по модулю на каждый блок проверок:

    tests/harness.py       — общая сцена: окно, счётчики, нажатия, отрисовка
    tests/part_start.py    — разделы 1-2: старт, карта-архипелаг, пираты и пещеры
    tests/part_combat.py   — разделы 3-9: бой, оружие, проигрыш и рестарт
    tests/part_draw_map.py — раздел 10: отрисовка карты, камеры и пещер
    tests/part_build.py    — разделы 11-15: рубка, плот-лодка, костёр и победа
    tests/part_food.py     — разделы 16-20: рыба, готовка и еда
    tests/part_bag.py      — разделы 21-22: сумка с предметами
    tests/part_hotbar.py   — разделы 23-24: панель быстрого доступа (хотбар)
    tests/part_journey.py  — раздел 25: сквозное прохождение всей игры
    tests/part_cave.py     — раздел 26: пещеры — отдельные локации с кладом
    tests/part_grow.py     — раздел 27: генератор островов и пещер, рост карты
    tests/part_craft.py    — раздел 28: мастерская — добыча камня и крафт оружия

Запуск:
    python3 test_island_survival_map.py

Каждая проверка печатает «OK» или «FAIL», а в конце выводится итог.
Если что-то сломалось, тест заканчивается с кодом 1.
"""

import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tests import (part_automatic, part_bag, part_boss, part_browser,
                   part_build, part_cave, part_combat, part_craft,
                   part_draw_map, part_flare, part_food, part_freefire,
                   part_grow, part_hotbar, part_journey, part_map,
                   part_menu, part_save, part_smelt, part_start,
                   part_village)
from tests.harness import Session

# Разделы идут строго по порядку: они передают состояние друг другу.
SECTIONS = (
    part_start,      # 1-2: старт, карта-архипелаг, пираты и пещеры
    part_combat,     # 3-9: бой, оружие, проигрыш и рестарт
    part_draw_map,   # 10: отрисовка карты, камеры и грота
    part_build,      # 11-15: рубка, плот-лодка, костёр и победа
    part_food,       # 16-20: рыба, готовка и еда
    part_bag,        # 21-22: сумка с предметами
    part_hotbar,     # 23-24: панель быстрого доступа как в Minecraft
    part_journey,    # 25: сквозное прохождение — дальний остров и костёр
    part_cave,       # 26: пещеры — отдельные локации с кладом
    part_grow,       # 27: автогенерация островов и пещер и рост карты
    part_craft,      # 28: мастерская — добыча камня и крафт оружия (K)
    part_flare,      # 29: сигнальный факел — победа и иконка (FLARE)
    part_automatic,  # 30: автомат на основе ракетницы — очередь и крафт
    part_menu,       # 31: главное меню — переход в игру и возврат из неё
    part_freefire,   # 32: свободная стрельба — пули бьют деревья и скалы
    part_smelt,      # 33: руда, печь и железо — добыча и переплавка
    part_map,        # 34: карта — крафт и развёртывание окрестностей
    part_save,       # 35: сохранения — F5 пишет игру, F9 возвращает
    part_village,    # 36: деревня жителей — хижины и торговля (T)
    part_boss,       # 37: пещера Стража — босс 1000 HP и ракетница
    part_browser,    # 38: браузерное ядро — игра без Qt (Pyodide)
)


def main():
    """Прогоняет все разделы теста на одной общей сцене."""
    session = Session()

    for section in SECTIONS:
        try:
            section.run(session)
        except Exception:
            # Раздел упал с ошибкой: показываем её как провал проверки,
            # чтобы тест не заканчивался молча и шёл дальше
            session.failed += 1
            print(f"  FAIL раздел {section.__name__} упал с ошибкой:\n"
                  f"{traceback.format_exc()}")

    return session.report()


if __name__ == "__main__":
    sys.exit(main())
