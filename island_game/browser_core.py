# -*- coding: utf-8 -*-
"""
Ядро браузерной версии: та же игра, но без Qt.

BrowserGame собирает игровые миксины (бой, рубка, пещеры, мастерская,
сумка, панель, сохранения) и заменяет Qt-таймеры простыми PyTimer,
которые тикают из JavaScript-цикла (requestAnimationFrame). Рендерит
JavaScript (browser/game.js): он зовёт tick(dt), press(key) и забирает
снимок состояния snapshot().

Сохранения в браузере лежат в localStorage (на компьютере — в файле,
см. saves.py), поэтому партия переживает перезагрузку страницы.
"""

import json
import os

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403
from .world import *                 # noqa: F401,F403
from .inventory import InventoryMixin
from .hotbar import HotbarMixin
from .craft import CraftMixin
from .actions import ActionMixin
from .caves import CaveMixin
from .growth import GrowthMixin
from .movement import MovementMixin
from .saves import SaveMixin, SAVE_DIR, SAVE_PATH


class PyTimer:
    """
    Таймер без Qt: тикает из игрового цикла браузера.

    Повторяет нужные игре методы QTimer: start, stop, isActive,
    remainingTime. callback вызывается по истечении интервала: у
    одноразового таймера один раз, у повторяющегося — каждый интервал.
    """

    def __init__(self, interval, callback=None, single_shot=False):
        self.interval = interval
        self.callback = callback
        self.single_shot = single_shot
        self.active = False
        self.elapsed = 0

    def start(self, interval=None):
        if interval is not None:
            self.interval = interval
        self.active = True
        self.elapsed = 0

    def stop(self):
        self.active = False

    def isActive(self):
        return self.active

    def remainingTime(self):
        if not self.active:
            return -1
        return max(0, self.interval - self.elapsed)

    def tick(self, dt):
        if not self.active:
            return
        self.elapsed += dt
        if self.elapsed < self.interval:
            return
        if self.single_shot:
            self.active = False
            self.elapsed = 0
        else:
            self.elapsed -= self.interval
        if self.callback is not None:
            self.callback()


class BrowserGame(
        InventoryMixin,
        HotbarMixin,
        CraftMixin,
        ActionMixin,
        CaveMixin,
        GrowthMixin,
        MovementMixin,
        SaveMixin):
    """
    Игра без окна: вся логика «Выживания на архипелаге» для браузера.

    Собирается из тех же миксинов, что и оконная игра (window.py), но
    вместо Qt-таймеров — PyTimer, а вместо отрисовки — snapshot() для
    JavaScript. Управление — press()/release() со строками клавиш.
    """

    VIEW_COLS = 21
    VIEW_ROWS = 15

    def __init__(self):
        # Таймеры — PyTimer, тикают из tick() (его зовёт JavaScript)
        self.timer = PyTimer(MOVE_DELAY_MS, self.on_timer)
        self.message_timer = PyTimer(MESSAGE_DELAY_MS, self.clear_message,
                                     single_shot=True)
        self.pirate_timer = PyTimer(PIRATE_DELAY_MS, self.on_pirate_timer)
        self.hunger_timer = PyTimer(HUNGER_TICK_MS, self.on_hunger_tick)
        self.attack_timer = PyTimer(ATTACK_COOLDOWN_MS,
                                    self.ready_to_attack, single_shot=True)
        self.cook_timer = PyTimer(COOK_TIME_MS, self.finish_cooking,
                                  single_shot=True)
        self.smelt_timer = PyTimer(SMELT_TIME_MS, self.finish_smelting,
                                   single_shot=True)
        self.bullet_timer = PyTimer(BULLET_DELAY_MS, self.on_bullet_tick)

        self.attack_ready = True
        self.on_exit = None         # в браузере меню рисует JavaScript
        self.paused = False         # пауза (Esc или реклама): мир замирает

        self.reset_game()

    # -----------------------------------------------------------------
    # Начало игры и пауза
    # -----------------------------------------------------------------
    def reset_game(self):
        """Начинает игру заново: мир по зерну, предметы и человечек."""
        self.template = None
        self.seed = WORLD_SEED
        self.world = build_world(self.seed)

        self.items = build_items(self.world)
        self.pirates = build_pirates(self.world)
        self.trees = build_trees(self.world)
        self.rocks = build_rocks(self.world)
        self.ores = build_ores(self.world)
        self.villagers = build_villagers(self.world)
        self.inventory = {}

        self.caves = build_caves(self.world)
        self.cave = None
        self.island_state = None

        self.island_count = len(land_islands(self.world))
        self.cave_count = len(self.caves)
        self.growth_count = 0

        self.inventory_open = False
        self.inv_cursor = 0
        self.craft_open = False
        self.craft_index = 0
        self.map_open = False

        self.health = PLAYER_MAX_HEALTH
        self.hunger = HUNGER_MAX
        self.defeated = 0
        self.wood_collected = 0
        self.stone_collected = 0
        self.cooked = 0
        self.meals = 0
        self.fish_caught = 0
        self.crafted = 0
        self.cooking = None
        self.smelting = None
        self.game_over = False
        self.won = False
        self.win_reason = ""
        self.defeat_title = "Пираты одолели человечка!"
        self.raft_spot = None
        self.on_raft = False

        self.message = ""
        self.attack_ready = True
        self.attack_timer.stop()
        self.cook_timer.stop()
        self.smelt_timer.stop()
        self.hunger_timer.stop()
        self.bullets = []
        self.bullet_timer.stop()

        self.steps = 0
        self.move_dx = 0
        self.move_dy = 0
        self.facing = (0, 1)
        self.player_row, self.player_col = find_start(self.world)

        self.timer.stop()
        self.message_timer.stop()
        self.pirate_timer.start()
        self.hunger_timer.start()

        self.pick_up()

    def pause_game(self):
        """Ставит игру на паузу (Esc или реклама): таймеры замирают."""
        self.paused = True

    def resume_game(self):
        """Снимает игру с паузы, если партия ещё идёт."""
        if not self.game_over:
            self.paused = False

    def exit_to_menu(self):
        """Esc в игре: пауза и сигнал меню (его рисует JavaScript)."""
        self.pause_game()
        if self.on_exit is not None:
            self.on_exit()

    def update(self):
        """Перерисовка не нужна: JavaScript сам зовёт snapshot()."""

    # -----------------------------------------------------------------
    # Игровой цикл: тики таймеров из JavaScript
    # -----------------------------------------------------------------
    def tick(self, dt):
        """Прогоняет таймеры на dt миллисекунд (зовёт requestAnimationFrame)."""
        if self.paused:
            return
        self.timer.tick(dt)
        self.attack_timer.tick(dt)
        self.bullet_timer.tick(dt)
        self.cook_timer.tick(dt)
        self.smelt_timer.tick(dt)
        self.hunger_timer.tick(dt)
        self.pirate_timer.tick(dt)
        self.message_timer.tick(dt)

    # -----------------------------------------------------------------
    # Клавиши: те же действия, что в оконной игре, но без Qt-событий
    # -----------------------------------------------------------------
    def press(self, key):
        """
        Нажатие клавиши строкой: «up», «x», «e», «1»… — как в оконной
        игре (см. movement.py), только без событий Qt.
        """
        if key in ("esc",):
            if self.map_open:
                self.toggle_map()
            elif self.craft_open:
                self.toggle_craft()
            elif self.inventory_open:
                self.toggle_inventory()
            else:
                self.exit_to_menu()
            return

        if key == "p":
            self.save_game()
            return
        if key == "f9":
            self.load_game()
            return

        if self.map_open and key != "m":
            return

        if key == "i":
            self.toggle_inventory()
            return
        if key == "k":
            self.toggle_craft()
            return

        if self.craft_open:
            if key in ("e", "enter"):
                self.craft_selected()
            elif key in ("down", "s"):
                self.move_craft_cursor(1)
            elif key in ("up", "w"):
                self.move_craft_cursor(-1)
            elif key.isdigit() and 1 <= int(key) <= 9:
                self.select_craft_slot(int(key))
            return

        if self.inventory_open:
            if key in ("e", "enter"):
                self.use_selected_item()
            elif key in ("right", "d"):
                self.move_inv_cursor(1)
            elif key in ("left", "a"):
                self.move_inv_cursor(-1)
            elif key.isdigit() and 1 <= int(key) <= 9:
                self.select_inv_slot(int(key))
            return

        if key.isdigit() and 1 <= int(key) <= 9:
            if not self.game_over:
                self.select_hotbar_slot(int(key))
            return

        if key in ("space", "f"):
            self.attack(*self.facing)
            return
        if key == "x":
            self.fire()
            return
        if key == "b":
            self.build()
            return
        if key == "c":
            self.cook()
            return
        if key == "v":
            self.smelt()
            return
        if key == "g":
            self.fish_from_raft()
            return
        if key == "t":
            self.trade()
            return
        if key == "m":
            self.toggle_map()
            return
        if key == "r":
            self.use_best_medicine()
            return
        if key == "e":
            self.use_hotbar_item()
            return
        if key == "q":
            self.drop_selected_item()
            return

        if self.game_over:
            return

        directions = {
            "up": (-1, 0), "w": (-1, 0),
            "down": (1, 0), "s": (1, 0),
            "left": (0, -1), "a": (0, -1),
            "right": (0, 1), "d": (0, 1),
        }
        if key not in directions:
            return

        self.move_dy, self.move_dx = directions[key]
        self.facing = (self.move_dy, self.move_dx)
        self.try_move(self.move_dy, self.move_dx)
        self.timer.start(self.move_delay())

    def release(self, key):
        """Отпускание клавиши движения: человечек останавливается."""
        if key in ("up", "down", "left", "right", "w", "a", "s", "d"):
            self.move_dx = 0
            self.move_dy = 0
            self.timer.stop()

    def on_timer(self):
        """Шаг при удержании клавиши (как в оконной игре)."""
        if self.move_dx or self.move_dy:
            self.try_move(self.move_dy, self.move_dx)

    # -----------------------------------------------------------------
    # Сохранения: в браузере — localStorage, на компьютере — файл
    # -----------------------------------------------------------------
    def save_game(self):
        """Сохраняет партию: в браузере — в localStorage (клавиша P)."""
        if self.game_over:
            self.set_message("Партия окончена — сохранять нечего.")
            return False
        if self.in_cave:
            self.set_message("В пещере сохраниться нельзя: выйдите "
                             "на остров — и тогда P.")
            return False

        self._store(json.dumps(self.capture_save(), ensure_ascii=False))
        self.set_message("Игра сохранена. Загрузить — F9.")
        return True

    def load_game(self):
        """Загружает партию из localStorage (клавиша F9)."""
        text = self._read()
        if text is None:
            self.set_message("Сохранения нет: сыграйте партию "
                             "и нажмите P.")
            return False
        return self.restore_save(json.loads(text))

    def _storage_key(self):
        """
        Ключ сохранения: у каждого аккаунта Яндекса — свой.

        JavaScript после входа через YaGames кладёт в window.islandSaveKey
        ключ вида «island_save_<id игрока>»; без аккаунта (localhost,
        файл на компьютере) — общий ключ.
        """
        try:
            from js import window
            key = window.islandSaveKey
            if key:
                return str(key)
        except Exception:
            pass
        return "island_save"

    def has_save(self):
        """Есть ли сохранение: в localStorage браузера или в файле."""
        try:
            from js import localStorage
            if localStorage.getItem(self._storage_key()) is not None:
                return True
        except Exception:
            pass
        return os.path.exists(SAVE_PATH)

    def _store(self, text):
        try:
            from js import localStorage, window
            localStorage.setItem(self._storage_key(), text)
            # Мост в облако Яндекса: партия привязана к аккаунту игрока
            try:
                window.islandCloudSave(text)
            except Exception:
                pass
            return
        except Exception:
            pass
        os.makedirs(SAVE_DIR, exist_ok=True)
        with open(SAVE_PATH, "w", encoding="utf-8") as fh:
            fh.write(text)

    def _read(self):
        try:
            from js import localStorage
            text = localStorage.getItem(self._storage_key())
            if text is not None:
                return text
        except Exception:
            pass
        if not os.path.exists(SAVE_PATH):
            return None
        with open(SAVE_PATH, encoding="utf-8") as fh:
            return fh.read()

    # -----------------------------------------------------------------
    # Снимок состояния для рендера на JavaScript
    # -----------------------------------------------------------------
    def snapshot(self):
        """
        Состояние игры для JavaScript-рендера: видимая часть карты,
        существа, шкалы, панель, открытые окна и развёрнутая карта.
        """
        origin_col, origin_row = self._camera_origin()

        tiles = []
        for screen_row in range(self.VIEW_ROWS):
            row = []
            for screen_col in range(self.VIEW_COLS):
                map_row = origin_row + screen_row
                map_col = origin_col + screen_col
                if map_inside(self.world, map_row, map_col):
                    row.append(self.world[map_row][map_col])
                else:
                    row.append(WATER)
            tiles.append(row)

        items = [{"row": r, "col": c, "item": item}
                 for (r, c), item in self.items.items()
                 if origin_row <= r < origin_row + self.VIEW_ROWS
                 and origin_col <= c < origin_col + self.VIEW_COLS]

        pirates = [{"row": p["row"], "col": p["col"], "health": p["health"],
                    # В гроте в списке пиратов живут Спут и его слуги —
                    # флаги нужны рендеру, чтобы нарисовать их огненными
                    "spurt": bool(p.get("is_spurt")),
                    "minion": bool(p.get("is_minion"))}
                   for p in self.pirates]
        villagers = [{"row": v["row"], "col": v["col"]}
                     for v in self.villagers]

        boss = self.cave_boss()
        boss_data = None
        if boss is not None:
            boss_data = {"row": boss["row"], "col": boss["col"],
                         "health": boss["health"],
                         "max": (GUARD_BOSS_HEALTH
                                 if boss.get("kind") == "guard"
                                 else SPROUT_BOSS_HEALTH),
                         "kind": boss.get("kind", "sprout")}

        hotbar = [{"item": item,
                   "count": self.inventory.get(item, 0)}
                  for item in self.hotbar_items()]

        data = {
            "cols": self.VIEW_COLS,
            "rows": self.VIEW_ROWS,
            "tile": TILE_SIZE,
            "origin": [origin_col, origin_row],
            "tiles": tiles,
            "items": items,
            "pirates": pirates,
            "villagers": villagers,
            "boss": boss_data,
            "player": {"row": self.player_row, "col": self.player_col,
                       "facing": list(self.facing)},
            "bullets": [{"row": b["row"], "col": b["col"]}
                        for b in self.bullets],
            "health": self.health,
            "max_health": PLAYER_MAX_HEALTH,
            "hunger": self.hunger,
            "max_hunger": HUNGER_MAX,
            "message": self.message,
            "hotbar": hotbar,
            "selected": self.hotbar_selected(),
            "hotbar_title": self.hotbar_title(),
            "in_cave": self.in_cave,
            "darkness": CAVE_DARKNESS if self.in_cave else 0,
            "light_radius": self.cave_light_radius() if self.in_cave else 0,
            "inventory_open": self.inventory_open,
            "craft_open": self.craft_open,
            "map_open": self.map_open,
            "game_over": self.game_over,
            "won": self.won,
            "win_title": WIN_TITLES.get(self.win_reason, "") if self.won else "",
            "defeat_title": ("" if self.won else getattr(
                self, "defeat_title", "Пираты одолели человечка!")),
            "steps": self.steps,
            "defeated": self.defeated,
            "inventory_list": self._inventory_lines(),
            "craft_list": self._craft_lines(),
            "map": self._map_snapshot() if self.map_open else None,
        }
        return data

    def snapshot_json(self):
        """Снимок строкой JSON: из Pyodide его удобно читать в JavaScript."""
        return json.dumps(self.snapshot(), ensure_ascii=False)

    def _camera_origin(self):
        """Левый верхний угол видимой части карты (как в оконной игре)."""
        map_rows = len(self.world)
        map_cols = len(self.world[0])
        row0 = getattr(self.world, "row0", 0)
        col0 = getattr(self.world, "col0", 0)

        if map_cols <= self.VIEW_COLS:
            origin_col = col0 - (self.VIEW_COLS - map_cols) // 2
        else:
            origin_col = min(self.player_col - self.VIEW_COLS // 2,
                             col0 + map_cols - self.VIEW_COLS)
            origin_col = max(col0, origin_col)

        if map_rows <= self.VIEW_ROWS:
            origin_row = row0 - (self.VIEW_ROWS - map_rows) // 2
        else:
            origin_row = min(self.player_row - self.VIEW_ROWS // 2,
                             row0 + map_rows - self.VIEW_ROWS)
            origin_row = max(row0, origin_row)

        return origin_col, origin_row

    def _inventory_lines(self):
        """Строки сумки для окна инвентаря в браузере."""
        lines = []
        items = self.inventory_order()
        for index, item in enumerate(items):
            lines.append({
                "num": index + 1,
                "item": item,
                "text": item_count_text(item, self.inventory.get(item, 0)),
                "hint": self.item_hint(item),
                "selected": (index == self.inv_cursor % max(1, len(items))),
            })
        return lines

    def _craft_lines(self):
        """Строки рецептов для окна мастерской в браузере."""
        lines = []
        for index, recipe in enumerate(CRAFT_RECIPES):
            lines.append({
                "num": index + 1,
                "item": recipe["item"],
                "text": self.recipe_text(recipe),
                "group": craft_group(recipe["item"]),
                "available": self.can_craft(recipe),
                "selected": index == self.craft_index % len(CRAFT_RECIPES),
            })
        return lines

    def _map_snapshot(self):
        """Данные развёрнутой карты (M): клетки вокруг человечка и метки."""
        cols, rows = 101, 73
        row0 = self.player_row - rows // 2
        col0 = self.player_col - cols // 2

        tiles = []
        for dr in range(rows):
            row = []
            for dc in range(cols):
                r, c = row0 + dr, col0 + dc
                if map_inside(self.world, r, c):
                    row.append(self.world[r][c])
                else:
                    row.append(None)
            tiles.append(row)

        guard_cells = []
        cave_mouths = []
        for cave in self.caves:
            if cave.get("boss", {}).get("kind") == "guard":
                guard_cells = [list(cell) for cell in cave["cells"]]
            else:
                cave_mouths.append(list(cave["mouth"]))

        return {
            "cols": cols, "rows": rows,
            "origin": [col0, row0],
            "tiles": tiles,
            "player": [self.player_row, self.player_col],
            "facing": list(self.facing),
            "pirates": [[p["row"], p["col"]] for p in self.pirates],
            "raft": list(self.raft_spot) if self.raft_spot else None,
            "guard": guard_cells,
            "caves": cave_mouths,
            "center": list(VILLAGE_CENTER),
            "in_cave": self.in_cave,
        }
