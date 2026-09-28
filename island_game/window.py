# -*- coding: utf-8 -*-
"""
Окно игры GameWorld: собирает воедино сумку, действия, движение и отрисовку.

Класс собран из миксинов — каждый отвечает за свою часть игры и лежит
в отдельном модуле:

    InventoryMixin (island_game/inventory.py) — сумка и тексты панели
    HotbarMixin    (island_game/hotbar.py)    — панель быстрого доступа
    ActionMixin    (island_game/actions.py)   — бой, рубка, плот, костёр, еда
    CaveMixin      (island_game/caves.py)     — пещеры как отдельные локации
    MovementMixin  (island_game/movement.py)  — ходьба по карте и клавиши
    PaintingMixin  (island_game/painting.py)  — рисование мира и панели

Здесь остаётся только состояние игры: создание окна, таймеры и начало
игры заново.
"""

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QWidget

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403
from .inventory import InventoryMixin
from .hotbar import HotbarMixin
from .actions import ActionMixin
from .caves import CaveMixin
from .movement import MovementMixin
from .painting import PaintingMixin


class GameWorld(
        InventoryMixin,
        HotbarMixin,
        ActionMixin,
        CaveMixin,
        MovementMixin,
        PaintingMixin,
        QWidget):
    """Окно игрового мира: рисует карту и перемещает иконку человечка."""

    def __init__(self, world=None):
        super().__init__()
        self.world = world if world is not None else build_world()

        # Копия исходной карты: по ней игра возвращает срубленные деревья,
        # когда человечек начинает всё заново
        self.initial_world = [row[:] for row in self.world]

        self.setWindowTitle("Выживание на архипелаге — острова, плот-лодка, "
                            "сигнальный костёр и пещеры с кладом")
        self.resize(VIEW_COLS * TILE_SIZE,
                    VIEW_ROWS * TILE_SIZE + PANEL_HEIGHT)
        self.setStyleSheet(f"background-color: {COLOR_BG.name()};")

        # Таймер для движения при удержании клавиши
        self.timer = QTimer(self)
        self.timer.setInterval(MOVE_DELAY_MS)
        self.timer.timeout.connect(self.on_timer)

        # Таймер, который убирает сообщение о находке
        self.message_timer = QTimer(self)
        self.message_timer.setSingleShot(True)
        self.message_timer.setInterval(MESSAGE_DELAY_MS)
        self.message_timer.timeout.connect(self.clear_message)

        # Пираты ходят по своему таймеру, независимо от нажатий игрока
        self.pirate_timer = QTimer(self)
        self.pirate_timer.setInterval(PIRATE_DELAY_MS)
        self.pirate_timer.timeout.connect(self.on_pirate_timer)

        # Небольшая пауза между ударами человечка, чтобы бой был честнее
        self.attack_ready = True
        self.attack_timer = QTimer(self)
        self.attack_timer.setSingleShot(True)
        self.attack_timer.setInterval(ATTACK_COOLDOWN_MS)
        self.attack_timer.timeout.connect(self.ready_to_attack)

        # Котелок варится на костре прямо на карте: пока идёт готовка,
        # над огнём поднимается пар, а блюдо появляется по таймеру
        self.cooking = None
        self.cook_timer = QTimer(self)
        self.cook_timer.setSingleShot(True)
        self.cook_timer.setInterval(COOK_TIME_MS)
        self.cook_timer.timeout.connect(self.finish_cooking)

        # Расставляет предметы, пиратов и человечка на стартовые позиции
        self.reset_game()

    # -----------------------------------------------------------------
    # Начало игры: предметы, здоровье, пираты
    # -----------------------------------------------------------------
    def reset_game(self):
        """
        Начинает игру заново: возвращает деревья, предметы и пиратов
        на свои места и ставит человечка на стартовую клетку.
        """
        # Срубленные деревья возвращаются: карта берётся из исходной копии
        self.world = [row[:] for row in self.initial_world]

        self.items = build_items(self.world)
        self.pirates = build_pirates(self.world)
        self.trees = build_trees(self.world)
        self.inventory = {}

        # Пещеры — отдельные локации: в каждую ведёт вход-грот на карте,
        # а внутри человечек ходит по карте самой пещеры. Пока он в гроте,
        # архипелаг откладывается в island_state (см. island_game/caves.py)
        self.caves = build_caves(self.world)
        self.cave = None            # человечек сейчас в пещере? (нет)
        self.island_state = None    # карта архипелага, пока он в гроте

        # Сколько островов и пещер на карте: видно на панели, а на дальние
        # острова человечек перебирается на плоту
        self.island_count = len(land_islands(self.world))
        self.cave_count = len(self.caves)

        self.inventory_open = False   # открыта ли большая сумка
        self.inv_cursor = 0           # выбранный слот: общий у сумки и панели

        self.health = PLAYER_MAX_HEALTH
        self.defeated = 0
        self.wood_collected = 0
        self.cooked = 0             # сколько блюд приготовлено на костре
        self.meals = 0              # сколько раз человечек поел
        self.fish_caught = 0        # сколько рыбы поймано с плота
        self.cooking = None         # блюдо, которое варится в котелке
        self.game_over = False
        self.won = False
        self.win_reason = ""        # как человечек спасся: сигнальный костёр
        self.raft_spot = None       # клетка моря, на которой стоит плот
        self.on_raft = False        # человечек плывёт на плоту по морю
        self.signal_fire = False    # сложен ли сигнальный костёр в лагере

        self.message = ""
        self.attack_ready = True
        self.attack_timer.stop()
        self.cook_timer.stop()      # котелок снимают с огня

        self.steps = 0
        self.move_dx = 0
        self.move_dy = 0
        self.facing = (0, 1)            # человечек смотрит вправо
        self.player_row, self.player_col = find_start(self.world)

        self.timer.stop()
        self.message_timer.stop()
        self.pirate_timer.start()

        # Если предмет лежит прямо под человечком, подбираем его сразу
        self.pick_up()
        self.update()
