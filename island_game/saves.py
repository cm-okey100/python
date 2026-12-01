# -*- coding: utf-8 -*-
"""
Сохранения: игра пишется в файл и возвращается обратно.

Сохранение — это JSON: зерно мира, карта клетка в клетку (вместе с
ростом и планами чанков), пещеры с их картами и добычей, пираты,
сумка, здоровье и счётчики. По F5 игра пишется в saves/savegame.json,
по F9 загружается обратно — даже после проигрыша. В пещере сохраняться
и загружаться нельзя: сначала выйдите на остров.

Котелок и печь не досохраняются: загрузка возвращает игру без
недоваренного блюда и недоплавленного слитка.
"""

import json
import os

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403

SAVE_VERSION = 1
SAVE_DIR = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "saves")
SAVE_PATH = os.path.join(SAVE_DIR, "savegame.json")


def _spot_key(spot):
    """Клетку в строку-ключ: (5, 12) -> "5,12"."""
    return f"{spot[0]},{spot[1]}"


def _spots_dict(spots):
    """{(строка, столбец): значение} -> {"строка,столбец": значение}."""
    return {_spot_key(spot): value for spot, value in spots.items()}


def _restore_spots(data):
    """Строковые ключи обратно в кортежи клеток."""
    return {tuple(int(x) for x in key.split(",")): value
            for key, value in data.items()}


class SaveMixin:
    """Сохранение и загрузка игры (клавиши F5 и F9)."""

    def save_game(self):
        """
        Сохраняет игру в файл (клавиша F5).

        Пишет всё, что делает партию уникальной: карту с вырубленными
        деревьями и поставленными печами, пещеры с выбитой рудой,
        пиратов, сумку, здоровье и счётчики. В пещере сохраниться
        нельзя — сначала выход на остров.
        """
        if self.game_over:
            self.set_message("Партия окончена — сохранять нечего. "
                             "Esc — выйти в меню.")
            return False

        if self.in_cave:
            self.set_message("В пещере сохраниться нельзя: выйдите "
                             "на остров — и тогда F5.")
            return False

        data = self.capture_save()

        os.makedirs(SAVE_DIR, exist_ok=True)
        with open(SAVE_PATH, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)

        self.set_message("Игра сохранена. F9 — загрузить, "
                         "Esc — выйти в меню.")
        return True

    def capture_save(self):
        """
        Собирает сохранение в словарь: зерно, карта клетка в клетку,
        пещеры, пираты, сумка, здоровье, сытость и счётчики.

        Из этого словаря сохранение пишется в файл на компьютере и в
        localStorage в браузере (см. browser_core.BrowserGame).
        """
        return {
            "version": SAVE_VERSION,
            "seed": self.seed,
            "player_row": self.player_row,
            "player_col": self.player_col,
            "facing": list(self.facing),
            "health": self.health,
            "hunger": self.hunger,
            "inventory": dict(self.inventory),
            "steps": self.steps,
            "defeated": self.defeated,
            "wood_collected": self.wood_collected,
            "stone_collected": self.stone_collected,
            "cooked": self.cooked,
            "meals": self.meals,
            "fish_caught": self.fish_caught,
            "crafted": self.crafted,
            "raft_spot": list(self.raft_spot) if self.raft_spot else None,
            "on_raft": self.on_raft,
            "growth_count": self.growth_count,
            "world": self._capture_world(),
            "items": _spots_dict(self.items),
            "trees": _spots_dict(self.trees),
            "rocks": _spots_dict(self.rocks),
            "pirates": [dict(pirate) for pirate in self.pirates],
            "villagers": [dict(villager) for villager in self.villagers],
            "caves": [self._capture_cave(cave) for cave in self.caves],
        }

    def _capture_world(self):
        """Карта мира клетка в клетку: сдвиги, планы чанков, клетки."""
        return {
            "row0": self.world.row0,
            "rows": [{"col0": row.col0, "tiles": list(row)}
                     for row in self.world],
            "plans": {_spot_key(chunk): plan
                      for chunk, plan in self.world.plans.items()},
        }

    def _capture_cave(self, cave):
        """Пещера: её карта целиком, добыча и выбитые жилы."""
        cave_data = {
            "mouth": list(cave["mouth"]),
            "tiles": [list(row) for row in cave["world"]],
            "items": _spots_dict(cave["items"]),
            "ores": _spots_dict(cave["ores"]),
        }
        if cave.get("boss"):
            cave_data["boss"] = dict(cave["boss"])
        if cave.get("spurt"):
            cave_data["spurt"] = [dict(member) for member in cave["spurt"]]
        return cave_data

    def load_game(self):
        """
        Загружает игру из файла (клавиша F9).

        Карта восстанавливается клетка в клетку (поэтому рост мира
        сохраняется), пещеры собираются заново по карте и поверх них
        раскладывается сохранённое: выбитая руда, забранный клад,
        побеждённые боссы. Работает и после проигрыша — загрузка
        возвращает человечка к сохранённому моменту.
        """
        if not os.path.exists(SAVE_PATH):
            self.set_message("Сохранения нет: сыграйте партию "
                             "и нажмите P.")
            return False

        with open(SAVE_PATH, encoding="utf-8") as fh:
            data = json.load(fh)

        return self.restore_save(data)

    def restore_save(self, data):
        """
        Восстанавливает игру из словаря сохранения.

        Карта восстанавливается клетка в клетку (поэтому рост мира
        сохраняется), пещеры собираются заново по карте и поверх них
        раскладывается сохранённое: выбитая руда, забранный клад,
        побеждённые боссы. Работает и после проигрыша — загрузка
        возвращает человечка к сохранённому моменту.
        """
        if self.in_cave:
            self.set_message("В пещере загрузиться нельзя: выйдите "
                             "на остров — и тогда F9.")
            return False

        if data.get("version") != SAVE_VERSION:
            self.set_message("Сохранение устарело — выйдите в меню (Esc) "
                             "и начните новую игру.")
            return False

        self.seed = data["seed"]
        self.world = self._restore_world(data["world"])
        self.items = _restore_spots(data["items"])
        self.trees = _restore_spots(data["trees"])
        self.rocks = _restore_spots(data["rocks"])
        self.ores = {}                      # на острове жил нет

        self.caves = build_caves(self.world)
        for saved_cave in data["caves"]:
            self._restore_cave(saved_cave)

        self.pirates = data["pirates"]
        self.villagers = data.get("villagers", build_villagers(self.world))
        self.player_row = data["player_row"]
        self.player_col = data["player_col"]
        self.facing = tuple(data["facing"])
        self.health = data["health"]
        self.hunger = data.get("hunger", HUNGER_MAX)
        self.inventory = dict(data["inventory"])

        self.steps = data["steps"]
        self.defeated = data["defeated"]
        self.wood_collected = data["wood_collected"]
        self.stone_collected = data["stone_collected"]
        self.cooked = data["cooked"]
        self.meals = data["meals"]
        self.fish_caught = data["fish_caught"]
        self.crafted = data["crafted"]
        self.growth_count = data["growth_count"]

        self.raft_spot = (tuple(data["raft_spot"])
                          if data["raft_spot"] else None)
        self.on_raft = data["on_raft"]

        self.island_count = len(land_islands(self.world))
        self.cave_count = len(self.caves)

        # Состояние «между локациями» и недоделанные таймеры не хранятся
        self.cave = None
        self.island_state = None
        self.cooking = None
        self.smelting = None
        self.cook_timer.stop()
        self.smelt_timer.stop()
        self.bullets = []
        self.bullet_timer.stop()

        self.game_over = False
        self.won = False
        self.win_reason = ""
        self.inventory_open = False
        self.craft_open = False
        self.map_open = False
        self.attack_ready = True
        self.move_dx = 0
        self.move_dy = 0
        self.timer.stop()
        self.pirate_timer.start()

        self.set_message("Игра загружена из сохранения.")
        self.update()
        return True

    def _restore_world(self, saved):
        """Собирает карту мира обратно из сохранённых строк и планов."""
        rows = [WorldRow(list(row["tiles"]), row["col0"])
                for row in saved["rows"]]
        world = WorldMap(rows, self.seed, saved["row0"],
                         saved["rows"][0]["col0"])
        world.plans = {tuple(int(x) for x in key.split(",")): plan
                       for key, plan in saved["plans"].items()}
        return world

    def _restore_cave(self, saved):
        """Накладывает сохранённое на заново собранный грот пещеры."""
        mouth = tuple(saved["mouth"])
        cave = next(cave for cave in self.caves if cave["mouth"] == mouth)

        cave["world"][:] = [list(row) for row in saved["tiles"]]
        cave["items"] = _restore_spots(saved["items"])
        cave["ores"] = _restore_spots(saved["ores"])

        if saved.get("boss") is not None and cave.get("boss"):
            cave["boss"].update(saved["boss"])
        if saved.get("spurt") is not None and cave.get("spurt"):
            for member, saved_member in zip(cave["spurt"], saved["spurt"]):
                member.update(saved_member)
