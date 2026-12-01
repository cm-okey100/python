# -*- coding: utf-8 -*-
"""
Пещеры как отдельные локации: вход в грот, перенос человечка, клад
и выход обратно на остров.

Пещера на карте мира выглядит как тёмный грот в скалах (клетки CAVE).
Шагнув туда, человечек переносится в отдельную локацию: вместо карты
мира рисуется маленькая карта самой пещеры, по которой он и ходит за
кладом. У домашних пещер она нарисована вручную (схема CAVE_PLAN),
а у пещер сгенерированных островов её выкапывает генератор
(см. island_game/generator.py). Пока человечек в гроте, мир «замирает»:
карта, предметы, деревья и пираты откладываются и ждут возвращения,
и карта в это время не растёт. Шаг на клетку с лестницей (CAVE_EXIT)
возвращает человечка на остров — туда же, где он спускался в пещеру.
"""

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403


class CaveMixin:
    """Вход в пещеру, блуждание по гроту и выход обратно на остров."""

    @property
    def in_cave(self):
        """Правда ли человечек в пещере: пещера — это отдельная локация."""
        return self.cave is not None

    # -----------------------------------------------------------------
    # Переход между локациями: архипелаг и пещера
    # -----------------------------------------------------------------
    def enter_cave(self, row, col):
        """
        Переносит человечка с острова в пещеру — отдельную локацию.

        На карте архипелага пещера — это тёмные клетки CAVE (вход в грот).
        Шагнув туда, человечек оказывается внутри самой пещеры: рисуется
        её маленькая карта, где спрятан клад. Пираты в грот не спускаются,
        плот остаётся у берега, а деревья и предметы архипелага ждут
        человечка на месте.
        """
        if self.game_over or self.in_cave:
            return False

        cave = cave_at(self.caves, row, col)
        if cave is None:
            return False

        # Архипелаг откладывается целиком: и карта (на ней видны
        # срубленные деревья и плот), и предметы, и деревья, и пираты
        self.island_state = {
            "world": self.world,
            "items": self.items,
            "trees": self.trees,
            "rocks": self.rocks,
            "ores": self.ores,
            "pirates": self.pirates,
            "row": row,
            "col": col,
        }

        self.cave = cave
        self.world = cave["world"]
        self.items = cave["items"]
        self.trees = {}             # в гроте деревьев нет
        self.rocks = {}             # и скал тоже — камни берут на острове
        self.ores = cave.get("ores", {})   # а рудные жилы здесь есть
        # Пираты в грот не спускаются, но в пещере может таиться
        # статичный босс (Корешок) — он стоит на месте и хлещёт по лицу
        boss = cave.get("boss")
        boss_alive = boss is not None and boss.get("health", 0) > 0
        spurt_crew = cave.get("spurt")
        spurt_alive = ([member for member in spurt_crew
                        if member.get("health", 0) > 0]
                       if spurt_crew else [])
        if boss_alive:
            self.pirates = [boss]
        else:
            self.pirates = spurt_alive
        self.on_raft = False        # плот остаётся у берега

        self.player_row, self.player_col = cave["entry"]
        self.steps += 1
        self.stop_walking()         # перед спуском человечек останавливается

        if boss_alive:
            name = boss.get("name", SPROUT_BOSS_NAME)
            reward = boss.get("drops", BANANA)
            self.set_message(f"Человечек шагнул в тёмный грот — и увидел "
                             f"в глубине {name}: босса, который стоит "
                             f"на месте и хлещет по лицу. Побейте его — "
                             f"он отдаст {reward}!")
        else:
            if spurt_alive:
                self.set_message("Человечек шагнул в тёмный грот — и там уже "
                                 "шуршал Спут с двумя слугами. Кальмар шипит "
                                 "ближним и кусает с расстояния, а слуги "
                                 "тянутся к лицу. Побейте их — Спут отдаст "
                                 "огнестрел!")
            else:
                self.set_message("Человечек шагнул в тёмный грот — и оказался "
                                 "в пещере (отдельная локация). Здесь темно: "
                                 "видно только вокруг факела, а клад лежит "
                                 "в глубине. Выход — клетка с лестницей.")
        self.pick_up()
        self.update()
        return True

    def leave_cave(self):
        """
        Выводит человечка из пещеры обратно на остров, к тому же входу.

        Клетка с лестницей (CAVE_EXIT) — это выход из грота: шагнув на неё,
        человечек снова оказывается на карте архипелага и продолжает
        свой путь по острову.
        """
        if not self.in_cave:
            return False

        state = self.island_state
        self.world = state["world"]
        self.items = state["items"]
        self.trees = state["trees"]
        self.rocks = state["rocks"]
        self.ores = state["ores"]
        self.pirates = state["pirates"]
        self.player_row, self.player_col = state["row"], state["col"]

        self.island_state = None
        self.cave = None
        self.steps += 1
        self.stop_walking()         # на выходе человечек тоже останавливается

        self.set_message("Человечек выбрался из пещеры на свет — снова "
                         "карта архипелага. Можно идти дальше.")
        self.pick_up()
        self.update()
        return True

    def step_in_cave(self, row, col):
        """
        Делает шаг по гроту: пещера — отдельная локация со своей картой.

        По полу грота человечек ходит как обычно, а находка на новой клетке
        (оружие из клада или банан) сразу попадает в сумку.
        """
        self.player_row = row
        self.player_col = col
        self.steps += 1

        self.pick_up()
        self.cave_boss_strike()     # если рядом Корешок — он хлещёт по лицу
        self.spurt_retaliation()   # если рядом Спут или слуга — кусают
        self.update()
        return True

    # ------------------------------------------------------------------
    # Свет факела в гроте
    # ------------------------------------------------------------------
    def cave_light_radius(self):
        """
        Насколько светло вокруг человечка в гроте, в клетках.

        Без факела это CAVE_LIGHT_RADIUS, а крафтовый факел из мастерской
        светит дальше — на TORCH_LIGHT_BONUS клеток.
        """
        radius = CAVE_LIGHT_RADIUS
        if self.inventory.get(TORCH, 0) > 0:
            radius += TORCH_LIGHT_BONUS
        return radius

    # ------------------------------------------------------------------
    # Статичный босс грота (Корешок)
    # ------------------------------------------------------------------
    def cave_boss(self):
        """Возвращает живого статичного босса грота (Корешка) или None."""
        if not self.in_cave:
            return None

        boss = self.cave.get("boss")
        if boss is not None and boss.get("health", 0) > 0:
            return boss
        return None

    def cave_boss_strike(self):
        """
        Статичный босс не ходит сам, но хлещёт по лицу, когда человечек
        подходит вплотную. В пещере пираты не двигаются (on_pirate_timer
        здесь спит), поэтому «ход» босса привязан к шагу человечка.
        """
        boss = self.cave_boss()
        if boss is None:
            return

        if manhattan((self.player_row, self.player_col),
                     (boss["row"], boss["col"])) != 1:
            return

        name = boss.get("name", SPROUT_BOSS_NAME)
        damage = boss.get("damage", SPROUT_BOSS_DAMAGE)
        self.hurt_player(damage, f"{name} хлещёт вас по лицу! "
                                 f"−{damage} здоровья.")
        if self.game_over:
            # надпись «пираты одолели» тут не про них — поправим её
            self.message = (f"{name} одолел человечка, хлеща его по лицу! "
                            "Нажмите Esc, чтобы выйти в меню.")
            self.defeat_title = f"{name} одолел человечка!"
            self.update()

    def spurt_retaliation(self):
        """
        Спут и его слуги кусают человечка, если он оказывается рядом
        (расстояние 1). Это «ответный укус»: не требует собственного хода
        Спут, срабатывает на шаге человечка в гроте.
        """
        if not self.in_cave:
            return

        player = (self.player_row, self.player_col)
        hits = 0
        damage = 0

        for member in self.pirates:
            if not (member.get("is_spurt") or member.get("is_minion")):
                continue
            if member.get("health", 1) <= 0:
                continue
            if manhattan((member["row"], member["col"]), player) == 1:
                hits += 1
                damage += self.spurt_member_damage(member)

        if hits == 1:
            self.hurt_player(damage,
                             f"Спут кусает вас клешнёй! −{damage} здоровья.")
        elif hits:
            self.hurt_player(damage,
                             f"{hits} твари Спут шипят на вас! −{damage} здоровья.")

        if self.game_over:
            self.message = (f"{SPURT_NAME} одолел человечка, кусая его клешнёй! "
                            f"Нажмите Esc, чтобы выйти в меню.")
            self.defeat_title = f"{SPURT_NAME} одолел человечка!"
            self.update()

    def stop_walking(self):
        """
        Останавливает шаг, когда человечек переходит в другую локацию.

        Удержанную клавишу нужно отпустить и нажать снова: так человечек
        не проскочит выход из грота насквозь и не войдёт в пещеру
        второй раз сразу же.
        """
        self.move_dx = 0
        self.move_dy = 0
        self.timer.stop()

    # -----------------------------------------------------------------
    # Тексты панели: где человечек и куда идти
    # -----------------------------------------------------------------
    def location_title(self):
        """Название текущей локации для панели: архипелаг или пещера."""
        if self.in_cave:
            return "Пещера: тёмный грот"
        return "Карта архипелага"

    def cave_hint(self):
        """Подсказка по управлению, когда человечек в пещере."""
        return ("В гроте темно: видно только то, что освещает факел. "
                "Лестница — выход на остров, а клад лежит в глубине грота.")

    def cave_key_hint(self):
        """Вторая строка подсказок для панели, когда человечек в пещере."""
        return ("Стрелки — идти по гроту, лестница — выход наружу. "
                "I или E — сумка, Esc — в меню.")
