# -*- coding: utf-8 -*-
"""
Раздел 10. Отрисовка карты.

Проверяем, что карта, предметы, пираты и экраны финала
рисуются без ошибок. Ошибки paintEvent перехватывает общая
сцена (tests/harness.py), поэтому сначала ломаем отрисовку
оружия и убеждаемся, что тест это замечает.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def run(session):
    """Прогоняет раздел 10: отрисовка карты."""

    print("10. Отрисовка")

    # Сначала убеждаемся, что ошибки отрисовки вообще ловятся: ломаем отрисовку
    # оружия и проверяем, что тест это замечает.
    saved_draw_weapon = session.world.draw_weapon
    session.world.draw_weapon = None
    session.world.reset_game()
    session.render()
    session.world.draw_weapon = saved_draw_weapon
    session.check("тест замечает ошибки отрисовки", bool(session.paint_errors))

    # Теперь настоящая отрисовка
    session.paint_errors.clear()
    session.world.reset_game()
    session.render()
    session.check("карта с пиратами и оружием рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.world.game_over = True
    session.world.health = 0
    session.paint_errors.clear()
    session.render()
    session.check("экран проигрыша рисуется без ошибок", not session.paint_errors, session.paint_errors[:1])

    # Отрисовка в разных местах карты: видны и оружие, и пираты
    session.world.game_over = False
    session.paint_errors.clear()
    for spot in ((2, 4), (4, 9), (9, 6), (13, 6)):
        session.world.player_row, session.world.player_col = spot
        session.render()
    session.check("отрисовка в разных точках карты без ошибок",
          not session.paint_errors, session.paint_errors[:1])
