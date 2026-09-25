# -*- coding: utf-8 -*-
"""
Раздел 10. Отрисовка большой карты и камеры.

Проверяем, что карта-архипелаг, предметы, пираты и экраны финала
рисуются без ошибок, а камера едет за человечком по карте, которая
шире окна: человечек всегда попадает в видимую часть карты.

Ошибки paintEvent перехватывает общая сцена (tests/harness.py),
поэтому сначала ломаем отрисовку оружия и убеждаемся, что тест
это замечает.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def run(session):
    """Прогоняет раздел 10: отрисовка карты и камеры."""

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

    # Отрисовка во всех углах карты: и на домашнем острове (там оружие
    # и пираты), и на дальних островах, куда доплывают на плоту
    session.world.game_over = False
    session.paint_errors.clear()
    for spot in ((2, 4), (4, 9), (9, 6), (13, 6), (3, 25), (18, 23), (22, 26)):
        session.world.player_row, session.world.player_col = spot
        session.render()
    session.check("отрисовка в разных точках карты без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    # Камера едет за человечком: у края карты и на дальнем острове
    # видно разные куски карты
    session.world.player_row, session.world.player_col = session.player
    near = session.world.camera_origin()
    session.world.player_row, session.world.player_col = (22, 26)
    far = session.world.camera_origin()
    session.check("камера едет за человечком по большой карте", near != far, (near, far))

    session.paint_errors.clear()
    visible = []
    for spot in (session.player, (2, 4), (2, 33), (24, 33), (22, 26), (23, 5), (16, 0)):
        session.world.player_row, session.world.player_col = spot
        origin_col, origin_row = session.world.camera_origin()
        visible.append(0 <= spot[0] - origin_row < game.VIEW_ROWS
                       and 0 <= spot[1] - origin_col < game.VIEW_COLS)
        session.render()
    session.check("человечек всегда попадает в видимую часть карты",
          all(visible), visible)
    session.check("отрисовка по всей большой карте без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.world.reset_game()
