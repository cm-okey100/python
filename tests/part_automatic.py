# -*- coding: utf-8 -*-
"""
Раздел 30. Автомат на основе ракетницы.

Ракетницу, которую человечек отбирает у босса Спута, переделывают
в мастерской: из неё, досок и камней выходит автомат. Он стреляет
очередями (клавиша X): одно нажатие тратит до AUTOMATIC_BURST патронов
и выпускает пулю за пулей, каждая слабее одиночного выстрела
ракетницы. Здесь проверяются рецепт, очередь и её отрисовка.

Раздел работает в отдельном мире (game.GameWorld), чтобы не трогать
общую сцену, которую передают друг другу остальные разделы, — выстрелы
и добыча ракетницы не должны влиять на прохождение.
"""

import island_survival_map as game
from PyQt5.QtGui import QPixmap, QPainter


def _fly_all_bullets(world):
    """Гоняет тики анимации, пока все пули не долетят."""
    ticks = 0
    while world.bullets and ticks < 100:
        world.on_bullet_tick()
        ticks += 1


def _aim_east(world, inventory, pirate_health=100):
    """Ставит сцену выстрела: сумку, проходимый путь и пирата на востоке.

    Клетки между человечком и пиратом делают проходимыми, чтобы линия
    огня не гасла о деревья и скалы, которые генератор ставит сам.
    """
    world.reset_game()
    world.inventory = dict(inventory)
    world.facing = (0, 1)
    row, col = world.player_row, world.player_col
    for k in (1, 2):
        if world.world[row][col + k] not in game.WALKABLE:
            world.world[row][col + k] = game.SAND
    pirate = {"row": row, "col": col + 2, "health": pirate_health,
              "damage": 5}
    world.pirates = [pirate]
    return pirate


def run(session):
    """Проверяет рецепт автомата, очередь и её отрисовку."""
    print("30. Автомат на основе ракетницы")
    world = game.GameWorld()

    # 1) Рецепт: автомат мастерят из ракетницы, досок и камней.
    recipe = next((r for r in game.CRAFT_RECIPES if r["item"] == game.AUTOMATIC),
                  None)
    session.check("в мастерской есть рецепт автомата", recipe is not None)
    session.check("автомат мастерят из ракетницы, досок и камней",
                  recipe is not None
                  and recipe["ingredients"] == {game.FIREWEAPON: 1,
                                                game.PLANKS: 2,
                                                game.STONE: 2})
    session.check("автомат — оружие (полка мастерской «оружие»)",
                  game.craft_group(game.AUTOMATIC) == "оружие")
    session.check("урон автомата выше ракетницы",
                  game.WEAPON_DAMAGE[game.AUTOMATIC]
                  > game.WEAPON_DAMAGE[game.FIREWEAPON])

    # 2) Сборка: материалы списываются, ракетница уходит в переделку.
    world.inventory = {game.FIREWEAPON: 1, game.PLANKS: 2, game.STONE: 2}
    session.check("автомат собирается в мастерской",
                  recipe is not None and world.craft(recipe) is True)
    session.check("ракетница ушла в переделку",
                  game.FIREWEAPON not in world.inventory)
    session.check("автомат лежит в инвентаре",
                  world.inventory.get(game.AUTOMATIC, 0) == 1)

    # 3) Очередь: один выстрел тратит до трёх патронов.
    _aim_east(world, {game.AUTOMATIC: 1, game.PATRON: 3})
    session.check("выстрел из автомата разрешён", world.fire() is True)
    session.check("очередь потратила все три патрона",
                  world.inventory.get(game.PATRON, 0) == 0)
    session.check("вылетело три пули",
                  len(world.bullets) == game.AUTOMATIC_BURST)
    session.check("пули очереди летят одна за другой",
                  [b["delay"] for b in world.bullets]
                  == [i * game.AUTOMATIC_BURST_TICKS
                      for i in range(game.AUTOMATIC_BURST)],
                  [b["delay"] for b in world.bullets])
    session.check("в сообщении — про очередь", "Очередь" in world.message,
                  world.message)
    pirate = world.pirates[0]
    _fly_all_bullets(world)
    session.check("все пули долетели", not world.bullets)
    session.check("каждая пуля очереди бьёт как автомат",
                  pirate["health"] == 100
                  - game.AUTOMATIC_BURST * game.AUTOMATIC_SHOT_DAMAGE,
                  pirate["health"])
    session.check("подпись выстрела — автомат",
                  "автомат" in world.message, world.message)

    # 4) Короткая очередь: патронов меньше, чем пуль в магазине.
    _aim_east(world, {game.AUTOMATIC: 1, game.PATRON: 2})
    session.check("выстрел с двумя патронами разрешён", world.fire() is True)
    session.check("короткая очередь — две пули", len(world.bullets) == 2)
    session.check("оба патрона потрачены",
                  world.inventory.get(game.PATRON, 0) == 0)
    _fly_all_bullets(world)

    # 5) Ракетница без автомата стреляет по-прежнему одиночным выстрелом.
    pirate = _aim_east(world, {game.PATRON: 1})
    session.check("выстрел из ракетницы разрешён", world.fire() is True)
    session.check("одна пуля — один патрон",
                  len(world.bullets) == 1
                  and world.inventory.get(game.PATRON, 0) == 0)
    _fly_all_bullets(world)
    session.check("пуля ракетницы бьёт как раньше",
                  pirate["health"] == 100 - game.PATRON_DAMAGE,
                  pirate["health"])

    # 6) С автоматом и ракетницей в сумке стреляет автомат.
    _aim_east(world, {game.AUTOMATIC: 1, game.FIREWEAPON: 1, game.PATRON: 3})
    session.check("при двух стволах стреляет автомат",
                  world.fire() is True
                  and len(world.bullets) == game.AUTOMATIC_BURST)
    _fly_all_bullets(world)

    # 7) Очередь добивает пирата: лишние пули просто догорают.
    pirate = _aim_east(world, {game.AUTOMATIC: 1, game.PATRON: 3},
                       pirate_health=game.AUTOMATIC_SHOT_DAMAGE)
    session.check("выстрел по слабому пирату разрешён", world.fire() is True)
    _fly_all_bullets(world)
    session.check("пират повержен первой же пулей", world.pirates == [])
    session.check("на месте пирата лежит банан",
                  world.items.get((pirate["row"], pirate["col"]))
                  == game.BANANA)
    session.check("очередь не ждёт возвращения пирата", not world.bullets)

    # 8) Подсказки и иконки рисуются без ошибок.
    session.check("подсказка автомата говорит про очередь",
                  "очеред" in world.item_hint(game.AUTOMATIC),
                  world.item_hint(game.AUTOMATIC))
    session.check("подсказка ракетницы говорит про автомат",
                  "автомат" in world.item_hint(game.FIREWEAPON),
                  world.item_hint(game.FIREWEAPON))

    before_icons = len(session.paint_errors)
    pixmap = QPixmap(48, 48)
    pixmap.fill()
    painter = QPainter(pixmap)
    world.draw_inventory_icon(painter, game.AUTOMATIC, 24, 24, 48)
    world.draw_inventory_icon(painter, game.FIREWEAPON, 24, 24, 48)
    painter.end()
    session.check("иконки стволов рисуются без ошибок",
                  len(session.paint_errors) == before_icons)

    before_final = len(session.paint_errors)
    pixmap = QPixmap(world.size())
    world.render(pixmap)
    session.check("окно с очередью рисуется без ошибок",
                  len(session.paint_errors) == before_final)

    # 9) Дальность: длинный ствол автомата достаёт дальше ракетницы.
    dist = game.FIRE_RANGE + 4      # дальше, чем бьёт ракетница
    world.reset_game()
    world.facing = (0, 1)
    row, col = world.player_row, world.player_col
    for k in range(1, dist + 1):
        if world.world[row][col + k] not in game.WALKABLE:
            world.world[row][col + k] = game.SAND
    pirate = {"row": row, "col": col + dist, "health": 100, "damage": 5}
    world.pirates = [pirate]

    world.inventory = {game.FIREWEAPON: 1, game.PATRON: 1}
    session.check("ракетница стреляет и на дальнюю цель",
                  world.fire() is True)
    _fly_all_bullets(world)
    session.check("пуля ракетницы гаснет раньше цели",
                  pirate["health"] == 100)
    session.check("патрон за дальний выстрел потрачен",
                  world.inventory.get(game.PATRON, 0) == 0)

    world.inventory = {game.AUTOMATIC: 1, game.PATRON: 1}
    session.check("автомат достаёт до дальней цели",
                  world.fire() is True)
    _fly_all_bullets(world)
    session.check("дальняя цель получила урон автомата",
                  pirate["health"] == 100 - game.AUTOMATIC_SHOT_DAMAGE,
                  pirate["health"])
