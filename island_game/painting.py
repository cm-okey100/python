# -*- coding: utf-8 -*-
"""Отрисовка карты, человечка, пиратов, панелей и сумки."""

from PyQt5.QtCore import QPoint, QPointF, QRectF, Qt
from PyQt5.QtGui import (QColor, QFont, QPainter, QPainterPath, QPen,
                         QPixmap, QPolygonF, QRadialGradient)

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403
from .world import *                 # noqa: F401,F403


class PaintingMixin:
    """
    Рисование игрового мира: клетки, предметы, герой, сумка и панели.

    Панель быстрого доступа (хотбар) нарисована поверх нижнего края карты,
    как в Minecraft, а под ней лежит широкая нижняя панель со здоровьем,
    кухней и подсказками по управлению.
    """

    # -----------------------------------------------------------------
    # Отрисовка
    # -----------------------------------------------------------------
    def camera_origin(self):
        """
        Возвращает левый верхний угол видимой части карты в клетках.

        Если карта уже окна, она центрируется; если больше — камера
        следует за человечком, не выходя за края карты. Карта растёт
        во все стороны, поэтому её края бывают и с отрицательными
        координатами — камера это учитывает.
        """
        map_rows = len(self.world)
        map_cols = len(self.world[0])
        row0 = getattr(self.world, "row0", 0)
        col0 = getattr(self.world, "col0", 0)

        if map_cols <= VIEW_COLS:
            origin_col = col0 - (VIEW_COLS - map_cols) // 2
        else:
            origin_col = min(self.player_col - VIEW_COLS // 2,
                             col0 + map_cols - VIEW_COLS)
            origin_col = max(col0, origin_col)

        if map_rows <= VIEW_ROWS:
            origin_row = row0 - (VIEW_ROWS - map_rows) // 2
        else:
            origin_row = min(self.player_row - VIEW_ROWS // 2,
                             row0 + map_rows - VIEW_ROWS)
            origin_row = max(row0, origin_row)

        return origin_col, origin_row

    def scene_rect(self):
        """
        Где на окне лежит игровая сцена.

        Сцена рисуется в логическом размере (VIEW_COLS x VIEW_ROWS клеток)
        и растягивается на всё окно с сохранением пропорций: на большом
        экране игра заполняет его целиком, по краям — полосы фона.
        """
        scene_w = VIEW_COLS * TILE_SIZE
        scene_h = VIEW_ROWS * TILE_SIZE
        scale = min(self.width() / scene_w, self.height() / scene_h)
        width = scene_w * scale
        height = scene_h * scale
        return QRectF((self.width() - width) / 2,
                      (self.height() - height) / 2, width, height)

    def to_scene(self, pos):
        """Переводит точку окна в координаты сцены (для щелчков мыши)."""
        rect = self.scene_rect()
        scale = rect.width() / (VIEW_COLS * TILE_SIZE)
        return QPointF((pos.x() - rect.x()) / scale,
                       (pos.y() - rect.y()) / scale)

    def paintEvent(self, event):
        """
        Рисует сцену в логическом размере и растягивает её на окно.

        Логика и раскладка остаются в клетках 21 x 15, а окно любого
        размера показывает ту же картинку крупнее: так игра заполняет
        весь экран, не ломая координаты клеток.
        """
        scene = QPixmap(VIEW_COLS * TILE_SIZE, VIEW_ROWS * TILE_SIZE)
        scene.fill(COLOR_BG)
        painter = QPainter(scene)
        painter.setRenderHint(QPainter.Antialiasing)

        origin_col, origin_row = self.camera_origin()

        for screen_row in range(VIEW_ROWS):
            for screen_col in range(VIEW_COLS):
                map_row = origin_row + screen_row
                map_col = origin_col + screen_col

                if map_inside(self.world, map_row, map_col):
                    tile = self.world[map_row][map_col]
                else:
                    tile = WATER

                self.draw_tile(painter, screen_row, screen_col, tile)

        # Предметы, лежащие на карте (бананы и оружие)
        for (map_row, map_col), item in self.items.items():
            item_row = map_row - origin_row
            item_col = map_col - origin_col
            if 0 <= item_row < VIEW_ROWS and 0 <= item_col < VIEW_COLS:
                self.draw_item(painter, item_row, item_col, item)

        # Пираты: они ходят только по островам и в пещеру не спускаются
        if not self.in_cave:
            for pirate in self.pirates:
                pirate_row = pirate["row"] - origin_row
                pirate_col = pirate["col"] - origin_col
                if 0 <= pirate_row < VIEW_ROWS and 0 <= pirate_col < VIEW_COLS:
                    self.draw_pirate(painter, pirate_row, pirate_col,
                                     pirate["health"])

            # Жители деревни: мирные, по ним не бьют — с ними торгуют
            for villager in self.villagers:
                villager_row = villager["row"] - origin_row
                villager_col = villager["col"] - origin_col
                if 0 <= villager_row < VIEW_ROWS and 0 <= villager_col < VIEW_COLS:
                    self.draw_villager(painter, villager_row, villager_col)

        # Босс грота (Корешок): стоит внутри, поэтому рисуется и в гроте
        boss = self.cave_boss()
        if boss is not None:
            boss_row = boss["row"] - origin_row
            boss_col = boss["col"] - origin_col
            if 0 <= boss_row < VIEW_ROWS and 0 <= boss_col < VIEW_COLS:
                self.draw_boss(painter, boss_row, boss_col,
                               boss["health"], boss.get("kind"))

        # Иконка человечка
        self.draw_player(painter,
                         self.player_row - origin_row,
                         self.player_col - origin_col)

        # Пули в полёте (анимация ракетницы)
        if self.bullets:
            self.draw_bullets(painter, origin_row, origin_col)

        # В пещере темно: видно только то, что освещает факел человечка,
        # но клад в темноте блестит, а у лестницы виден свет с острова
        if self.in_cave:
            self.draw_cave_darkness(painter)
            # Спут и его слуги рисуются поверх мрака: без этого слой тьмы
            # накрывает их, как только они отходят дальше круга света факела,
            # и их невозможно ни увидеть, ни побить
            self.draw_spurt_crew(painter, origin_row, origin_col)
            self.draw_treasure_glints(painter, origin_row, origin_col)
            self.draw_cave_exit_light(painter, origin_row, origin_col)

        # Панель быстрого доступа как в Minecraft: девять слотов внизу карты
        self.draw_hotbar(painter)

        # Сообщение о событии — плавающая строка над картой: нижней
        # панели нет, поэтому находки и бой показывают здесь
        if self.message:
            painter.setPen(QPen(COLOR_MESSAGE))
            painter.setFont(QFont("DejaVu Sans", 10, QFont.Bold))
            painter.drawText(QRectF(10, 8, (VIEW_COLS * TILE_SIZE) - 20, 20),
                             Qt.AlignLeft | Qt.AlignVCenter, self.message)

        # Затемнение и надпись, если пираты одолели человечка
        if self.game_over:
            self.draw_game_over(painter)

        # Сумка поверх карты, если она открыта (клавиша I)
        if self.inventory_open:
            self.draw_inventory(painter)

        # Мастерская поверх карты, если она открыта (клавиша K)
        if self.craft_open:
            self.draw_craft(painter)

        # Развёрнутая карта окрестностей поверх мира (клавиша M)
        if self.map_open:
            self.draw_map(painter)

        painter.end()

        # Готовую сцену растягиваем на всё окно с сохранением пропорций
        screen = QPainter(self)
        screen.setRenderHint(QPainter.SmoothPixmapTransform)
        screen.fillRect(self.rect(), COLOR_BG)
        screen.drawPixmap(self.scene_rect(), scene, QRectF(scene.rect()))
        screen.end()

    def draw_item(self, painter, screen_row, screen_col, item):
        """Рисует лежащий на земле предмет: банан, рыбу или оружие."""
        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2

        if item == BANANA:
            self.draw_banana(painter, cx, cy + 4, 24)
        elif item == FISH:
            self.draw_fish(painter, cx, cy, 26)
        elif item in WEAPON_DAMAGE:
            self.draw_weapon(painter, cx, cy, 24, item)

    def draw_tile(self, painter, screen_row, screen_col, tile):
        """
        Рисует одну клетку карты.

        Кисть и перо задаются явно, а состояние художника изолируется
        save()/restore(): в Qt функция fillRect() меняет текущую кисть,
        и без этого следующая клетка заливалась бы цветом предыдущей.
        """
        painter.save()

        x = screen_col * TILE_SIZE
        y = screen_row * TILE_SIZE

        # Заливка клетки цветом её типа
        painter.setPen(Qt.NoPen)
        painter.setBrush(TILE_COLORS[tile])
        painter.drawRect(x, y, TILE_SIZE, TILE_SIZE)

        # Тонкая сетка рисуется только линиями, чтобы ничего не заливать
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 40), 1))
        painter.drawLine(x, y, x + TILE_SIZE, y)
        painter.drawLine(x, y, x, y + TILE_SIZE)

        # Объекты поверх клетки
        if tile == TREE:
            # Дерево: ствол с корнями и пышная крона из нескольких
            # ярусов листвы, с бликами на свету
            painter.setPen(QPen(QColor(96, 62, 24), 2))
            painter.setBrush(QColor(140, 94, 50))
            trunk = QPolygonF([
                QPointF(x + 17, y + 38), QPointF(x + 16, y + 15),
                QPointF(x + 24, y + 15), QPointF(x + 23, y + 38),
            ])
            painter.drawPolygon(trunk)

            # Корни у подножия
            painter.setPen(QPen(QColor(96, 62, 24), 2, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(QPoint(x + 17, y + 36), QPoint(x + 13, y + 39))
            painter.drawLine(QPoint(x + 23, y + 36), QPoint(x + 27, y + 39))

            # Крона: три яруса листвы от тёмного к светлому
            painter.setPen(QPen(QColor(18, 66, 36), 2))
            painter.setBrush(QColor(30, 100, 52))
            painter.drawEllipse(QRectF(x + 6, y + 12, 28, 14))
            painter.setBrush(QColor(40, 122, 62))
            painter.drawEllipse(QRectF(x + 9, y + 4, 22, 13))
            painter.setBrush(QColor(56, 140, 74))
            painter.drawEllipse(QRectF(x + 14, y + 1, 13, 9))

            # Блики на листве
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(120, 190, 120, 150))
            painter.drawEllipse(QRectF(x + 12, y + 7, 6, 3))
            painter.drawEllipse(QRectF(x + 11, y + 16, 5, 3))
        elif tile == ROCK:
            # Валун: неровный камень с гранями, трещиной и бликом
            rock = QPolygonF([
                QPointF(x + 6, y + 32), QPointF(x + 5, y + 20),
                QPointF(x + 10, y + 10), QPointF(x + 20, y + 6),
                QPointF(x + 30, y + 10), QPointF(x + 34, y + 20),
                QPointF(x + 33, y + 32),
            ])
            painter.setPen(QPen(QColor(70, 70, 76), 2))
            painter.setBrush(QColor(158, 158, 166))
            painter.drawPolygon(rock)

            # Тёмная нижняя грань
            shade = QPolygonF([
                QPointF(x + 6, y + 32), QPointF(x + 33, y + 32),
                QPointF(x + 34, y + 20), QPointF(x + 24, y + 24),
                QPointF(x + 12, y + 26),
            ])
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(126, 126, 134))
            painter.drawPolygon(shade)

            # Блик на верхней грани
            painter.setBrush(QColor(198, 198, 206))
            painter.drawEllipse(QRectF(x + 11, y + 10, 9, 5))

            # Трещина
            painter.setPen(QPen(QColor(96, 96, 104), 1))
            painter.drawLine(QPoint(x + 20, y + 14), QPoint(x + 18, y + 24))
            painter.drawLine(QPoint(x + 18, y + 24), QPoint(x + 22, y + 29))
        elif tile == FIRE:
            painter.setBrush(QColor(230, 140, 40))
            painter.setPen(QPen(QColor(150, 70, 20), 2))
            painter.drawEllipse(
                QRectF(x + 10, y + 10, TILE_SIZE - 20, TILE_SIZE - 20))

            # Котелок на костре: готовка идёт прямо на карте
            self.draw_pot(painter, x, y)
        elif tile == CAVE:
            if self.in_cave:
                # В самой пещере CAVE — это пол грота: тёмная каменная
                # площадка, по которой человечек ходит с факелом
                painter.setBrush(QColor(64, 58, 72))
                painter.setPen(QPen(QColor(30, 26, 38), 1))
                painter.drawEllipse(QRectF(x + 11, y + 13, 7, 6))
                painter.drawEllipse(QRectF(x + 23, y + 26, 5, 4))
            else:
                # На карте архипелага пещера — это вход в грот: тёмное
                # устье в скалах, куда человечек спускается за кладом
                painter.setBrush(QColor(74, 70, 84))
                painter.setPen(QPen(QColor(24, 22, 30), 2))
                painter.drawEllipse(
                    QRectF(x + 4, y + 6, TILE_SIZE - 8, TILE_SIZE - 12))

                painter.setBrush(QColor(12, 10, 16))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(
                    QRectF(x + 10, y + 12, TILE_SIZE - 20, TILE_SIZE - 24))

                # Ступеньки у входа: по ним и спускаются в грот
                painter.setPen(QPen(QColor(154, 150, 166), 2))
                painter.drawLine(QPoint(x + 14, y + 26), QPoint(x + 26, y + 26))
                painter.drawLine(QPoint(x + 14, y + 31), QPoint(x + 26, y + 31))
        elif tile == CAVE_WALL:
            # Глухая скала в гроте: сквозь такую стену не пройти
            painter.setBrush(QColor(96, 88, 106))
            painter.setPen(QPen(QColor(44, 38, 54), 2))
            painter.drawRect(x + 1, y + 1, TILE_SIZE - 2, TILE_SIZE - 2)

            painter.setBrush(QColor(72, 66, 82))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(x + 7, y + 9, 13, 11))
            painter.drawEllipse(QRectF(x + 21, y + 22, 11, 9))
        elif tile == CAVE_EXIT:
            # Лестница на выход из грота: шаг на эту клетку выводит
            # человечка из пещеры обратно на остров
            painter.setBrush(QColor(126, 118, 140))
            painter.setPen(QPen(QColor(52, 46, 62), 2))
            painter.drawRect(x + 7, y + 4, TILE_SIZE - 14, TILE_SIZE - 8)

            painter.setPen(QPen(QColor(232, 228, 242), 2))
            for step in range(3):
                step_y = y + 12 + step * 8
                painter.drawLine(QPoint(x + 12, step_y), QPoint(x + 28, step_y))
        elif tile == ORE:
            # Рудная жила: тёмный валун, из которого торчат сияющие
            # кристаллы
            rock = QPolygonF([
                QPointF(x + 6, y + 32), QPointF(x + 5, y + 20),
                QPointF(x + 10, y + 10), QPointF(x + 20, y + 6),
                QPointF(x + 30, y + 10), QPointF(x + 34, y + 20),
                QPointF(x + 33, y + 32),
            ])
            painter.setPen(QPen(QColor(30, 32, 44), 2))
            painter.setBrush(QColor(72, 76, 94))
            painter.drawPolygon(rock)

            # Тёмная нижняя грань
            shade = QPolygonF([
                QPointF(x + 6, y + 32), QPointF(x + 33, y + 32),
                QPointF(x + 34, y + 20), QPointF(x + 24, y + 24),
                QPointF(x + 12, y + 26),
            ])
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(56, 60, 76))
            painter.drawPolygon(shade)

            # Кристаллы, торчащие из валуна
            for dx, dy, w, h in ((14, 2, 8, 12), (7, 14, 6, 10), (27, 14, 6, 10)):
                painter.setPen(QPen(QColor(30, 32, 44), 1))
                painter.setBrush(QColor(96, 200, 235))
                painter.drawPolygon(QPolygonF([
                    QPointF(x + dx + w / 2, y + dy),
                    QPointF(x + dx, y + dy + h),
                    QPointF(x + dx + w, y + dy + h),
                ]))
                painter.setBrush(QColor(190, 240, 255))
                painter.drawEllipse(QRectF(x + dx + w * 0.3, y + dy + h * 0.4,
                                           w * 0.4, h * 0.4))
        elif tile == FURNACE:
            # Печь: кирпичный короб с аркой топки; пока плавится руда,
            # в топке горит огонь, а над кладкой — дымок
            painter.setBrush(QColor(122, 82, 58))
            painter.setPen(QPen(QColor(62, 40, 28), 2))
            painter.drawRect(x + 7, y + 9, TILE_SIZE - 14, TILE_SIZE - 13)

            painter.setPen(QPen(QColor(96, 62, 40), 1))
            for line_y in (17, 24, 31):
                painter.drawLine(QPoint(x + 8, y + line_y),
                                 QPoint(x + TILE_SIZE - 8, y + line_y))

            painter.setBrush(QColor(30, 22, 20))
            painter.setPen(QPen(QColor(62, 40, 28), 2))
            painter.drawEllipse(QRectF(x + 13, y + 20, 14, 14))

            if self.smelting is not None:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(255, 160, 60))
                painter.drawEllipse(QRectF(x + 15, y + 23, 10, 9))
                painter.setBrush(QColor(255, 220, 120))
                painter.drawEllipse(QRectF(x + 17, y + 25, 6, 5))
                painter.setBrush(QColor(200, 200, 205, 130))
                painter.drawEllipse(QRectF(x + 20, y + 2, 6, 5))
                painter.drawEllipse(QRectF(x + 25, y + 5, 7, 6))
        elif tile == RAFT:
            # Плот: светлые доски, сколоченные одна к другой.
            # Он лежит на воде, поэтому доски чуть меньше клетки.
            painter.setBrush(WOOD_COLOR)
            painter.setPen(QPen(QColor(96, 62, 24), 2))
            painter.drawRect(x + 2, y + 2, TILE_SIZE - 4, TILE_SIZE - 4)

            painter.setPen(QPen(QColor(96, 62, 24), 1))
            for part in (1, 2):
                plank_x = x + 2 + part * (TILE_SIZE - 4) / 3.0
                painter.drawLine(QPointF(plank_x, y + 2),
                                 QPointF(plank_x, y + TILE_SIZE - 2))
        elif tile == HUT:
            # Хижина жителя: стены, соломенная крыша и тёмная дверь
            painter.setBrush(QColor(172, 136, 88))
            painter.setPen(QPen(QColor(96, 68, 40), 2))
            painter.drawRect(x + 6, y + 16, TILE_SIZE - 12, TILE_SIZE - 20)

            roof = QPolygonF([
                QPoint(x + 2, y + 18),
                QPoint(x + TILE_SIZE - 2, y + 18),
                QPoint(x + TILE_SIZE // 2, y + 4),
            ])
            painter.setBrush(QColor(196, 160, 84))
            painter.drawPolygon(roof)

            painter.setBrush(QColor(60, 44, 30))
            painter.setPen(Qt.NoPen)
            painter.drawRect(x + 16, y + 24, 8, 12)

        painter.restore()

    # -----------------------------------------------------------------
    # Пещера: мрак, факел и клад
    # -----------------------------------------------------------------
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

    def draw_cave_darkness(self, painter):
        """
        Затягивает пещеру мраком, оставляя свет только вокруг человечка.

        Пещера — отдельная локация, и она тёмная: человечек видит ровно
        то, что освещает его факел (cave_light_radius() клеток вокруг).
        Мрак рисуется поверх всей карты, но под панелью и хотбаром,
        поэтому сумка и подсказки остаются читаемыми.
        """
        painter.save()

        origin_col, origin_row = self.camera_origin()
        cx = (self.player_col - origin_col) * TILE_SIZE + TILE_SIZE // 2
        cy = (self.player_row - origin_row) * TILE_SIZE + TILE_SIZE // 2
        radius = self.cave_light_radius() * TILE_SIZE

        light = QRadialGradient(QPointF(cx, cy), radius)
        light.setColorAt(0.0, QColor(0, 0, 0, 0))
        light.setColorAt(0.45, QColor(6, 6, 12, CAVE_DARKNESS // 3))
        light.setColorAt(1.0, QColor(4, 4, 10, CAVE_DARKNESS))

        painter.setPen(Qt.NoPen)
        painter.setBrush(light)
        painter.drawRect(0, 0, (VIEW_COLS * TILE_SIZE), VIEW_ROWS * TILE_SIZE)

        painter.restore()

    def draw_treasure_glints(self, painter, origin_row, origin_col):
        """
        Рисует блеск клада в темноте грота.

        Оружие из клада поблёскивает даже в темноте — по этому блеску
        человечек и находит дорогу в глубину пещеры.
        """
        painter.save()

        painter.setPen(Qt.NoPen)
        for (row, col), item in self.items.items():
            if item not in WEAPON_DAMAGE:
                continue

            screen_row = row - origin_row
            screen_col = col - origin_col
            if not (0 <= screen_row < VIEW_ROWS and 0 <= screen_col < VIEW_COLS):
                continue

            cx = screen_col * TILE_SIZE + TILE_SIZE // 2
            cy = screen_row * TILE_SIZE + TILE_SIZE // 2

            painter.setBrush(QColor(255, 255, 255, 110))
            painter.drawEllipse(QRectF(cx - 7, cy - 7, 14, 14))
            painter.setBrush(QColor(255, 248, 200, 230))
            painter.drawEllipse(QRectF(cx - 3, cy - 3, 6, 6))

        painter.restore()

    def draw_cave_exit_light(self, painter, origin_row, origin_col):
        """
        Подсвечивает лестницу на выход из грота.

        Из пещеры наружу пробивается свет с острова: по нему видно,
        где лестница, поэтому выход из грота не приходится искать
        в темноте на ощупь.
        """
        if self.cave is None:
            return

        row = self.cave["exit"][0] - origin_row
        col = self.cave["exit"][1] - origin_col
        if not (0 <= row < VIEW_ROWS and 0 <= col < VIEW_COLS):
            return

        painter.save()

        cx = col * TILE_SIZE + TILE_SIZE // 2
        cy = row * TILE_SIZE + TILE_SIZE // 2
        radius = TILE_SIZE * 1.5

        glow = QRadialGradient(QPointF(cx, cy), radius)
        glow.setColorAt(0.0, QColor(240, 236, 214, 165))
        glow.setColorAt(1.0, QColor(240, 236, 214, 0))

        painter.setPen(Qt.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QRectF(cx - radius, cy - radius,
                                   radius * 2, radius * 2))

        painter.restore()

    def draw_pot(self, painter, x, y):
        """
        Рисует котелок, который стоит на костре прямо на карте.

        Пока в котелке варится блюдо, над ним поднимается пар: по карте
        видно, что готовка идёт, а не спрятана где-то в меню.
        """
        painter.save()

        cx = x + TILE_SIZE // 2
        cy = y + TILE_SIZE // 2 + 3
        half = TILE_SIZE * 0.26

        # Котёл с крышкой и двумя ручками
        painter.setPen(QPen(POT_DARK, 2))
        painter.setBrush(POT_COLOR)
        painter.drawEllipse(QRectF(cx - half, cy - half * 0.8,
                                   half * 2, half * 1.6))

        painter.drawLine(QPointF(cx - half * 1.5, cy - half * 0.2),
                         QPointF(cx - half, cy - half * 0.2))
        painter.drawLine(QPointF(cx + half, cy - half * 0.2),
                         QPointF(cx + half * 1.5, cy - half * 0.2))
        painter.drawLine(QPointF(cx - half * 0.7, cy - half * 0.8),
                         QPointF(cx + half * 0.7, cy - half * 0.8))

        if self.cooking is not None:
            self.draw_steam(painter, cx, cy - half * 0.9)

        painter.restore()

    def draw_steam(self, painter, cx, top_y):
        """
        Рисует пар над котелком: три струйки, которые чуть покачиваются.

        Покачивание берётся из таймера готовки, поэтому пар «дышит» всё
        время, пока блюдо варится на костре.
        """
        painter.save()

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(STEAM_COLOR, 2, Qt.SolidLine, Qt.RoundCap))

        phase = (max(0, self.cook_timer.remainingTime()) // 250) % 3
        for index in range(3):
            base_x = cx + (index - 1) * TILE_SIZE * 0.16
            sway = ((index + phase) % 3 - 1) * 2
            path = QPainterPath(QPointF(base_x, top_y))
            path.quadTo(QPointF(base_x + 4, top_y - 5),
                        QPointF(base_x + sway, top_y - 10))
            painter.drawPath(path)

        painter.restore()

    def draw_humanoid(self, painter, cx, cy, shirt, pants, hair,
                      skin=None, scale=1.0, look=None):
        """
        Базовый человечек: голова с волосами и глазами, рубаха,
        руки врозь, штаны и босые ноги. На нём нарисованы все люди
        игры: человечек, пираты, жители деревни и даже боссы.

        (cx, cy) — центр клетки, scale — размер фигуры (у боссов
        больше), look — направление взгляда (глаза смотрят туда же).
        """
        if skin is None:
            skin = PLAYER_SKIN
        s = scale

        # Ноги: короткие штанины и босые ступни
        painter.setPen(QPen(pants, 4 * s, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - 3 * s, cy + 5 * s),
                         QPointF(cx - 4 * s, cy + 12 * s))
        painter.drawLine(QPointF(cx + 3 * s, cy + 5 * s),
                         QPointF(cx + 4 * s, cy + 12 * s))
        painter.setPen(QPen(skin, 3 * s, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - 4 * s, cy + 13 * s),
                         QPointF(cx - 6 * s, cy + 14 * s))
        painter.drawLine(QPointF(cx + 4 * s, cy + 13 * s),
                         QPointF(cx + 6 * s, cy + 14 * s))

        # Руки по бокам, кисти — кожа
        painter.setPen(QPen(shirt, 4 * s, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - 4 * s, cy - 1 * s),
                         QPointF(cx - 8 * s, cy + 6 * s))
        painter.drawLine(QPointF(cx + 4 * s, cy - 1 * s),
                         QPointF(cx + 8 * s, cy + 6 * s))
        painter.setPen(QPen(skin, 3 * s, Qt.SolidLine, Qt.RoundCap))
        painter.drawEllipse(QPointF(cx - 8 * s, cy + 7 * s), 2 * s, 2 * s)
        painter.drawEllipse(QPointF(cx + 8 * s, cy + 7 * s), 2 * s, 2 * s)

        # Туловище: рубаха с обводкой
        painter.setPen(QPen(PLAYER_LINE, 2))
        painter.setBrush(shirt)
        painter.drawRoundedRect(QRectF(cx - 6 * s, cy - 4 * s,
                                       12 * s, 11 * s), 4 * s, 4 * s)

        # Голова: лицо и волосы дугой
        painter.setBrush(skin)
        painter.drawEllipse(QPointF(cx, cy - 10 * s), 6 * s, 6 * s)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(hair, 3 * s, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(QRectF(cx - 6 * s, cy - 16 * s, 12 * s, 12 * s),
                        0, 180 * 16)

        # Глаза — по направлению взгляда, если оно задано
        painter.setPen(Qt.NoPen)
        painter.setBrush(PLAYER_LINE)
        drow, dcol = look if look is not None else (0, 0)
        eye_y = cy - 10 * s + drow
        painter.drawEllipse(QPointF(cx - 2 * s + dcol * 2 * s, eye_y),
                            max(1.0, s), max(1.0, s))
        painter.drawEllipse(QPointF(cx + 2 * s + dcol * 2 * s, eye_y),
                            max(1.0, s), max(1.0, s))

    def draw_player(self, painter, screen_row, screen_col):
        """
        Рисует человечка: голова с волосами и глазами, рубаха,
        руки врозь и босые ноги. Глаза смотрят туда же, куда повёрнут
        человечек, а стрелка подсказывает направление удара.
        """
        painter.save()

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2
        drow, dcol = self.facing

        self.draw_humanoid(painter, cx, cy, PLAYER_BODY, PLAYER_PANTS,
                           PLAYER_HAIR, look=(drow, dcol))

        # Стрелка, показывающая, куда смотрит человечек (туда же — удар)
        tip = QPointF(cx + dcol * (TILE_SIZE // 2 + 2),
                      cy + drow * (TILE_SIZE // 2 + 2))
        base = QPointF(cx + dcol * (TILE_SIZE // 2 - 6),
                       cy + drow * (TILE_SIZE // 2 - 6))
        side = QPointF(-drow * 5, dcol * 5)

        painter.setPen(Qt.NoPen)
        painter.setBrush(COLOR_MESSAGE)
        painter.drawPolygon(QPolygonF([tip, base + side, base - side]))

        painter.restore()

    def draw_bullets(self, painter, origin_row, origin_col):
        """
        Рисует каждую активную пулю как яркое ядро с мягким свечением.
        Позиция хранится в клеточных координатах (float), конвертируем
        в пиксели относительно текущей камеры (origin_row/origin_col).
        """
        painter.save()
        for b in self.bullets:
            # Клеточные координаты пули → пиксели экрана
            sx = (b["col"] - origin_col) * TILE_SIZE + TILE_SIZE // 2
            sy = (b["row"] - origin_row) * TILE_SIZE + TILE_SIZE // 2
            center = QPointF(sx, sy)

            # Внешнее свечение (полупрозрачное, чуть крупнее ядра)
            painter.setPen(Qt.NoPen)
            painter.setBrush(BULLET_GLOW)
            painter.drawEllipse(center, 9, 9)

            # Яркое ядро пули
            painter.setBrush(BULLET_COLOR)
            painter.drawEllipse(center, 4, 4)
        painter.restore()

    def draw_villager(self, painter, screen_row, screen_col):
        """Рисует жителя деревни: мирный человек в синей рясе с корзинкой."""
        painter.save()

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2

        self.draw_humanoid(painter, cx, cy, QColor(96, 128, 160),
                           QColor(70, 82, 104), QColor(96, 128, 160))

        # Корзинка с товаром
        painter.setBrush(QColor(170, 124, 72))
        painter.setPen(QPen(QColor(110, 80, 44), 1))
        painter.drawRect(QRectF(cx + 6, cy + 2, 7, 6))

        painter.restore()

    def draw_pirate(self, painter, screen_row, screen_col, health):
        """Рисует пирата: человек в красной рубахе с банданой и саблей."""
        painter.save()

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2
        radius = TILE_SIZE // 2 - 4

        self.draw_humanoid(painter, cx, cy, PIRATE_BODY,
                           QColor(58, 62, 84), PIRATE_DARK)

        # Сабля в руке
        painter.setPen(QPen(STEEL_COLOR, 3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx + 9, cy + 5), QPointF(cx + 16, cy - 5))

        # Полоска здоровья пирата
        self.draw_health_bar(painter, cx - radius, screen_row * TILE_SIZE + 3,
                             radius * 2, 4, health, PIRATE_HEALTH, PIRATE_HP)

        painter.restore()

    def draw_boss(self, painter, screen_row, screen_col, health, kind=None):
        """
        Рисует статичного босса грота человеком: зелёный Корешок
        или фиолетовый Страж (судя по kind), с хлыстом и полоской
        здоровья.
        """
        painter.save()

        if kind == "guard":
            body, dark, hp_color = GUARD_BOSS_BODY, GUARD_BOSS_DARK, GUARD_BOSS_HP
            max_health = GUARD_BOSS_HEALTH
        else:
            body, dark, hp_color = SPROUT_BOSS_BODY, SPROUT_BOSS_DARK, SPROUT_BOSS_HP
            max_health = SPROUT_BOSS_HEALTH

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2
        radius = TILE_SIZE // 2 - 3

        # Босс — большой человек цвета своей стихии
        self.draw_humanoid(painter, cx, cy, body, dark, dark,
                           skin=body, scale=1.2)

        # Листья на макушке — у Корешка они вместо волос
        if kind != "guard":
            painter.setPen(Qt.NoPen)
            painter.setBrush(dark)
            painter.drawEllipse(QPoint(cx - 4, cy - radius + 5), 4, 6)
            painter.drawEllipse(QPoint(cx + 4, cy - radius + 5), 4, 6)

        # Корень-хлыст, которым босс бьёт
        painter.setPen(QPen(WOOD_COLOR, 3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - 8, cy + 6), QPointF(cx - 16, cy + 12))

        # Полоска здоровья босса
        self.draw_health_bar(painter, cx - radius, screen_row * TILE_SIZE + 3,
                             radius * 2, 4, health, max_health, hp_color)

        painter.restore()

    def draw_spurt_crew(self, painter, origin_row, origin_col):
        """
        Рисует команду Спута (главара и слуг) поверх слоя мрака грота.

        Спут и его слуги — главные враги пещеры, и человечек обязан их
        видеть, чтобы с ними сражаться. Поэтому их рисуют ПОСЛЕ
        draw_cave_darkness: тогда мрак застит только карту, а не самого
        противника, который при отходе уходит дальше круга света факела.
        """
        if not self.in_cave:
            return

        painter.save()
        for member in self.pirates:
            if not (member.get("is_spurt") or member.get("is_minion")):
                continue
            screen_row = member["row"] - origin_row
            screen_col = member["col"] - origin_col
            if not (0 <= screen_row < VIEW_ROWS
                    and 0 <= screen_col < VIEW_COLS):
                continue
            if member.get("is_spurt"):
                self.draw_spurt(painter, screen_row, screen_col,
                                member["health"])
            else:
                self.draw_spurt_minion(painter, screen_row, screen_col,
                                       member["health"])
        painter.restore()

    def draw_spurt(self, painter, screen_row, screen_col, health):
        """
        Рисует главаря Спута: огненный человек с пламенем на макушке
        и клешнёй, с полоской здоровья.
        """
        painter.save()

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2
        radius = TILE_SIZE // 2 - 4

        # Огненное тело главаря
        self.draw_humanoid(painter, cx, cy, SPURT_BODY, SPURT_DARK,
                           SPURT_DARK, skin=SPURT_BODY)

        # Огонёк на макушке — он ведь огненный
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 200, 80))
        painter.drawEllipse(QPoint(cx, cy - 16), 4, 6)
        painter.setBrush(QColor(255, 120, 60))
        painter.drawEllipse(QPoint(cx, cy - 14), 2, 4)

        # Клешня, которой Спут кусает
        painter.setPen(QPen(SPURT_DARK, 3, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx + 8, cy + 3), QPointF(cx + 16, cy - 2))
        painter.drawLine(QPointF(cx + 16, cy - 2), QPointF(cx + 19, cy + 3))

        # Полоска здоровья босса
        self.draw_health_bar(painter, cx - radius, screen_row * TILE_SIZE + 3,
                             radius * 2, 4, health, SPURT_HEALTH, SPURT_HP)

        painter.restore()

    def draw_spurt_minion(self, painter, screen_row, screen_col, health):
        """
        Рисует слугу Спута: мелкий огненный человек с полоской здоровья.
        """
        painter.save()

        cx = screen_col * TILE_SIZE + TILE_SIZE // 2
        cy = screen_row * TILE_SIZE + TILE_SIZE // 2
        radius = TILE_SIZE // 2 - 7

        self.draw_humanoid(painter, cx, cy, SPURT_MINION_BODY,
                           SPURT_MINION_DARK, SPURT_MINION_DARK,
                           skin=SPURT_MINION_BODY, scale=0.8)

        # Огонёк на макушке
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 200, 80))
        painter.drawEllipse(QPoint(cx, cy - 13), 3, 4)

        # Полоска здоровья слуги
        self.draw_health_bar(painter, cx - radius, screen_row * TILE_SIZE + 3,
                             radius * 2, 3, health,
                             SPURT_MINION_HEALTH, SPURT_MINION_HP)

        painter.restore()

    def draw_heart_icon(self, painter, x, y, size, ratio):
        """
        Рисует сердечко здоровья, как в Minecraft.

        (x, y) — левый верхний угол, size — размер иконки, ratio —
        сколько сердца заполнено (0 — пустое тёмное, 1 — целое).
        """
        s = size
        heart = QPainterPath()
        heart.moveTo(QPointF(x + s * 0.5, y + s * 0.92))
        heart.lineTo(QPointF(x + s * 0.06, y + s * 0.45))
        heart.cubicTo(QPointF(x - s * 0.02, y + s * 0.12),
                      QPointF(x + s * 0.34, y - s * 0.04),
                      QPointF(x + s * 0.5, y + s * 0.22))
        heart.cubicTo(QPointF(x + s * 0.66, y - s * 0.04),
                      QPointF(x + s * 1.02, y + s * 0.12),
                      QPointF(x + s * 0.94, y + s * 0.45))
        heart.closeSubpath()

        painter.setPen(QPen(QColor(56, 20, 20), 1.4))
        painter.setBrush(QColor(66, 26, 26))
        painter.drawPath(heart)

        if ratio > 0:
            painter.save()
            painter.setClipRect(QRectF(x - 1, y - 1, s * ratio + 1, s + 2))
            painter.setBrush(QColor(212, 48, 48))
            painter.drawPath(heart)
            painter.restore()

    def draw_hunger_icon(self, painter, x, y, size, ratio):
        """
        Рисует окорочок сытости, как в Minecraft.

        (x, y) — левый верхний угол, size — размер иконки, ratio —
        сколько окорочка съедено (0 — пустой тёмный, 1 — целый).
        """
        s = size

        painter.save()
        painter.setPen(QPen(QColor(70, 42, 24), 1.2))

        # Мясо — овал
        meat = QRectF(x + s * 0.08, y + s * 0.12, s * 0.58, s * 0.62)
        painter.setBrush(QColor(86, 52, 30))
        painter.drawEllipse(meat)

        # Косточка — светлая, с двумя шариками на конце
        painter.setPen(QPen(QColor(96, 88, 76), max(1.0, s * 0.14),
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(x + s * 0.55, y + s * 0.55),
                         QPointF(x + s * 0.82, y + s * 0.82))
        painter.setBrush(QColor(238, 232, 220))
        painter.setPen(QPen(QColor(120, 112, 98), 1))
        painter.drawEllipse(QPointF(x + s * 0.84, y + s * 0.78), s * 0.12, s * 0.12)
        painter.drawEllipse(QPointF(x + s * 0.78, y + s * 0.86), s * 0.12, s * 0.12)

        if ratio > 0:
            painter.setClipRect(QRectF(x - 1, y - 1, s * ratio + 1, s + 2))
            painter.setPen(QPen(QColor(70, 42, 24), 1.2))
            painter.setBrush(QColor(198, 118, 56))
            painter.drawEllipse(meat)
            painter.setPen(QPen(QColor(238, 232, 220), max(1.0, s * 0.14),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(x + s * 0.55, y + s * 0.55),
                             QPointF(x + s * 0.82, y + s * 0.82))
            painter.setBrush(QColor(238, 232, 220))
            painter.setPen(QPen(QColor(120, 112, 98), 1))
            painter.drawEllipse(QPointF(x + s * 0.84, y + s * 0.78),
                                s * 0.12, s * 0.12)
            painter.drawEllipse(QPointF(x + s * 0.78, y + s * 0.86),
                                s * 0.12, s * 0.12)
        painter.restore()

    def draw_health_bar(self, painter, x, y, width, height,
                        value, maximum, color=None):
        """
        Рисует полоску здоровья.

        У человечка цвет зависит от того, сколько здоровья осталось
        (зелёный, жёлтый или красный), у пиратов цвет задаётся явно.
        """
        ratio = max(0.0, min(1.0, value / float(maximum)))

        if color is None:
            if ratio > 0.6:
                color = COLOR_HP_OK
            elif ratio > 0.3:
                color = COLOR_HP_MID
            else:
                color = COLOR_HP_LOW

        painter.save()

        painter.setPen(QPen(QColor(90, 96, 112)))
        painter.setBrush(QColor(44, 48, 60))
        painter.drawRect(x, y, width, height)

        if ratio > 0:
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRect(x + 1, y + 1,
                             int((width - 2) * ratio), height - 2)

        painter.restore()

    def draw_game_over(self, painter):
        """
        Затемняет карту и показывает итог игры.

        Если человечек подал сигнал костром, его забрали спасатели —
        это победа, и заголовок рассказывает, как именно он спасся;
        если его одолели пираты — игра заканчивается проигрышем.
        Уплыть домой на плоту нельзя: плот — это лодка для поездок
        между островами архипелага.
        """
        painter.save()

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(10, 12, 18, 200))
        painter.drawRect(0, 0, (VIEW_COLS * TILE_SIZE), VIEW_ROWS * TILE_SIZE)

        if self.won:
            title = WIN_TITLES.get(self.win_reason, "Человечек спасся с острова!")
        else:
            title = "Пираты одолели человечка!"

        painter.setPen(QPen(COLOR_MESSAGE))
        painter.setFont(QFont("DejaVu Sans", 18, QFont.Bold))
        painter.drawText(QRectF(0, 0, (VIEW_COLS * TILE_SIZE), VIEW_ROWS * TILE_SIZE),
                         Qt.AlignCenter | Qt.TextWordWrap,
                         f"{title}\n\n"
                         f"Повержено пиратов: {self.defeated}\n"
                         f"Заготовлено брёвен: {self.wood_collected}\n"
                         f"Приготовлено блюд: {self.cooked}\n"
                         f"Сытно поедено: {self.meals}\n"
                         f"Поймано рыбы: {self.fish_caught}\n"
                         f"Шагов сделано: {self.steps}\n\n"
                         "Esc — выйти в меню, там «Играть» начинает заново")

        painter.restore()

    def draw_banana(self, painter, cx, cy, size):
        """
        Рисует банан — жёлтый полумесяц с коричневым кончиком.

        (cx, cy) — центр банана, size — его длина в пикселях.
        """
        painter.save()

        half = size / 2.0
        left = QPointF(cx - half, cy + half * 0.5)     # левый кончик
        right = QPointF(cx + half, cy - half * 0.1)    # правый кончик

        # Полумесяц: две дуги между кончиками с разным прогибом
        path = QPainterPath(left)
        path.quadTo(QPointF(cx, cy + half * 1.4), right)   # нижняя дуга
        path.quadTo(QPointF(cx, cy + half * 0.2), left)    # верхняя дуга
        path.closeSubpath()

        painter.setBrush(BANANA_COLOR)
        painter.setPen(QPen(BANANA_BORDER, max(1.0, size / 12.0)))
        painter.drawPath(path)

        # Коричневый кончик стебля
        painter.setPen(Qt.NoPen)
        painter.setBrush(BANANA_TIP)
        painter.drawEllipse(left, size * 0.12, size * 0.12)

        painter.restore()

    def draw_fish(self, painter, cx, cy, size):
        """
        Рисует сырую рыбу — голубое тельце, хвост, плавник и глазик.

        (cx, cy) — центр рыбы, size — её длина в пикселях.
        """
        painter.save()

        half = size / 2.0
        body = QRectF(cx - half * 0.7, cy - size * 0.2,
                      size * 0.8, size * 0.4)

        # Хвост — треугольник слева от тельца
        tail = QPolygonF([QPointF(body.left(), cy),
                          QPointF(body.left() - half * 0.35, cy - size * 0.22),
                          QPointF(body.left() - half * 0.35, cy + size * 0.22)])

        painter.setBrush(FISH_COLOR)
        painter.setPen(QPen(FISH_BORDER, max(1.0, size / 12.0)))
        painter.drawPolygon(tail)
        painter.drawEllipse(body)

        # Плавник сверху
        painter.drawLine(QPointF(cx - half * 0.1, body.top()),
                         QPointF(cx + half * 0.1, body.top() - size * 0.16))

        # Глаз
        painter.setPen(Qt.NoPen)
        painter.setBrush(FISH_EYE)
        eye = QPointF(body.right() - size * 0.15, cy - size * 0.04)
        painter.drawEllipse(eye, size * 0.05, size * 0.05)

        painter.restore()

    def draw_dish(self, painter, cx, cy, size, dish):
        """
        Рисует готовое блюдо — тарелку с содержимым цвета блюда.

        (cx, cy) — центр тарелки, size — её диаметр в пикселях.
        """
        painter.save()

        radius = size / 2.0
        painter.setBrush(QColor(232, 236, 244))
        painter.setPen(QPen(QColor(120, 130, 150), max(1.0, size / 12.0)))
        painter.drawEllipse(QRectF(cx - radius, cy - radius, size, size))

        inner = radius * 0.55
        plate = QRectF(cx - inner, cy - inner, inner * 2, inner * 2)

        painter.setPen(Qt.NoPen)
        painter.setBrush(DISH_COLORS.get(dish, COLOR_MESSAGE))
        painter.drawEllipse(plate)

        painter.restore()

    def draw_weapon(self, painter, cx, cy, size, weapon):
        """
        Рисует оружие: палку, копьё, топор или саблю, а также оружие,
        которое человечек мастерит в мастерской (кнопка K).

        (cx, cy) — центр оружия, size — его длина в пикселях.
        """
        painter.save()

        half = size / 2.0
        handle = QPointF(cx - half, cy + half * 0.8)     # рукоятка
        point = QPointF(cx + half, cy - half * 0.8)      # остриё
        thick = max(3.0, size / 7.0)                     # толщина линий

        def between(t):
            """Точка на древке: t=0 у рукоятки, t=1 у острия."""
            return QPointF(handle.x() + (point.x() - handle.x()) * t,
                           handle.y() + (point.y() - handle.y()) * t)

        if weapon == STICK:
            # Палка — просто деревянная палочка
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

        elif weapon == SPEAR:
            # Копьё — деревянное древко и серый металлический наконечник
            middle = QPointF(handle.x() + (point.x() - handle.x()) * 0.7,
                             handle.y() + (point.y() - handle.y()) * 0.7)

            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, middle)

            painter.setPen(QPen(STEEL_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(middle, point)

        elif weapon == AXE:
            # Топор — деревянное топорище и стальное лезвие на конце.
            # Лезвие — треугольник, отведённый вбок от верхнего конца.
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            blade = QPolygonF([
                point,
                QPointF(point.x() + half * 0.6, point.y() + half * 0.6),
                QPointF(point.x() - half * 0.6, point.y() + half * 0.9),
            ])

            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == PICKAXE:
            # Кирка — длинное древко и двуликий клюв: два стальных зуба
            # противоположными сторонами, как у молотка-кирки
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.62))

            root = between(0.62)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.7, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(root, QPointF(point.x() + half * 0.2,
                                           point.y() - half * 0.35))
            painter.drawLine(root, QPointF(point.x() - half * 0.3,
                                           point.y() + half * 0.55))

        elif weapon == BOW:
            # Лук — изогнутая деревянная дуга с натянутой тетивой
            arc_path = QPainterPath(QPointF(handle.x(), handle.y()))
            arc_path.quadTo(QPointF(cx + half * 0.5, cy - half * 0.2), point)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(WOOD_COLOR, thick * 0.85, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawPath(arc_path)
            painter.setPen(QPen(QColor(232, 232, 238), max(1.0, size / 18.0)))
            painter.drawLine(handle, point)

        elif weapon == IRON_AXE:
            # Железный топор — древко и двулезвийная голова: два лезвия
            # противоположными сторонами, как у северного топора
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.62))

            head = between(0.62)
            blade_up = QPolygonF([
                head,
                QPointF(point.x() + half * 0.6, point.y() - half * 0.5),
                QPointF(point.x() + half * 0.1, point.y() - half * 0.8),
            ])
            blade_down = QPolygonF([
                head,
                QPointF(point.x() - half * 0.55, point.y() + half * 0.55),
                QPointF(point.x() - half * 0.1, point.y() + half * 0.85),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade_up)
            painter.drawPolygon(blade_down)

        elif weapon == IRON_PICKAXE:
            # Железная кирка — длинное древко и тяжёлый двуликий клюв
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.58))

            root = between(0.58)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.85, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(root, QPointF(point.x() + half * 0.35,
                                           point.y() - half * 0.45))
            painter.drawLine(root, QPointF(point.x() - half * 0.4,
                                           point.y() + half * 0.6))
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 16.0)))
            painter.drawEllipse(QRectF(root.x() - half * 0.13,
                                       root.y() - half * 0.13,
                                       half * 0.26, half * 0.26))

        elif weapon == IRON_SWORD:
            # Железный меч — прямой длинный клинок и простая гарда
            grip = between(0.28)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            painter.setPen(QPen(STEEL_COLOR, thick * 0.9, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(grip, point)

            guard_x, guard_y = half * 0.35, half * 0.42
            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(QPointF(grip.x() - guard_x,
                                     grip.y() - guard_y),
                             QPointF(grip.x() + guard_x,
                                     grip.y() + guard_y))

        elif weapon == SABER:
            # Сабля — изогнутый стальной клинок и короткая рукоятка
            blade = QPainterPath(handle)
            blade.quadTo(QPointF(cx, cy - half * 1.5), point)

            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(STEEL_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawPath(blade)

            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, QPointF(handle.x() + 4, handle.y() - 4))

        elif weapon == KNIFE:
            # Каменный нож — короткая рукоятка и каменный клинок
            grip = between(0.45)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            blade = QPolygonF([
                grip,
                point,
                QPointF(point.x() - half * 0.1, point.y() + half * 0.5),
            ])
            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == CLUB:
            # Дубина — толстая деревяшка с утолщением на конце
            painter.setPen(QPen(WOOD_COLOR, thick * 1.4, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, between(0.7))

            painter.setBrush(WOOD_COLOR)
            painter.setPen(QPen(QColor(96, 62, 24), max(1.0, size / 14.0)))
            painter.drawEllipse(QRectF(point.x() - half * 0.45,
                                       point.y() - half * 0.45,
                                       half * 0.9, half * 0.9))

        elif weapon == MACHETE:
            # Тесак — тяжёлый стальной клинок на короткой рукояти
            grip = between(0.35)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            blade = QPolygonF([
                grip,
                point,
                QPointF(point.x() - half * 0.2, point.y() + half * 0.7),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == BOAR_SPEAR:
            # Рогатина — длинное древко, широкая поперечина и наконечник
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.75))

            cross = between(0.8)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(QPointF(cross.x() - half * 0.22,
                                     cross.y() + half * 0.22),
                             QPointF(cross.x() + half * 0.22,
                                     cross.y() - half * 0.22))

            head = QPolygonF([
                between(0.72),
                point,
                QPointF(point.x() - half * 0.15, point.y() + half * 0.5),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(head)

        elif weapon == HARPOON:
            # Гарпун — древко с острым наконечником и зазубриной
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.7))

            head = QPolygonF([
                between(0.65),
                point,
                QPointF(point.x() - half * 0.1, point.y() + half * 0.45),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(head)

            tooth = between(0.62)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(tooth, QPointF(tooth.x() + half * 0.35,
                                            tooth.y() - half * 0.05))

        elif weapon == TRIDENT:
            # Острога — трезубец: древко и три стальных зуба
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.7))

            root = between(0.7)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(root, point)
            painter.drawLine(root, QPointF(point.x() - half * 0.35,
                                           point.y() - half * 0.15))
            painter.drawLine(root, QPointF(point.x() - half * 0.1,
                                           point.y() + half * 0.45))

        elif weapon == HAMMER:
            # Каменный молот — древко и каменная колотушка на конце
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.7))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 14.0)))
            painter.drawRect(QRectF(point.x() - half * 0.5,
                                    point.y() - half * 0.5,
                                    half, half))

        elif weapon == FLAIL:
            # Кистень — рукоять, цепь и каменный шар на конце
            grip = between(0.45)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            painter.setPen(QPen(STEEL_COLOR, max(1.0, size / 16.0),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(grip, QPointF(point.x() - half * 0.15,
                                           point.y() + half * 0.1))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 16.0)))
            painter.drawEllipse(QRectF(point.x() - half * 0.35,
                                       point.y() - half * 0.35,
                                       half * 0.7, half * 0.7))

        elif weapon == MAUL:
            # Двуручный молот — толстое древко и большой каменный боёк
            painter.setPen(QPen(WOOD_COLOR, thick * 1.2, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, between(0.66))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 14.0)))
            painter.drawRect(QRectF(point.x() - half * 0.6,
                                    point.y() - half * 0.55,
                                    half * 1.2, half * 1.1))

        elif weapon == BROAD_AXE:
            # Секира — древко и широкое стальное лезвие на конце
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            blade = QPolygonF([
                point,
                QPointF(point.x() + half * 0.7, point.y() + half * 0.5),
                QPointF(point.x() - half * 0.5, point.y() + half * 1.0),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == DAGGER:
            # Кинжал — короткий стальной клинок с перекладиной
            grip = between(0.35)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            blade = QPolygonF([
                grip,
                point,
                QPointF(point.x() - half * 0.15, point.y() + half * 0.5),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(QPointF(grip.x() - half * 0.18,
                                     grip.y() + half * 0.18),
                             QPointF(grip.x() + half * 0.18,
                                     grip.y() - half * 0.18))

        elif weapon == SPIKED_MACE:
            # Булава — деревянная рукоять и шипастый каменный шар
            painter.setPen(QPen(WOOD_COLOR, thick * 1.2, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, between(0.65))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 16.0)))
            painter.drawEllipse(QRectF(point.x() - half * 0.3,
                                       point.y() - half * 0.3,
                                       half * 0.6, half * 0.6))

            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 20.0),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(point.x(), point.y() - half * 0.3),
                             QPointF(point.x(), point.y() - half * 0.55))
            painter.drawLine(QPointF(point.x(), point.y() + half * 0.3),
                             QPointF(point.x(), point.y() + half * 0.55))
            painter.drawLine(QPointF(point.x() - half * 0.3, point.y()),
                             QPointF(point.x() - half * 0.55, point.y()))
            painter.drawLine(QPointF(point.x() + half * 0.3, point.y()),
                             QPointF(point.x() + half * 0.55, point.y()))

        elif weapon == MACE:
            # Палица — толстая деревянная рукоять и каменный набалдашник
            painter.setPen(QPen(WOOD_COLOR, thick * 1.5, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, between(0.72))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 14.0)))
            painter.drawEllipse(QRectF(point.x() - half * 0.35,
                                       point.y() - half * 0.35,
                                       half * 0.7, half * 0.7))

        elif weapon == WAR_PICK:
            # Клевец — древко и узкий каменный клюв
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            pick = QPolygonF([
                point,
                QPointF(point.x() - half * 0.55, point.y() + half * 0.25),
                QPointF(point.x() - half * 0.1, point.y() + half * 0.2),
            ])
            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 16.0)))
            painter.drawPolygon(pick)

        elif weapon == BEAKED_HAMMER:
            # Чекан — древко, каменный молоток и загнутый клюв
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 16.0)))
            painter.drawRect(QRectF(point.x() - half * 0.45,
                                    point.y() - half * 0.35,
                                    half * 0.55, half * 0.55))

            beak = QPolygonF([
                QPointF(point.x() - half * 0.1, point.y()),
                QPointF(point.x() + half * 0.5, point.y() - half * 0.4),
                QPointF(point.x() - half * 0.05, point.y() + half * 0.25),
            ])
            painter.drawPolygon(beak)

        elif weapon == GLAIVE:
            # Глефа — длинное древко и изогнутое стальное лезвие
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, between(0.6))

            blade = QPolygonF([
                between(0.6),
                point,
                QPointF(point.x() - half * 0.55, point.y() + half * 0.75),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == BARDICHE:
            # Бердыш — древко и широкое полукруглое лезвие
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            blade = QPolygonF([
                point,
                QPointF(point.x() - half * 0.4, point.y() + half * 0.5),
                QPointF(point.x() - half * 0.9, point.y() + half * 1.1),
                QPointF(point.x() - half * 0.2, point.y() + half * 0.9),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == HALBERD:
            # Алебарда — древко, топорик сбоку и копейный шип сверху
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, point)

            blade = QPolygonF([
                between(0.68),
                QPointF(point.x() - half * 0.6, point.y() + half * 0.7),
                QPointF(point.x() - half * 0.05, point.y() + half * 0.95),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

            painter.setPen(QPen(STEEL_COLOR, thick * 0.6, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(point, QPointF(point.x() + half * 0.3,
                                            point.y() - half * 0.3))

        elif weapon == CLEAVER:
            # Секач — короткая рукоять и широкое тяжёлое лезвие
            grip = between(0.3)
            painter.setPen(QPen(WOOD_COLOR, thick, Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(handle, grip)

            blade = QPolygonF([
                grip,
                QPointF(point.x(), point.y() - half * 0.25),
                QPointF(point.x() + half * 0.25, point.y() + half * 0.6),
                QPointF(grip.x() + half * 0.25, grip.y() + half * 0.6),
            ])
            painter.setBrush(STEEL_COLOR)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 14.0)))
            painter.drawPolygon(blade)

        elif weapon == MORNINGSTAR:
            # Шипастая палица — рукоять и большой шипастый шар
            painter.setPen(QPen(WOOD_COLOR, thick * 1.3, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, between(0.6))

            painter.setBrush(STONE_COLOR)
            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 16.0)))
            painter.drawEllipse(QRectF(point.x() - half * 0.4,
                                       point.y() - half * 0.4,
                                       half * 0.8, half * 0.8))

            painter.setPen(QPen(STONE_BORDER, max(1.0, size / 20.0),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(point.x(), point.y() - half * 0.4),
                             QPointF(point.x(), point.y() - half * 0.65))
            painter.drawLine(QPointF(point.x(), point.y() + half * 0.4),
                             QPointF(point.x(), point.y() + half * 0.65))
            painter.drawLine(QPointF(point.x() - half * 0.4, point.y()),
                             QPointF(point.x() - half * 0.65, point.y()))
            painter.drawLine(QPointF(point.x() + half * 0.4, point.y()),
                             QPointF(point.x() + half * 0.65, point.y()))

        elif weapon == FIREWEAPON:
            # Ракетница — ложа, ствол, затвор и прицел, спуск,
            # ракета в дульном срезе и лёгкая дульная вспышка
            grip = between(0.32)

            # деревянная ложа у рукоятки
            painter.setPen(QPen(WOOD_COLOR, thick * 1.2, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, grip)

            # ствол — толстая стальная труба
            painter.setPen(QPen(STEEL_COLOR, thick * 1.15, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(grip, point)

            # затворная ручка / окно на верхней стороне ствола
            bolt = between(0.58)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.5, size / 12.0),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(bolt, QPointF(bolt.x() - half * 0.14,
                                           bolt.y() - half * 0.18))

            # передняя мушка у дульного среза
            front = between(0.86)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.55, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(front, QPointF(front.x() - half * 0.10,
                                            front.y() - half * 0.24))

            # спусковая рукоятка у ложи (нижняя сторона)
            painter.setPen(QPen(WOOD_COLOR, thick * 0.8, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(grip, QPointF(grip.x() + half * 0.16,
                                           grip.y() + half * 0.22))

            # ракета, выглядывающая из ствола: корпус, наконечник и киль
            tip = QPointF(point.x() + half * 0.42, point.y() - half * 0.34)
            painter.setPen(QPen(QColor(210, 214, 222), thick * 0.8,
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(point, tip)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.5, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(tip, QPointF(tip.x() + half * 0.16,
                                          tip.y() + half * 0.22))
            painter.drawLine(tip, QPointF(tip.x() - half * 0.02,
                                          tip.y() + half * 0.30))

            # дульная вспышка — огненный ореол и искры у среза
            r = half * 0.45
            g = QRadialGradient(tip.x(), tip.y(), r)
            g.setColorAt(0.0, QColor(255, 245, 200))
            g.setColorAt(0.55, FIRE_COLOR)
            g.setColorAt(1.0, QColor(200, 80, 30, 0))
            painter.setBrush(g)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(tip.x() - r, tip.y() - r, 2 * r, 2 * r))
            for dx, dy in ((0.70, -0.20), (0.20, -0.75),
                           (0.60, 0.50), (-0.50, -0.30)):
                painter.setPen(QPen(QColor(160, 80, 30),
                                    max(1.0, size / 12.0),
                                    Qt.SolidLine, Qt.RoundCap))
                painter.drawLine(QPointF(tip.x(), tip.y()),
                                 QPointF(tip.x() + dx * half,
                                         tip.y() + dy * half))

        elif weapon == AUTOMATIC:
            # Автомат — ракетница на прикладе из досок: ствол, магазин
            # под ним и короткая дульная вспышка очереди
            grip = between(0.3)

            # деревянный приклад у рукоятки
            painter.setPen(QPen(WOOD_COLOR, thick * 1.2, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(handle, grip)

            # ствол — тонкая длинная труба
            painter.setPen(QPen(STEEL_COLOR, thick * 0.9, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(grip, point)

            # магазин — короб с патронами под стволом
            mag = between(0.55)
            painter.setPen(QPen(QColor(150, 156, 168), max(1.5, size / 12.0),
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(mag, QPointF(mag.x() - half * 0.05,
                                          mag.y() + half * 0.34))
            painter.drawLine(QPointF(mag.x() - half * 0.05,
                                     mag.y() + half * 0.34),
                             QPointF(mag.x() + half * 0.16,
                                     mag.y() + half * 0.32))

            # мушка у дульного среза
            front = between(0.86)
            painter.setPen(QPen(STEEL_COLOR, thick * 0.55, Qt.SolidLine,
                                Qt.RoundCap))
            painter.drawLine(front, QPointF(front.x() - half * 0.10,
                                            front.y() - half * 0.24))

            # дульная вспышка — короткий огненный ореол у среза
            r = half * 0.3
            g = QRadialGradient(point.x(), point.y(), r)
            g.setColorAt(0.0, QColor(255, 245, 200))
            g.setColorAt(0.55, FIRE_COLOR)
            g.setColorAt(1.0, QColor(200, 80, 30, 0))
            painter.setBrush(g)
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(point.x() - r, point.y() - r,
                                       2 * r, 2 * r))

        painter.restore()

    def draw_inventory_icon(self, painter, item, cx, cy, size):
        """
        Рисует иконку предмета из сумки.

        Для каждого предмета своя картинка: банан, рыба, бревно, оружие
        или готовое блюдо на тарелке.
        """
        if item == BANANA:
            self.draw_banana(painter, cx, cy, size)
        elif item == FISH:
            self.draw_fish(painter, cx, cy, size)
        elif item == LOG:
            self.draw_log(painter, cx, cy, size)
        elif item == STONE:
            self.draw_stone(painter, cx, cy, size)
        elif item == PLANKS:
            self.draw_planks(painter, cx, cy, size)
        elif item == ROPE:
            self.draw_rope(painter, cx, cy, size)
        elif item == CHARCOAL:
            self.draw_charcoal(painter, cx, cy, size)
        elif item == PATRON:
            self.draw_patron(painter, cx, cy, size)
        elif item == ORE_ITEM:
            self.draw_ore_icon(painter, cx, cy, size)
        elif item == INGOT:
            self.draw_ingot(painter, cx, cy, size)
        elif item == FURNACE_ITEM:
            self.draw_furnace_icon(painter, cx, cy, size)
        elif item == CHAINMAIL:
            self.draw_chainmail(painter, cx, cy, size)
        elif item == HELMET:
            self.draw_helmet(painter, cx, cy, size)
        elif item == ARROW:
            self.draw_arrow(painter, cx, cy, size)
        elif item == MAP:
            self.draw_map_icon(painter, cx, cy, size)
        elif item == FLARE_GUN:
            self.draw_weapon(painter, cx, cy, size, FIREWEAPON)
        elif item == TORCH:
            self.draw_torch(painter, cx, cy, size)
        elif item == FISHING_ROD:
            self.draw_fishing_rod(painter, cx, cy, size)
        elif item == NET:
            self.draw_net(painter, cx, cy, size)
        elif item == PADDLE:
            self.draw_paddle(painter, cx, cy, size)
        elif item == BANDAGE:
            self.draw_bandage(painter, cx, cy, size)
        elif item == FLARE:
            self.draw_flare(painter, cx, cy, size)
        elif item in CRAFT_HEAL:
            self.draw_medicine(painter, cx, cy, size, item)
        elif item in WEAPON_DAMAGE:
            self.draw_weapon(painter, cx, cy, size, item)
        elif item in DISH_HEAL:
            self.draw_dish(painter, cx, cy, size, item)

    def draw_flare(self, painter, cx, cy, size):
        """Сигнальный факел: палка с ярким огнём и искрами."""
        painter.save()

        # палка
        painter.setPen(QPen(QColor(150, 110, 70), max(1.0, size / 9.0)))
        painter.drawLine(QPointF(cx, cy + size * 0.5),
                         QPointF(cx, cy - size * 0.1))

        # пламя
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(230, 120, 40))
        painter.drawEllipse(QRectF(cx - size * 0.22, cy - size * 0.45,
                                   size * 0.44, size * 0.5))
        painter.setBrush(QColor(250, 210, 90))
        painter.drawEllipse(QRectF(cx - size * 0.12, cy - size * 0.33,
                                   size * 0.24, size * 0.3))

        # искры
        painter.setPen(QPen(QColor(255, 220, 120), max(1.0, size / 18.0)))
        for dx, dy in ((-0.3, -0.42), (0.3, -0.46), (0.0, -0.58)):
            painter.drawLine(QPointF(cx + dx * size, cy + dy * size),
                             QPointF(cx + (dx + 0.05) * size,
                                     cy + (dy - 0.09) * size))

        painter.restore()

    def draw_log(self, painter, cx, cy, size):
        """
        Рисует бревно — коричневый кругляш со светлым срезом на торце.

        (cx, cy) — центр бревна, size — его длина в пикселях.
        """
        painter.save()

        half = size / 2.0
        body = QRectF(cx - half, cy - size * 0.22, size, size * 0.44)

        painter.setBrush(LOG_COLOR)
        painter.setPen(QPen(LOG_BORDER, max(1.0, size / 12.0)))
        painter.drawRect(body)

        # Светлый срез дерева на правом торце
        painter.setBrush(QColor(196, 160, 108))
        painter.drawEllipse(QRectF(cx + half - size * 0.2, cy - size * 0.22,
                                   size * 0.2, size * 0.44))

        painter.restore()

    def draw_stone(self, painter, cx, cy, size):
        """
        Рисует камень — серый многоугольник с тёмной обводкой.

        (cx, cy) — центр камня, size — его размер в пикселях.
        Камни берут из расколотых скал и в мастерской (K) мастерят оружие.
        """
        painter.save()

        half = size / 2.0
        stone = QPolygonF([
            QPointF(cx - half * 0.9, cy + half * 0.5),
            QPointF(cx - half * 0.5, cy - half * 0.7),
            QPointF(cx + half * 0.4, cy - half * 0.9),
            QPointF(cx + half * 0.9, cy + half * 0.2),
            QPointF(cx + half * 0.2, cy + half * 0.8),
        ])

        painter.setBrush(STONE_COLOR)
        painter.setPen(QPen(STONE_BORDER, max(1.0, size / 12.0)))
        painter.drawPolygon(stone)

        painter.restore()

    # -----------------------------------------------------------------
    # Предметы мастерской, которые не оружие: материалы и инструменты
    # -----------------------------------------------------------------
    def draw_planks(self, painter, cx, cy, size):
        """Рисует доски — стопку ровных досок."""
        painter.save()

        board = size * 0.24
        painter.setBrush(LOG_COLOR)
        painter.setPen(QPen(LOG_BORDER, max(1.0, size / 14.0)))
        for i in (-1, 0, 1):
            painter.drawRect(QRectF(cx - size * 0.4,
                                    cy + i * board * 1.15 - board / 2,
                                    size * 0.8, board))

        painter.restore()

    def draw_rope(self, painter, cx, cy, size):
        """Рисует моток верёвки — кольцо с выпущенным концом."""
        painter.save()

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(196, 164, 96), max(2.0, size / 9.0)))
        r = size * 0.32
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.drawLine(QPointF(cx + r * 0.6, cy + r * 0.6),
                         QPointF(cx + r * 1.15, cy + r * 1.15))

        painter.restore()

    def draw_charcoal(self, painter, cx, cy, size):
        """Рисует уголь — тёмный кусок с блеском."""
        painter.save()

        half = size / 2.0
        chunk = QPolygonF([
            QPointF(cx - half * 0.8, cy + half * 0.4),
            QPointF(cx - half * 0.3, cy - half * 0.7),
            QPointF(cx + half * 0.6, cy - half * 0.5),
            QPointF(cx + half * 0.8, cy + half * 0.6),
        ])
        painter.setBrush(QColor(46, 46, 52))
        painter.setPen(QPen(QColor(20, 20, 24), max(1.0, size / 12.0)))
        painter.drawPolygon(chunk)

        painter.setPen(QPen(QColor(150, 150, 160), max(1.0, size / 16.0)))
        painter.drawLine(QPointF(cx - half * 0.2, cy),
                         QPointF(cx + half * 0.2, cy - half * 0.25))

        painter.restore()

    def draw_patron(self, painter, cx, cy, size):
        """
        Рисует патрон — боезапас ракетницы: латунная гильза с пулей.

        Мастерят из угля (порох) и камня (гильза) в мастерской (K);
        каждый патрон тратится на один выстрел (клавиша X).
        (cx, cy) — центр иконки, size — её размер в пикселях.
        """
        painter.save()

        half_w = size * 0.18
        case_top = cy - size * 0.02
        case_bottom = cy + size * 0.46

        # Гильза — латунный ствол
        painter.setPen(QPen(QColor(150, 112, 34), max(1.0, size / 16.0)))
        painter.setBrush(QColor(214, 178, 90))
        painter.drawRoundedRect(
            QRectF(cx - half_w, case_top, half_w * 2,
                   case_bottom - case_top),
            size * 0.04, size * 0.04)

        # Блик по гильзе
        painter.setPen(QPen(QColor(240, 220, 150), max(1.0, size / 22.0)))
        painter.drawLine(QPointF(cx - half_w * 0.45, case_top + size * 0.06),
                         QPointF(cx - half_w * 0.45,
                                 case_bottom - size * 0.12))

        # Ободок у основания гильзы (флюсер)
        painter.setPen(QPen(QColor(150, 112, 34), max(1.0, size / 18.0)))
        painter.setBrush(QColor(190, 152, 66))
        painter.drawRect(QRectF(cx - half_w - size * 0.05,
                                case_bottom - size * 0.14,
                                half_w * 2 + size * 0.1, size * 0.14))

        # Пуля: цилиндрическая шейка и заострённый наконечник (огива)
        cyl_top = case_top - size * 0.16
        tip_y = case_top - size * 0.46
        bullet = QPainterPath()
        bullet.moveTo(QPointF(cx - half_w, case_top))
        bullet.lineTo(QPointF(cx - half_w, cyl_top))
        bullet.quadTo(QPointF(cx - half_w * 0.5, cyl_top - size * 0.2),
                      QPointF(cx, tip_y))
        bullet.quadTo(QPointF(cx + half_w * 0.5, cyl_top - size * 0.2),
                      QPointF(cx + half_w, cyl_top))
        bullet.lineTo(QPointF(cx + half_w, case_top))
        bullet.closeSubpath()

        painter.setPen(QPen(QColor(150, 100, 55), max(1.0, size / 16.0)))
        painter.setBrush(QColor(210, 150, 95))
        painter.drawPath(bullet)

        # Блик на пуле
        painter.setPen(QPen(QColor(245, 210, 170), max(1.0, size / 22.0)))
        painter.drawLine(QPointF(cx - half_w * 0.4, cyl_top + size * 0.02),
                         QPointF(cx - half_w * 0.4, case_top - size * 0.05))

        painter.restore()

    def draw_ore_icon(self, painter, cx, cy, size):
        """
        Рисует руду — камень с сине-голубыми кристаллами.

        Руду выбивают киркой из жил в пещерах; (cx, cy) — центр иконки,
        size — её размер в пикселях.
        """
        painter.save()

        half = size / 2.0
        rock = QPolygonF([
            QPointF(cx - half * 0.85, cy + half * 0.55),
            QPointF(cx - half * 0.5, cy - half * 0.4),
            QPointF(cx + half * 0.15, cy - half * 0.7),
            QPointF(cx + half * 0.8, cy - half * 0.1),
            QPointF(cx + half * 0.6, cy + half * 0.6),
            QPointF(cx - half * 0.2, cy + half * 0.75),
        ])
        painter.setBrush(QColor(84, 88, 104))
        painter.setPen(QPen(QColor(44, 46, 58), max(1.0, size / 14.0)))
        painter.drawPolygon(rock)

        painter.setPen(Qt.NoPen)
        for dx, dy, w, h in ((-0.32, -0.4, 0.22, 0.55), (0.02, -0.55, 0.26, 0.7),
                             (0.3, -0.2, 0.18, 0.42)):
            tip = QPointF(cx + (dx + w / 2) * size, cy + dy * size)
            base_l = QPointF(cx + dx * size, cy + (dy + h) * size)
            base_r = QPointF(cx + (dx + w) * size, cy + (dy + h) * size)
            painter.setBrush(QColor(96, 200, 235))
            painter.drawPolygon(QPolygonF([tip, base_l, base_r]))
            painter.setBrush(QColor(190, 240, 255))
            painter.drawEllipse(
                QPointF(cx + (dx + w / 2) * size, cy + (dy + h * 0.45) * size),
                size * 0.04, size * 0.08)

        painter.restore()

    def draw_ingot(self, painter, cx, cy, size):
        """
        Рисует слиток — металлическую трапецию с бликом.

        Слитки плавят у печи из руды; (cx, cy) — центр иконки,
        size — её размер в пикселях.
        """
        painter.save()

        half = size / 2.0
        bar = QPolygonF([
            QPointF(cx - half * 0.75, cy + half * 0.4),
            QPointF(cx - half * 0.55, cy - half * 0.25),
            QPointF(cx + half * 0.55, cy - half * 0.25),
            QPointF(cx + half * 0.75, cy + half * 0.4),
        ])
        painter.setBrush(STEEL_COLOR)
        painter.setPen(QPen(QColor(120, 126, 138), max(1.0, size / 14.0)))
        painter.drawPolygon(bar)

        painter.setPen(QPen(QColor(245, 248, 252), max(1.0, size / 16.0)))
        painter.drawLine(QPointF(cx - half * 0.42, cy - half * 0.02),
                         QPointF(cx + half * 0.45, cy - half * 0.02))

        painter.restore()

    def draw_map_icon(self, painter, cx, cy, size):
        """
        Рисует карту — пергамент с береговой линией, пунктирным
        маршрутом и красным крестом клада.

        (cx, cy) — центр иконки, size — её размер в пикселях.
        """
        painter.save()

        half = size / 2.0
        left = cx - size * 0.42
        top = cy - size * 0.33
        width = size * 0.84
        height = size * 0.66

        # Пергамент с обводкой
        painter.setBrush(QColor(238, 222, 170))
        painter.setPen(QPen(QColor(140, 110, 60), max(1.0, size / 12.0)))
        painter.drawRect(QRectF(left, top, width, height))

        # Сгиб пергамента
        painter.setPen(QPen(QColor(196, 172, 116), max(1.0, size / 18.0)))
        painter.drawLine(QPointF(cx - size * 0.08, top),
                         QPointF(cx - size * 0.08, top + height))

        # Береговая линия — волнистый штрих слева
        coast = QPainterPath(QPointF(left + width * 0.12, top + height * 0.18))
        coast.cubicTo(QPointF(left + width * 0.38, top + height * 0.3),
                      QPointF(left + width * 0.18, top + height * 0.55),
                      QPointF(left + width * 0.4, top + height * 0.75))
        painter.setPen(QPen(QColor(120, 150, 90), max(1.0, size / 16.0)))
        painter.drawPath(coast)

        # Пунктирный маршрут к кладу
        painter.setPen(QPen(QColor(140, 110, 60), max(1.0, size / 18.0),
                            Qt.DashLine))
        painter.drawLine(QPointF(left + width * 0.3, top + height * 0.78),
                         QPointF(left + width * 0.82, top + height * 0.3))

        # Красный крест клада
        cross_x = left + width * 0.84
        cross_y = top + height * 0.28
        painter.setPen(QPen(QColor(190, 60, 50), max(2.0, size / 9.0),
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cross_x - size * 0.07, cross_y - size * 0.07),
                         QPointF(cross_x + size * 0.07, cross_y + size * 0.07))
        painter.drawLine(QPointF(cross_x - size * 0.07, cross_y + size * 0.07),
                         QPointF(cross_x + size * 0.07, cross_y - size * 0.07))

        painter.restore()

    def draw_furnace_icon(self, painter, cx, cy, size):
        """
        Рисует печь — кирпичный короб с аркой топки.

        Печь ставят на землю и плавят у неё руду; (cx, cy) — центр иконки,
        size — её размер в пикселях.
        """
        painter.save()

        width, height = size * 0.85, size * 0.8
        top = cy - height / 2 + size * 0.06
        painter.setBrush(QColor(122, 82, 58))
        painter.setPen(QPen(QColor(62, 40, 28), max(1.5, size / 12.0)))
        painter.drawRect(QRectF(cx - width / 2, top, width, height))

        painter.setPen(QPen(QColor(96, 62, 40), max(1.0, size / 18.0)))
        for part in (1, 2):
            line_y = top + part * height / 3
            painter.drawLine(QPointF(cx - width / 2, line_y),
                             QPointF(cx + width / 2, line_y))

        painter.setBrush(QColor(30, 22, 20))
        painter.setPen(QPen(QColor(62, 40, 28), max(1.0, size / 14.0)))
        painter.drawEllipse(QRectF(cx - size * 0.2, cy + size * 0.02,
                                   size * 0.4, size * 0.4))

        painter.restore()

    def draw_helmet(self, painter, cx, cy, size):
        """
        Рисует шлем — стальной колпак с наносником.

        Шлем смягчает удары вместе с кольчугой; (cx, cy) — центр иконки,
        size — её размер в пикселях.
        """
        painter.save()

        painter.setBrush(STEEL_COLOR)
        painter.setPen(QPen(QColor(120, 126, 138), max(1.0, size / 14.0)))
        painter.drawPie(QRectF(cx - size * 0.35, cy - size * 0.3,
                               size * 0.7, size * 0.7), 0, 180 * 16)
        painter.drawRect(QRectF(cx - size * 0.35, cy + size * 0.05,
                                size * 0.7, size * 0.12))
        # Наносник
        painter.drawRect(QRectF(cx - size * 0.05, cy + size * 0.05,
                                size * 0.1, size * 0.3))

        painter.restore()

    def draw_arrow(self, painter, cx, cy, size):
        """
        Рисует стрелу — древко с наконечником и оперением.

        Стрелы — боезапас лука; (cx, cy) — центр иконки, size — её
        размер в пикселях.
        """
        painter.save()

        painter.setPen(QPen(WOOD_COLOR, max(1.5, size / 12.0), Qt.SolidLine,
                            Qt.RoundCap))
        painter.drawLine(QPointF(cx - size * 0.35, cy + size * 0.35),
                         QPointF(cx + size * 0.3, cy - size * 0.3))

        # Наконечник
        painter.setBrush(STEEL_COLOR)
        painter.setPen(QPen(QColor(150, 156, 168), max(1.0, size / 16.0)))
        painter.drawPolygon(QPolygonF([
            QPointF(cx + size * 0.3, cy - size * 0.3),
            QPointF(cx + size * 0.14, cy - size * 0.36),
            QPointF(cx + size * 0.24, cy - size * 0.14),
        ]))

        # Оперение
        painter.setPen(QPen(QColor(200, 60, 50), max(1.5, size / 14.0),
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - size * 0.35, cy + size * 0.35),
                         QPointF(cx - size * 0.2, cy + size * 0.28))
        painter.drawLine(QPointF(cx - size * 0.35, cy + size * 0.35),
                         QPointF(cx - size * 0.28, cy + size * 0.2))

        painter.restore()

    def draw_chainmail(self, painter, cx, cy, size):
        """
        Рисует кольчугу — металлическую рубашку с кольчужным плетением.

        Кольчуга смягчает удары, пока висит в сумке; (cx, cy) — центр
        иконки, size — её размер в пикселях.
        """
        painter.save()

        half = size / 2.0
        shirt = QPolygonF([
            QPointF(cx - half * 0.5, cy - half * 0.55),
            QPointF(cx + half * 0.5, cy - half * 0.55),
            QPointF(cx + half * 0.85, cy - half * 0.05),
            QPointF(cx + half * 0.5, cy + half * 0.25),
            QPointF(cx + half * 0.42, cy + half * 0.75),
            QPointF(cx - half * 0.42, cy + half * 0.75),
            QPointF(cx - half * 0.5, cy + half * 0.25),
            QPointF(cx - half * 0.85, cy - half * 0.05),
        ])
        painter.setBrush(QColor(152, 160, 174))
        painter.setPen(QPen(QColor(84, 90, 102), max(1.0, size / 12.0)))
        painter.drawPolygon(shirt)

        # кольчужное плетение — ряды колец
        painter.setPen(QPen(QColor(102, 108, 122), max(1.0, size / 18.0)))
        step = size * 0.16
        row_y = cy - half * 0.3
        while row_y < cy + half * 0.7:
            painter.drawLine(QPointF(cx - half * 0.42, row_y),
                             QPointF(cx + half * 0.42, row_y))
            row_y += step

        painter.restore()

    def draw_torch(self, painter, cx, cy, size):
        """Рисует факел — палка с горящим огоньком на конце."""
        painter.save()

        painter.setPen(QPen(WOOD_COLOR, max(3.0, size / 7.0), Qt.SolidLine,
                            Qt.RoundCap))
        painter.drawLine(QPointF(cx - size * 0.2, cy + size * 0.4),
                         QPointF(cx + size * 0.15, cy - size * 0.15))

        painter.setBrush(QColor(240, 150, 40))
        painter.setPen(QPen(QColor(180, 80, 20), max(1.0, size / 14.0)))
        painter.drawEllipse(QRectF(cx + size * 0.02, cy - size * 0.45,
                                   size * 0.4, size * 0.45))

        painter.restore()

    def draw_net(self, painter, cx, cy, size):
        """Рисует рыболовную сеть — квадратную петлю с клетками."""
        painter.save()

        half = size / 2.0
        step = half / 2.0
        painter.setPen(QPen(QColor(196, 164, 96), max(1.0, size / 14.0)))
        for i in (-1, 0, 1):
            painter.drawLine(QPointF(cx + i * step, cy - half),
                             QPointF(cx + i * step, cy + half))
            painter.drawLine(QPointF(cx - half, cy + i * step),
                             QPointF(cx + half, cy + i * step))

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(150, 118, 66), max(1.5, size / 9.0)))
        painter.drawRect(QRectF(cx - half, cy - half, size, size))

        painter.restore()

    def draw_paddle(self, painter, cx, cy, size):
        """Рисует весло — длинное древко и лопатку на конце."""
        painter.save()

        handle = QPointF(cx - size * 0.35, cy - size * 0.4)
        tip = QPointF(cx + size * 0.3, cy + size * 0.3)
        painter.setPen(QPen(WOOD_COLOR, max(2.0, size / 8.0), Qt.SolidLine,
                            Qt.RoundCap))
        painter.drawLine(handle, tip)

        blade = QPolygonF([
            QPointF(cx + size * 0.15, cy + size * 0.2),
            QPointF(cx + size * 0.45, cy + size * 0.35),
            QPointF(cx + size * 0.45, cy + size * 0.55),
            QPointF(cx + size * 0.15, cy + size * 0.5),
        ])
        painter.setBrush(QColor(170, 124, 72))
        painter.setPen(QPen(QColor(110, 80, 44), max(1.0, size / 14.0)))
        painter.drawPolygon(blade)

        painter.restore()

    def draw_bandage(self, painter, cx, cy, size):
        """Рисует бинт — белую перевязку с красным крестом."""
        painter.save()

        painter.setBrush(QColor(238, 238, 232))
        painter.setPen(QPen(QColor(170, 170, 168), max(1.0, size / 12.0)))
        painter.drawRect(QRectF(cx - size * 0.4, cy - size * 0.3,
                                size * 0.8, size * 0.6))

        painter.setPen(QPen(QColor(190, 60, 50), max(2.0, size / 6.0),
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(cx - size * 0.15, cy),
                         QPointF(cx + size * 0.15, cy))
        painter.drawLine(QPointF(cx, cy - size * 0.15),
                         QPointF(cx, cy + size * 0.15))

        painter.restore()

    def draw_medicine(self, painter, cx, cy, size, item):
        """
        Рисует снадобье: бинт, лечебный отвар или аптечку.

        Бинт — собственная иконка, остальные — флакон/аптечка с крестом,
        чтобы было видно, что предмет лечит (клавиша E).
        """
        if item == BANDAGE:
            self.draw_bandage(painter, cx, cy, size)
            return

        painter.save()

        half = size / 2.0
        cross = QColor(190, 60, 50)
        thick = max(1.5, size / 12.0)

        if item == FIRST_AID:
            # Аптечка — жёлтый чемоданчик с крестом
            painter.setBrush(QColor(232, 216, 120))
            painter.setPen(QPen(QColor(140, 124, 60), thick))
            painter.drawRect(QRectF(cx - half * 0.85, cy - half * 0.55,
                                    size * 0.85, size * 0.75))
            painter.setPen(QPen(cross, max(2.0, size / 7.0), Qt.SolidLine,
                                Qt.RoundCap))
        else:
            # Отвар — флакон с тёмным содержимым
            painter.setBrush(QColor(120, 90, 60))
            painter.setPen(QPen(QColor(70, 52, 34), thick))
            painter.drawRect(QRectF(cx - half * 0.45, cy - half * 0.15,
                                    size * 0.45, half * 0.9))
            painter.setPen(QPen(QColor(120, 96, 56), max(1.5, size / 10.0)))
            painter.drawLine(QPointF(cx, cy - half * 0.55),
                             QPointF(cx, cy - half * 0.15))

        painter.drawLine(QPointF(cx - half * 0.3, cy + half * 0.1),
                         QPointF(cx + half * 0.3, cy + half * 0.1))
        painter.drawLine(QPointF(cx, cy - half * 0.1),
                         QPointF(cx, cy + half * 0.3))

        painter.restore()

    def draw_fishing_rod(self, painter, cx, cy, size):
        """Рисует удочку — удилище, леска и крючок."""
        painter.save()

        painter.setPen(QPen(WOOD_COLOR, max(2.0, size / 9.0), Qt.SolidLine,
                            Qt.RoundCap))
        painter.drawLine(QPointF(cx - size * 0.4, cy + size * 0.3),
                         QPointF(cx + size * 0.4, cy - size * 0.35))

        painter.setPen(QPen(QColor(220, 230, 240), max(1.0, size / 16.0)))
        painter.drawLine(QPointF(cx + size * 0.4, cy - size * 0.35),
                         QPointF(cx + size * 0.25, cy + size * 0.4))

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(STONE_BORDER, max(1.0, size / 14.0)))
        painter.drawEllipse(QRectF(cx + size * 0.15, cy + size * 0.3,
                                   size * 0.2, size * 0.2))

        painter.restore()

    def draw_map(self, painter):
        """
        Рисует развёрнутую карту: окрестности человечка целиком.

        Карта чертит берега и леса вокруг человечка, отмечает лагерь
        с кострём, входы в гроты и красным — пиратов. В пещере вместо
        архипелага рисуется сам грот: пол, стены и твари, что по нему
        бродят. Метки сокровищ на карте не отмечают — за ними идут
        ногами, иначе охота за кладом превратилась бы в чек-лист.
        """
        painter.save()

        tile = MAP_TILE
        width = MAP_VIEW_COLS * tile
        height = MAP_VIEW_ROWS * tile
        left = ((VIEW_COLS * TILE_SIZE) - width) // 2
        top = (VIEW_ROWS * TILE_SIZE - height) // 2
        row0 = self.player_row - MAP_VIEW_ROWS // 2
        col0 = self.player_col - MAP_VIEW_COLS // 2

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(14, 18, 26, 224))
        painter.drawRect(left - 10, top - 28, width + 20, height + 58)

        for dr in range(MAP_VIEW_ROWS):
            for dc in range(MAP_VIEW_COLS):
                row, col = row0 + dr, col0 + dc
                if not map_inside(self.world, row, col):
                    continue
                kind = self.world[row][col]
                color = TILE_COLORS.get(kind, WATER)
                if kind in (WATER, RAFT):
                    color = QColor(40, 78, 136)
                painter.setBrush(color)
                painter.drawRect(left + dc * tile, top + dr * tile,
                                 tile, tile)

        def mark(row, col, color, radius):
            """Кружок-метка на клетке карты (в пределах окна карты)."""
            mx = left + (col - col0) * tile + tile // 2
            my = top + (row - row0) * tile + tile // 2
            if left <= mx <= left + width and top <= my <= top + height:
                painter.setBrush(color)
                painter.drawEllipse(QPoint(mx, my), radius, radius)

        # Лагерь с костром — оранжевая метка, хижины деревни — домики
        for dr in range(MAP_VIEW_ROWS):
            for dc in range(MAP_VIEW_COLS):
                row, col = row0 + dr, col0 + dc
                if not map_inside(self.world, row, col):
                    continue
                kind = self.world[row][col]
                if kind == FIRE:
                    mark(row, col, QColor(255, 170, 60), 3)
                elif kind == HUT:
                    # Домик: квадратик с треугольной крышей
                    hx = left + (col - col0) * tile
                    hy = top + (row - row0) * tile
                    painter.setPen(QPen(QColor(96, 68, 40), 1))
                    painter.setBrush(QColor(238, 222, 170))
                    painter.drawRect(QRectF(hx + 1, hy + 3, tile - 2,
                                            tile - 4))
                    painter.setBrush(QColor(196, 160, 84))
                    painter.drawPolygon(QPolygonF([
                        QPointF(hx, hy + 3),
                        QPointF(hx + tile, hy + 3),
                        QPointF(hx + tile / 2, hy - 1),
                    ]))

        for pirate in self.pirates:
            mark(pirate["row"], pirate["col"], PIRATE_BODY, 3)

        # Плот ждёт у берега — отметим, чтобы не потерять
        if self.raft_spot is not None:
            mark(self.raft_spot[0], self.raft_spot[1], WOOD_COLOR, 3)

        # Остальные пещеры отмечены тёмной точкой у входа
        for cave in self.caves:
            if cave.get("boss", {}).get("kind") == "guard":
                continue
            mark(cave["mouth"][0], cave["mouth"][1],
                 QColor(30, 26, 40), 2)

        # Компас в правом верхнем углу карты: куда север, юг, запад и восток
        compass_x = left + width - 16
        compass_y = top - 18
        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 8, QFont.Bold))
        painter.drawEllipse(QPoint(compass_x, compass_y), 11, 11)
        painter.drawLine(QPoint(compass_x, compass_y - 7),
                         QPoint(compass_x, compass_y - 1))
        painter.drawText(QRectF(compass_x - 8, compass_y - 24, 16, 12),
                         Qt.AlignCenter, "N")
        painter.drawText(QRectF(compass_x - 8, compass_y + 12, 16, 12),
                         Qt.AlignCenter, "S")
        painter.drawText(QRectF(compass_x - 26, compass_y - 6, 16, 12),
                         Qt.AlignRight | Qt.AlignVCenter, "W")
        painter.drawText(QRectF(compass_x + 10, compass_y - 6, 16, 12),
                         Qt.AlignLeft | Qt.AlignVCenter, "E")

        # Пещера Стража отмечена на карте черепом: туда идут за
        # сигнальной ракетницей
        for cave in self.caves:
            if cave.get("boss", {}).get("kind") != "guard":
                continue
            for row, col in cave["cells"]:
                mx = left + (col - col0) * tile + tile // 2
                my = top + (row - row0) * tile + tile // 2
                if not (left <= mx <= left + width
                        and top <= my <= top + height):
                    continue
                painter.setPen(QPen(QColor(30, 26, 34), 1))
                painter.setBrush(QColor(240, 238, 244))
                painter.drawEllipse(QPoint(mx, my - 1), 3, 3)
                painter.setBrush(QColor(30, 26, 34))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(QPoint(mx - 1, my - 2), 1, 1)
                painter.drawEllipse(QPoint(mx + 1, my - 2), 1, 1)
                painter.drawRect(mx - 1, my + 1, 3, 1)

        # Человечек — жёлтая метка с зубцом по направлению взгляда
        px = left + (self.player_col - col0) * tile + tile // 2
        py = top + (self.player_row - row0) * tile + tile // 2
        drow, dcol = self.facing
        painter.setPen(QPen(PLAYER_LINE, 1))
        painter.setBrush(PLAYER_BODY)
        painter.drawEllipse(QPoint(px, py), 4, 4)
        painter.setPen(QPen(PLAYER_LINE, 2, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPoint(px + dcol * 4, py + drow * 4),
                         QPoint(px + dcol * 7, py + drow * 7))

        painter.setPen(QPen(COLOR_TITLE))
        painter.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
        title = "Карта грота" if self.in_cave else "Карта архипелага"
        painter.drawText(QRectF(left - 10, top - 27, width + 20, 20),
                         Qt.AlignCenter, title)

        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 9))
        painter.drawText(QRectF(left - 10, top + height + 6, width + 20, 16),
                         Qt.AlignCenter,
                         "● вы   ● пираты   ● лагерь   ● пещеры   "
                         "☠ Страж   ⌂ деревня   ● плот   M — убрать")

        painter.restore()

    def draw_hotbar(self, painter):
        """
        Рисует панель быстрого доступа — как в Minecraft.

        Девять слотов лежат по центру у нижнего края карты: выбранный слот
        обведён белой рамкой, в углу слота видно число предметов и подсказку
        с номером слота, а над панелью всплывает название выбранного
        предмета. Пустые слоты остаются рамками — по ним видно, сколько
        места в панели ещё свободно.
        """
        painter.save()

        left, top, size, step = self.hotbar_layout()
        width = HOTBAR_SLOTS * step - HOTBAR_STEP
        items = self.hotbar_items()
        selected = self.hotbar_selected()

        # Подложка панели с тёмной рамкой, как у хотбара в Minecraft
        painter.setPen(QPen(COLOR_HOTBAR_BORDER, 2))
        painter.setBrush(COLOR_HOTBAR_BG)
        painter.drawRect(left - 6, top - 6, width + 12, size + 12)

        for index in range(HOTBAR_SLOTS):
            x = left + index * step

            painter.setPen(QPen(COLOR_HOTBAR_BORDER, 1))
            painter.setBrush(COLOR_HOTBAR_SLOT_FULL if index < len(items)
                             else COLOR_HOTBAR_SLOT)
            painter.drawRect(x, top, size, size)

            # Номер слота: подсказка, какой клавишей его выбрать
            painter.setPen(QPen(COLOR_HOTBAR_NUMBER))
            painter.setFont(QFont("DejaVu Sans", 7))
            painter.drawText(QRectF(x, top + 1, size - 3, 10),
                             Qt.AlignRight, str(index + 1))

            if index >= len(items):
                continue

            item = items[index]
            self.draw_inventory_icon(painter, item, x + size / 2.0,
                                     top + size / 2.0, size * 0.62)

            # Число предметов в слоте — как счётчик в углу слота Minecraft
            count = self.inventory.get(item, 0)
            if count > 1:
                painter.setPen(QPen(COLOR_TEXT))
                painter.setFont(QFont("DejaVu Sans", 8, QFont.Bold))
                painter.drawText(QRectF(x, top + size - 15, size - 4, 14),
                                 Qt.AlignRight, str(count))

            # Выбранный слот обведён белой рамкой
            if index == selected:
                painter.setPen(QPen(COLOR_HOTBAR_FRAME, 3))
                painter.setBrush(Qt.NoBrush)
                painter.drawRect(x - 2, top - 2, size + 4, size + 4)

        # Сердца и окорочка — как в Minecraft: десять сердец слева
        # (каждое по 10 здоровья) и десять окорочков справа (каждый
        # по 10 сытости). Пустые иконки темные, недоеденные наполовину.
        # Шкалы опыта нет — прогресс в игре меряют находки, а не очки.
        icon = 16
        gap = 2
        row_y = top - 47
        for i in range(10):
            ratio = min(max(self.health - i * 10, 0), 10) / 10.0
            self.draw_heart_icon(painter, left + 2 + i * (icon + gap),
                                 row_y, icon, ratio)
        hunger_w = 10 * (icon + gap) - gap
        for i in range(10):
            ratio = min(max(self.hunger - i * 10, 0), 10) / 10.0
            self.draw_hunger_icon(painter,
                                  left + width - 2 - hunger_w
                                  + i * (icon + gap),
                                  row_y, icon, ratio)

        # Название выбранного предмета всплывает над панелью
        painter.setFont(QFont("DejaVu Sans", 10, QFont.Bold))
        painter.setPen(QPen(COLOR_HOTBAR_FRAME))
        painter.drawText(QRectF(left - 6, top - 26, width + 12, 18),
                         Qt.AlignCenter, self.hotbar_title())

        painter.restore()

    def list_window(self, selected, total, capacity):
        """
        Первый видимый ряд длинного списка, чтобы выделение было видно.

        Рецептов и предметов в игре стало так много, что все они не помещаются
        на карту целиком: список показывается окном из capacity строк, а
        выбранная строка всегда держится внутри него — список прокручивается.
        """
        if total <= capacity:
            return 0
        first = selected - capacity // 2
        return max(0, min(first, total - capacity))

    def draw_scroll_marks(self, painter, first, capacity, total):
        """Помечает справа, что список длиннее экрана и что в нём ещё есть."""
        if total <= capacity:
            return

        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 9))
        right = (VIEW_COLS * TILE_SIZE) - 210

        if first > 0:
            painter.drawText(QPoint(right, 92), f"↑ ещё {first} выше")

        rest = total - first - capacity
        if rest > 0:
            painter.drawText(QPoint(right, VIEW_ROWS * TILE_SIZE - 8),
                             f"↓ ещё {rest} ниже")

    def draw_inventory(self, painter):
        """
        Рисует большую сумку поверх карты (клавиша I).

        В списке видно каждый предмет, сколько его и что он даёт, а выбранную
        строку можно использовать (E или Enter). Карта за сумкой темнеет,
        но игра при этом не останавливается.
        """
        painter.save()

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(10, 12, 18, 215))
        painter.drawRect(0, 0, (VIEW_COLS * TILE_SIZE), VIEW_ROWS * TILE_SIZE)

        painter.setPen(QPen(COLOR_TITLE))
        painter.setFont(QFont("DejaVu Sans", 13, QFont.Bold))
        painter.drawText(QPoint(30, 44),
                         f"СУМКА ЧЕЛОВЕЧКА — {len(self.inventory_order())}"
                         f"/{INVENTORY_SLOTS}")

        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 9))
        painter.drawText(QPoint(30, 64),
                         "← → или A D — выбрать, 1..9 — слот, "
                         "E или Enter — использовать, I — закрыть")

        items = self.inventory_order()
        if not items:
            painter.setPen(QPen(COLOR_TEXT))
            painter.setFont(QFont("DejaVu Sans", 11))
            painter.drawText(QPoint(30, 100),
                             "Сумка пуста: предметы подбираются шагом "
                             "по клетке.")
        else:
            selected = self.inv_cursor % len(items)
            top = 100
            row_h = 26
            capacity = max(1, (VIEW_ROWS * TILE_SIZE - top - row_h) // row_h)
            first = self.list_window(selected, len(items), capacity)

            for index, item in enumerate(items[first:first + capacity],
                                          start=first):
                y = top + (index - first) * row_h

                if index == selected:
                    painter.setPen(QPen(COLOR_SLOT, 1))
                    painter.setBrush(COLOR_SLOT_BG)
                    painter.drawRect(24, y - 18, (VIEW_COLS * TILE_SIZE) - 48, 24)

                self.draw_inventory_icon(painter, item, 40, y - 6, 18)

                painter.setPen(QPen(COLOR_MESSAGE if index == selected
                                    else COLOR_TEXT))
                painter.setFont(QFont("DejaVu Sans", 11))
                painter.drawText(QPoint(60, y),
                                 f"{item} — {self.inventory.get(item, 0)}")

                painter.setPen(QPen(COLOR_HINT))
                painter.setFont(QFont("DejaVu Sans", 9))
                painter.drawText(QPoint(330, y), self.item_hint(item))

            self.draw_scroll_marks(painter, first, capacity, len(items))

        painter.restore()

    def draw_craft(self, painter):
        """
        Рисует мастерскую поверх карты (клавиша K).

        В списке видно каждый рецепт: что получится, из чего и какой у него
        урон. Доступные рецепты подсвечены зелёным, недоступные — красным,
        а выбранную строку можно смастерить (E или Enter). Карта за окном
        темнеет, но игра не останавливается.
        """
        painter.save()

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(10, 12, 18, 215))
        painter.drawRect(0, 0, (VIEW_COLS * TILE_SIZE), VIEW_ROWS * TILE_SIZE)

        painter.setPen(QPen(COLOR_TITLE))
        painter.setFont(QFont("DejaVu Sans", 13, QFont.Bold))
        painter.drawText(QPoint(30, 44),
                         f"МАСТЕРСКАЯ — рецептов {len(CRAFT_RECIPES)}, "
                         f"смастерено {self.crafted}")

        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 9))
        painter.drawText(QPoint(30, 64),
                         "↑ ↓ — выбрать рецепт, 1..9 — сразу нужный, "
                         "E или Enter — смастерить, K — закрыть")

        if not CRAFT_RECIPES:
            painter.restore()
            return

        selected = self.craft_index % len(CRAFT_RECIPES)
        top = 100
        row_h = 30
        header_h = 20
        # Окошко списка: от заголовка до подсказки внизу, с запасом на
        # строку «полки» — иначе список не прокручивается и уходит за окно
        bottom = VIEW_ROWS * TILE_SIZE - 40
        capacity = max(1, (bottom - top) // row_h - 1)
        first = self.list_window(selected, len(CRAFT_RECIPES), capacity)

        y = top
        prev_group = None

        for index, recipe in enumerate(CRAFT_RECIPES[first:first + capacity],
                                      start=first):
            group = self.recipe_group(recipe)
            if group != prev_group:
                painter.setPen(QPen(COLOR_TITLE))
                painter.setFont(QFont("DejaVu Sans", 9, QFont.Bold))
                painter.drawText(QPoint(30, y - 4), (group or "прочее").upper())
                y += header_h
                prev_group = group
            ready = self.can_craft(recipe)

            if index == selected:
                painter.setPen(QPen(COLOR_SLOT, 1))
                painter.setBrush(COLOR_SLOT_BG)
                painter.drawRect(24, y - 20, (VIEW_COLS * TILE_SIZE) - 48, 28)

            self.draw_inventory_icon(painter, recipe["item"], 40, y - 7, 20)

            painter.setPen(QPen(COLOR_CRAFT_OK if ready else COLOR_CRAFT_NO))
            painter.setFont(QFont("DejaVu Sans", 12,
                                  QFont.Bold if ready else QFont.Normal))
            painter.drawText(QPoint(60, y), self.recipe_text(recipe))

            painter.setFont(QFont("DejaVu Sans", 9))
            if not ready:
                painter.setPen(QPen(COLOR_CRAFT_NO))
                painter.drawText(QPoint(430, y), "не хватает материалов")
            else:
                effect = self.recipe_effect_text(recipe)
                painter.setPen(QPen(COLOR_CRAFT_OK))
                painter.drawText(QPoint(430, y),
                                 f"можно смастерить ({effect})" if effect
                                 else "можно смастерить")

            y += row_h

        self.draw_scroll_marks(painter, first, capacity, len(CRAFT_RECIPES))

        # Подсказка по выбранному рецепту — внизу окна мастерской
        painter.setPen(QPen(COLOR_HINT))
        painter.setFont(QFont("DejaVu Sans", 10))
        painter.drawText(QPoint(30, VIEW_ROWS * TILE_SIZE - 24),
                         self.craft_hint())

        painter.restore()
