# -*- coding: utf-8 -*-
"""
Окно игры GameWorld: собирает воедино сумку, действия, рост карты,
движение и отрисовку.

Класс собран из миксинов — каждый отвечает за свою часть игры и лежит
в отдельном модуле:

    InventoryMixin (island_game/inventory.py) — сумка и тексты панели
    HotbarMixin    (island_game/hotbar.py)    — панель быстрого доступа
    CraftMixin     (island_game/craft.py)     — мастерская: крафт оружия (K)
    ActionMixin    (island_game/actions.py)   — бой, рубка, плот, костёр, еда
    CaveMixin      (island_game/caves.py)     — пещеры как отдельные локации
    GrowthMixin    (island_game/growth.py)    — рост карты: новые острова
                                                и пещеры у края мира
    MovementMixin  (island_game/movement.py)  — ходьба по карте и клавиши
    PaintingMixin  (island_game/painting.py)  — рисование мира и панели

Здесь остаётся только состояние игры: создание окна, таймеры и начало
игры заново. Карта собирается генератором по зерну WORLD_SEED
(см. island_game/generator.py), поэтому новая игра всегда начинается
на той же самой карте — а дальше она растёт, если человечек уплывает
или уходит далеко на юг и восток.
"""

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QWidget

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403
from .inventory import InventoryMixin
from .hotbar import HotbarMixin
from .craft import CraftMixin
from .actions import ActionMixin
from .caves import CaveMixin
from .growth import GrowthMixin
from .movement import MovementMixin
from .painting import PaintingMixin
from .saves import SaveMixin


class GameWorld(
        InventoryMixin,
        HotbarMixin,
        CraftMixin,
        ActionMixin,
        CaveMixin,
        GrowthMixin,
        MovementMixin,
        PaintingMixin,
        SaveMixin,
        QWidget):
    """Окно игрового мира: рисует карту и перемещает иконку человечка."""

    def __init__(self, world=None):
        super().__init__()

        # Своя карта (world=...) берётся как образец, а обычная игра
        # собирает мир генератором по зерну WORLD_SEED: острова, пальмы
        # и пещеры встают на свои места сами (см. build_world)
        self.template = world
        self.seed = getattr(world, "seed", WORLD_SEED)
        self.world = world if world is not None else build_world(self.seed)

        self.setWindowTitle("Выживание на архипелаге — живая карта: "
                            "автогенерация островов и пещер")
        self.resize(VIEW_COLS * TILE_SIZE,
                    VIEW_ROWS * TILE_SIZE + PANEL_HEIGHT)
        self.setStyleSheet(f"background-color: {COLOR_BG.name()};")

        # Точка входа: меню прячет игру вместо закрытия — сессия
        # продолжается кнопкой «Играть»
        self.on_exit = None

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

        # Сытость тратится со временем: пока человечек бродит по острову,
        # ему хочется есть (см. on_hunger_tick)
        self.hunger_timer = QTimer(self)
        self.hunger_timer.setInterval(HUNGER_TICK_MS)
        self.hunger_timer.timeout.connect(self.on_hunger_tick)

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

        # Печь гудит так же: руда с бревном плавятся в слиток по таймеру
        self.smelting = None
        self.smelt_timer = QTimer(self)
        self.smelt_timer.setSingleShot(True)
        self.smelt_timer.setInterval(SMELT_TIME_MS)
        self.smelt_timer.timeout.connect(self.finish_smelting)

        # Анимация пули: летит клетка за клеткой, урон наносится в конце
        self.bullets = []
        self.bullet_timer = QTimer(self)
        self.bullet_timer.setInterval(BULLET_DELAY_MS)
        self.bullet_timer.timeout.connect(self.on_bullet_tick)

        # Расставляет предметы, пиратов и человечка на стартовые позиции
        self.reset_game()

    # -----------------------------------------------------------------
    # Начало игры: предметы, здоровье, пираты
    # -----------------------------------------------------------------
    def reset_game(self):
        """
        Начинает игру заново: собирает карту, возвращает деревья,
        предметы и пиратов на свои места и ставит человечка на стартовую
        клетку.

        Карта собирается заново по тому же зерну (или копируется мир,
        переданный в world=...): сгенерированные острова, пальмы и пещеры
        встают точно на те же места, а всё, что человечек успел срубить
        и съесть, возвращается.
        """
        self.world = fresh_world(self.template, self.seed)

        self.items = build_items(self.world)
        self.pirates = build_pirates(self.world)
        self.trees = build_trees(self.world)
        self.rocks = build_rocks(self.world)
        self.ores = build_ores(self.world)
        self.villagers = build_villagers(self.world)
        self.inventory = {}

        # Пещеры — отдельные локации: в каждую ведёт вход-грот на карте,
        # а внутри человечек ходит по карте самой пещеры. Пока он в гроте,
        # архипелаг откладывается в island_state (см. island_game/caves.py)
        self.caves = build_caves(self.world)
        self.cave = None            # человечек сейчас в пещере? (нет)
        self.island_state = None    # карта архипелага, пока он в гроте

        # Сколько островов и пещер на карте: видно на панели, а на дальние
        # острова человечек перебирается на плоту. Сгенерированных островов
        # становится больше, когда карта растёт (см. island_game/growth.py)
        self.island_count = len(land_islands(self.world))
        self.cave_count = len(self.caves)
        self.growth_count = 0         # сколько раз карта выросла за игру

        self.inventory_open = False   # открыта ли большая сумка
        self.inv_cursor = 0           # выбранный слот: общий у сумки и панели

        self.craft_open = False       # открыта ли мастерская (клавиша K)
        self.craft_index = 0          # выбранный рецепт в мастерской
        self.map_open = False         # развёрнута ли карта (клавиша M)

        self.health = PLAYER_MAX_HEALTH
        self.hunger = HUNGER_MAX      # сытость: падает со временем
        self.defeated = 0
        self.wood_collected = 0
        self.stone_collected = 0    # сколько камней выбито из скал
        self.cooked = 0             # сколько блюд приготовлено на костре
        self.meals = 0              # сколько раз человечек поел
        self.fish_caught = 0        # сколько рыбы поймано с плота
        self.crafted = 0            # сколько оружия смастерено в мастерской
        self.crafting = None         # блюдо, которое варится в котелке
        self.smelting = None         # руда, которая плавится в печи
        self.game_over = False
        self.won = False
        self.win_reason = ""        # как человечек спасся: сигнальный костёр
        self.defeat_title = "Пираты одолели человечка!"  # кто одолел в финале
        self.raft_spot = None       # клетка моря, на которой стоит плот
        self.on_raft = False        # человечек плывёт на плоту по морю

        self.message = ""
        self.attack_ready = True
        self.attack_timer.stop()
        self.cook_timer.stop()      # котелок снимают с огня
        self.smelt_timer.stop()     # и печь топку глушат
        self.hunger_timer.stop()    # голод ждёт новой партии
        self.bullets = []           # все пули в полёте исчезают
        self.bullet_timer.stop()

        self.steps = 0
        self.move_dx = 0
        self.move_dy = 0
        self.facing = (0, 1)            # человечек смотрит вправо
        self.player_row, self.player_col = find_start(self.world)

        self.timer.stop()
        self.message_timer.stop()
        self.pirate_timer.start()
        self.hunger_timer.start()

        # Если предмет лежит прямо под человечком, подбираем его сразу
        self.pick_up()
        self.update()

    # -----------------------------------------------------------------
    # Пауза: меню прячет игру, а не закрывает её
    # -----------------------------------------------------------------
    def pause_game(self):
        """Останавливает таймеры игры: пока меню на экране, мир замирает."""
        self.timer.stop()
        self.pirate_timer.stop()
        self.hunger_timer.stop()
        self.message_timer.stop()

    def resume_game(self):
        """Снимает игру с паузы, если партия ещё идёт."""
        if self.game_over:
            return
        self.pirate_timer.start()
        self.hunger_timer.start()

    def exit_to_menu(self):
        """
        Прячет игру за меню (Q или Esc): партия не кончается.

        Меню показывается через on_exit, а мир ждёт на паузе — его можно
        продолжить кнопкой «Играть» или сохранить со страницы «Сохранения».
        Без меню (в тестах) окно просто закрывается.
        """
        self.pause_game()
        self.hide()
        on_exit = getattr(self, "on_exit", None)
        if on_exit is not None:
            on_exit()
        else:
            self.close()
