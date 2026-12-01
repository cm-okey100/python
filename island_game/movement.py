# -*- coding: utf-8 -*-
"""Ходьба человечка по карте, плавание на плоту и обработка клавиш."""

from .qtshim import Qt

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403


# Русская раскладка: физическая клавиша та же, но Qt отдаёт кириллический
# код («Ц» вместо W). Переводим его в латинский, чтобы играть можно было
# с любой раскладкой клавиатуры. Коды кириллицы в Qt совпадают с Unicode
# заглавных букв (Key_CyrillicTSE == 0x426 == ord("Ц") и т.д.), поэтому
# берём ord() — имена Key_Cyrillic* в PyQt5 не экспортируются.
CYRILLIC_TO_LATIN = {
    ord("Ц"): Qt.Key_W,
    ord("Ф"): Qt.Key_A,
    ord("Ы"): Qt.Key_S,
    ord("В"): Qt.Key_D,
    ord("А"): Qt.Key_F,
    ord("Ч"): Qt.Key_X,
    ord("И"): Qt.Key_B,
    ord("С"): Qt.Key_C,
    ord("М"): Qt.Key_V,
    ord("П"): Qt.Key_G,
    ord("Е"): Qt.Key_T,
    ord("Ь"): Qt.Key_M,
    ord("К"): Qt.Key_R,
    ord("Й"): Qt.Key_Q,
    ord("У"): Qt.Key_E,
    ord("Ш"): Qt.Key_I,
    ord("Л"): Qt.Key_K,
    ord("З"): Qt.Key_P,
}


def game_key(key):
    """Код клавиши независимо от раскладки: кириллица -> латиница."""
    return CYRILLIC_TO_LATIN.get(key, key)


class MovementMixin:
    """Движение по карте и клавиши управления (WASD, стрелки, Space)."""

    # -----------------------------------------------------------------
    # Передвижение игрока
    # -----------------------------------------------------------------
    def on_timer(self):
        """Вызывается по таймеру: делает шаг в выбранном направлении."""
        if self.move_dx or self.move_dy:
            self.try_move(self.move_dy, self.move_dx)

    def try_move(self, drow, dcol):
        """
        Перемещает человечка, если клетка впереди проходима.

        На суше: если впереди стоит пират, человечек не идёт, а бьёт его.
        У моря: шаг в собранный плот — это посадка на борт, а с плота
        человечек гребёт по морским клеткам (плот плывёт вместе с ним)
        и может сойти на берег любого острова — так он и попадает
        на дальние острова архипелага.

        Карта мира растёт во все стороны: как только человечек подходит
        к любому краю открытого мира, генератор достраивает новые чанки
        с островами и пещерами (см. island_game/growth.py). Поэтому путь
        открыт и на юг, и на восток, и на север, и на запад — упереться
        в край карты можно только если расти дальше некуда.

        Шаг в пещеру — это переход в другую локацию: в тёмный грот,
        куда человечек переносится за кладом. Уже в гроте шаг на клетку
        с лестницей (CAVE_EXIT) выводит его обратно на остров.
        """
        if self.game_over:
            return False

        # Чем дальше заходит человечек, тем больше карта: у края мира
        # появляются новые чанки с островами
        self.grow_map()

        new_row = self.player_row + drow
        new_col = self.player_col + dcol

        # За краем карты начинается открытое море: плот туда не пускают
        if not map_inside(self.world, new_row, new_col):
            return self.stop_at_map_edge()

        tile = self.world[new_row][new_col]

        # В пещере своя локация: тут нет ни моря, ни плота,
        # а лестница — это выход обратно на остров
        if self.in_cave:
            if tile == CAVE_EXIT:
                return self.leave_cave()
            if tile not in WALKABLE:
                return False
            # Шаг навстречу Спут или его слуге — это удар, а не шаг,
            # точно как на острове с обычными пиратами: бьём, а не идём
            if self.pirate_at(new_row, new_col) is not None:
                return self.attack(drow, dcol)
            return self.step_in_cave(new_row, new_col)

        # Шаг в собранный плот — человечек забирается на борт
        if tile == RAFT:
            return self.board_raft(new_row, new_col)

        # На плоту человечек гребёт по морю, а пешком по воде не ходят
        if tile == WATER:
            if not self.on_raft:
                return False
            return self.sail_to(new_row, new_col)

        # Шаг в грот на карте архипелага — это перенос в отдельную
        # локацию: человечек спускается в тёмную пещеру за кладом
        if tile == CAVE:
            return self.enter_cave(new_row, new_col)

        if tile not in WALKABLE:
            return False

        # На клетке впереди стоит пират — это удар, а не шаг
        if self.pirate_at(new_row, new_col) is not None:
            return self.attack(drow, dcol)

        # Житель мирный — через него не проходят, но и не бьют
        if self.villager_at(new_row, new_col) is not None:
            self.set_message("Житель мирный — обойдите его "
                             "или поторгуйте (T).")
            return False

        # Шаг с плота на берег: человечек сходит на сушу, плот ждёт у берега
        if self.on_raft:
            self.on_raft = False
            self.set_message("Человечек сошёл с плота на берег — плот "
                             "остался у берега, можно взойти снова.")

        self.player_row = new_row
        self.player_col = new_col
        self.steps += 1

        # Предмет на новой клетке сразу попадает в инвентарь
        self.pick_up()
        self.update()
        return True

    def keyPressEvent(self, event):
        """Обрабатывает клавиши движения, панели, удара, лодки, кухни и выхода."""
        key = game_key(event.key())     # раскладка не важна: Ц == W и т.д.

        if key == Qt.Key_Escape:
            # Esc сначала закрывает то, что открыто: карту, мастерскую
            # или сумку — и лишь затем уходит в меню (как в Minecraft)
            if self.map_open:
                self.toggle_map()
            elif self.craft_open:
                self.toggle_craft()
            elif self.inventory_open:
                self.toggle_inventory()
            else:
                self.exit_to_menu()
            return

        # Q — выбросить предмет из выбранного слота, как в Minecraft.
        # Автоповтор пропускаем: одно нажатие — один выброс.
        if key == Qt.Key_Q:
            if not event.isAutoRepeat():
                self.drop_selected_item()
            return

        # P — сохранить игру, F9 — загрузить сохранение
        if key in (Qt.Key_P, Qt.Key_F9):
            if not event.isAutoRepeat():
                if key == Qt.Key_P:
                    self.save_game()
                else:
                    self.load_game()
            return

        # Пока карта развёрнута, остальные клавиши ждут: M или Esc —
        # убрать карту, P/F9 — сохранить и загрузить
        if self.map_open and key not in (Qt.Key_M,):
            return

        # I — открыть или закрыть сумку, нарисованную прямо на карте.
        # Автоповтор пропускаем: одно нажатие — окно.
        if key == Qt.Key_I:
            if not event.isAutoRepeat():
                self.toggle_inventory()
            return

        # K — мастерская (крафт): из брёвен, палок и камней человечек
        # мастерит оружие. Автоповтор пропускаем: одно нажатие — окно.
        if key == Qt.Key_K:
            if not event.isAutoRepeat():
                self.toggle_craft()
            return

        # Пока мастерская открыта, клавиши работают по ней, а не по карте
        if self.craft_open:
            if key in (Qt.Key_E, Qt.Key_Return, Qt.Key_Enter):
                if not event.isAutoRepeat():
                    self.craft_selected()
                return
            self.craft_key(key)
            return

        # Пока сумка открыта, клавиши работают по ней, а не по карте
        if self.inventory_open:
            if key in (Qt.Key_E, Qt.Key_Return, Qt.Key_Enter):
                if not event.isAutoRepeat():
                    self.use_selected_item()
                return
            self.inventory_key(key)
            return

        # 1..9 — выбрать слот панели быстрого доступа, как в Minecraft.
        # Автоповтор пропускаем: одно нажатие — один слот.
        if Qt.Key_1 <= key <= Qt.Key_9:
            if not event.isAutoRepeat() and not self.game_over:
                self.select_hotbar_slot(key - Qt.Key_1 + 1)
            return

        # Space или F — удар в сторону, куда смотрит человечек.
        # Автоповтор клавиши пропускаем, чтобы удар был один на нажатие.
        if key in (Qt.Key_Space, Qt.Key_F):
            if not event.isAutoRepeat():
                self.attack(*self.facing)
            return

        # X — выстрел ракетницей в сторону взгляда: тратит патрон и пускает
        # пулю вдоль взгляда — по пирату, дереву или скале, а с автоматом
        # в сумке выстрел идёт очередью и на большую дальность.
        # Автоповтор пропускаем: один патрон — один выстрел.
        if key == Qt.Key_X:
            if not event.isAutoRepeat():
                self.fire()
            return

        # B — сборка: у моря человечек сколачивает плот, а в лагере
        # складывает из брёвен сигнальный костёр.
        # Автоповтор тоже пропускаем: постройка должна быть одна на нажатие.
        if key == Qt.Key_B:
            if not event.isAutoRepeat():
                self.build()
            return

        # C — готовка: у костра человечек варит блюдо из продуктов.
        # Автоповтор пропускаем: одно нажатие — одно блюдо.
        if key == Qt.Key_C:
            if not event.isAutoRepeat():
                self.cook()
            return

        # E — сумка, как в Minecraft: открывает предметы, где выбранный
        # слот используют повторным E или Enter, а закрывают I или E.
        # Пока сумка открыта, E использует выбранный предмет (см. выше).
        # Автоповтор пропускаем: одно нажатие — окно.
        if key == Qt.Key_E:
            if not event.isAutoRepeat():
                self.toggle_inventory()
            return

        # G — рыбалка: с плота человечек забрасывает удочку в море.
        # Автоповтор пропускаем: одно нажатие — один заброс.
        if key == Qt.Key_G:
            if not event.isAutoRepeat():
                self.fish_from_raft()
            return

        # V — плавка: у печи человечек переплавляет руду в слиток
        # (тратит 1 руду и 1 бревно на огонь). Автоповтор пропускаем.
        if key == Qt.Key_V:
            if not event.isAutoRepeat():
                self.smelt()
            return

        # M — карта: разворачивает смастеренную карту окрестностей,
        # убирает её или напоминает рецепт, если карты нет в сумке.
        if key == Qt.Key_M:
            if not event.isAutoRepeat():
                self.toggle_map()
            return

        # R — применить снадобье из сумки: аптечку, отвар или бинт
        # (самое сильное из имеющихся). Автоповтор пропускаем.
        if key == Qt.Key_R:
            if not event.isAutoRepeat():
                self.use_best_medicine()
            return

        # T — торговля: лицом к жителю деревни поменять товары.
        # Автоповтор пропускаем: одно нажатие — один обмен.
        if key == Qt.Key_T:
            if not event.isAutoRepeat():
                self.trade()
            return

        if self.game_over:
            return

        directions = {
            Qt.Key_Up: (-1, 0), Qt.Key_W: (-1, 0),
            Qt.Key_Down: (1, 0), Qt.Key_S: (1, 0),
            Qt.Key_Left: (0, -1), Qt.Key_A: (0, -1),
            Qt.Key_Right: (0, 1), Qt.Key_D: (0, 1),
        }

        if key not in directions:
            super().keyPressEvent(event)
            return

        self.move_dy, self.move_dx = directions[key]
        # Человечек смотрит туда, куда идёт: туда же он бьёт по Space или F
        self.facing = (self.move_dy, self.move_dx)
        self.try_move(self.move_dy, self.move_dx)
        # С веслом на плоту шаги идут чаще: задержку берём у move_delay()
        self.timer.setInterval(self.move_delay())
        self.timer.start()

    def keyReleaseEvent(self, event):
        """Останавливает движение, когда клавишу отпустили."""
        if not event.isAutoRepeat():
            self.move_dx = 0
            self.move_dy = 0
            self.timer.stop()

    def toggle_map(self):
        """
        Разворачивает или убирает карту (клавиша M).

        Карту нужно сначала смастерить в мастерской (K): доски, верёвка
        и уголь для черчения. Без карты в сумке клавиша лишь напоминает
        рецепт.
        """
        if self.game_over:
            return False

        if not self.map_open and self.inventory.get(MAP, 0) <= 0:
            self.set_message("Карту можно смастерить в мастерской (K): "
                             "доски, верёвка и уголь для черчения.")
            return False

        self.map_open = not self.map_open
        if self.map_open:
            self.set_message("Карта развёрнута: видны берега, лагерь "
                             "с костром и пираты. M или Esc — убрать.")
        else:
            self.clear_message()
        return True
