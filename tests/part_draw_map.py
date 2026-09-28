# -*- coding: utf-8 -*-
"""
Раздел 10. Отрисовка большой карты и камеры.

Проверяем, что карта-архипелаг, предметы, пираты, пещеры (входы в гроты
и сам грот — отдельная локация с факелом и лестницей) и экраны финала
рисуются без ошибок, а камера едет за человечком по карте, которая
шире окна: человечек всегда попадает в видимую часть карты.

Ошибки paintEvent перехватывает общая сцена (tests/harness.py),
поэтому сначала ломаем отрисовку оружия и убеждаемся, что тест
это замечает.

Раздел берёт окно игры и счётчики проверок из общей сцены
(tests/harness.py), поэтому запускается только через неё.
"""

import island_survival_map as game


def tile_brightness(session, pixmap, spot):
    """
    Сумма каналов пикселя в центре клетки карты.

    По ней видно, тёмная клетка или светлая: в пещерах темно, поэтому
    именно так проверяют, что грот нарисован темнее освещённой клетки.
    """
    image = pixmap.toImage()
    origin_col, origin_row = session.world.camera_origin()
    x = (spot[1] - origin_col) * game.TILE_SIZE + game.TILE_SIZE // 2
    y = (spot[0] - origin_row) * game.TILE_SIZE + game.TILE_SIZE // 2
    return sum(image.pixelColor(x, y).getRgb()[:3])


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

    # Пещеры: грот должен рисоваться тёмным — именно туда спускаются
    # за кладом, а рядом с входом видно предметы из грота
    session.paint_errors.clear()
    session.world.reset_game()
    chambers = game.cave_chambers(session.world.world)
    dark_caves = []
    for chamber in chambers:
        free = [tile for tile in sorted(chamber) if tile not in session.world.items]
        if not free:
            continue

        cave = free[0]
        doors = game.neighbor_tiles(session.world.world, *cave)
        session.world.player_row, session.world.player_col = doors[0]
        pixmap = session.render()
        dark_caves.append((cave, tile_brightness(session, pixmap, cave)))

    session.check("каждая пещера нарисована тёмным гротом",
          all(brightness < 220 for _, brightness in dark_caves), dark_caves)
    session.check("карта с пещерами рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    # Пещера — отдельная локация: в гроте темно, но вокруг человечка
    # светит факел, а у лестницы видно свет с острова
    cave = session.world.caves[0]
    session.paint_errors.clear()
    session.world.enter_cave(*cave["mouth"])
    session.check("вход в грот открыл карту самой пещеры",
          session.world.world is cave["world"] and session.world.in_cave is True)

    depths = game.cave_depths(cave["world"], cave["entry"])
    lit_spot = min((spot for spot in depths
                    if depths[spot] == 1 and spot not in cave["items"]),
                   key=lambda spot: spot)
    far_spot = max((spot for spot in depths if spot not in cave["items"]),
                   key=depths.get)

    pixmap = session.render()
    lit = tile_brightness(session, pixmap, lit_spot)
    dark = tile_brightness(session, pixmap, far_spot)
    ladder = tile_brightness(session, pixmap, cave["exit"])

    session.check("вокруг человечка в гроте светло, а в глубине темно",
          lit > dark + 60, (lit, dark))
    session.check("лестницу на выход видно даже из темноты",
          ladder > dark + 60, (ladder, dark))
    session.check("грот рисуется без ошибок",
          not session.paint_errors, session.paint_errors[:1])

    session.world.leave_cave()
    session.check("выход из грота вернул карту архипелага",
          session.world.in_cave is False
          and session.world.world is not cave["world"])

    session.world.reset_game()
