# -*- coding: utf-8 -*-
"""Сумка человечка: подбор предметов, слоты и тексты нижней панели."""

from .qtshim import Qt

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403


class InventoryMixin:
    """
    Сумка: подбор предметов, слоты, выбор и использование выбранного.

    Первые HOTBAR_SLOTS слотов сумки показывает панель быстрого доступа
    (island_game/hotbar.py), поэтому порядок предметов здесь общий для обоих.
    """

    # -----------------------------------------------------------------
    # Инвентарь и сообщения
    # -----------------------------------------------------------------
    def pick_up(self):
        """Подбирает предмет с клетки, на которой стоит человечек."""
        item = self.items.pop((self.player_row, self.player_col), None)
        if item is None:
            return False

        self.inventory[item] = self.inventory.get(item, 0) + 1

        if item in WEAPON_DAMAGE:
            self.set_message(f"Найдено оружие — {item} "
                             f"(урон {WEAPON_DAMAGE[item]})! "
                             f"В инвентаре: {self.inventory_text()}")
        else:
            self.set_message(f"Вы подобрали {item}! "
                             f"В инвентаре: {self.inventory_text()}")
        return True

    def set_message(self, text):
        """Показывает сообщение в панели на несколько секунд."""
        self.message = text
        self.message_timer.start()
        self.update()

    def clear_message(self):
        """Убирает сообщение из панели."""
        self.message = ""
        self.update()

    def inventory_text(self):
        """
        Возвращает содержимое инвентаря строкой, например «2 банана».

        Для бананов, рыбы и брёвен слово ставится в правильную форму:
        «1 банан, 2 банана», «1 рыба, 2 рыбы», «1 бревно, 2 бревна».
        """
        if not self.inventory:
            return "пусто"

        return ", ".join(item_count_text(item, count)
                         for item, count in self.inventory.items())

    def wood_progress_text(self):
        """
        Строка о брёвнах для панели: сколько их в руках и что уже готово.

        Когда брёвен хватает, рядом с постройкой видно, что её можно
        собирать: «плот у берега: 8/8».
        """
        logs = self.logs_in_inventory()

        if self.raft_spot is not None:
            raft = "готов"
        else:
            raft = f"{min(logs, RAFT_LOGS)}/{RAFT_LOGS}"

        bananas_left = sum(1 for item in self.items.values() if item == BANANA)
        fish_left = sum(1 for item in self.items.values() if item == FISH)
        return (f"Брёвен в руках: {logs}    "
                f"Плот у берега: {raft}    Бананов на карте: {bananas_left}    "
                f"Рыбы на берегу: {fish_left}")

    def food_text(self):
        """Перечисляет сырые продукты в сумке: «2 банана, 1 рыба»."""
        parts = [item_count_text(item, count)
                 for item, count in self.inventory.items()
                 if item in (BANANA, FISH)]
        return ", ".join(parts) if parts else "нет"

    def inventory_order(self):
        """
        Предметы сумки по порядку слотов: еда, блюда, оружие, материалы.

        Порядок всегда одинаковый, поэтому слоты не перескакивают с места
        на место, когда человечек что-нибудь подбирает.
        """
        items = []

        for item in (BANANA, FISH):
            if self.inventory.get(item, 0) > 0:
                items.append(item)

        for recipe in RECIPES:
            dish = recipe["dish"]
            if self.inventory.get(dish, 0) > 0:
                items.append(dish)

        for weapon in sorted(WEAPON_DAMAGE, key=lambda w: WEAPON_DAMAGE[w]):
            if self.inventory.get(weapon, 0) > 0:
                items.append(weapon)

        if self.inventory.get(LOG, 0) > 0:
            items.append(LOG)

        if self.inventory.get(STONE, 0) > 0:
            items.append(STONE)

        # Что смастерили в мастерской не из оружия: материалы, инструменты
        # и целебные снадобья
        for item in (PLANKS, ROPE, CHARCOAL, PATRON, ARROW, TORCH, FLARE,
                     FISHING_ROD, NET, PADDLE, MAP, CHAINMAIL, HELMET,
                     BANDAGE, MEDICINE, FIRST_AID,
                     ORE_ITEM, INGOT, FURNACE_ITEM):
            if self.inventory.get(item, 0) > 0:
                items.append(item)

        return items

    def selected_item(self):
        """Предмет в выбранном слоте сумки (или None, если сумка пуста)."""
        items = self.inventory_order()
        if not items:
            return None
        return items[self.inv_cursor % len(items)]

    def item_hint(self, item):
        """
        Подсказка по предмету для сумки: что с ним делать.

        По ней видно, съесть предмет, сварить его на костре, рубить им
        деревья или нести брёвна на плот, костёр и огонь под котелок.
        """
        if item is None:
            return "сумка пуста"

        if item in DISH_HEAL:
            return (f"готовое блюдо: съесть (E) — +{DISH_HEAL[item]} "
                    f"здоровья и сытости")

        if item == BANANA:
            return (f"сырой продукт: съесть (E) — +{RAW_BANANA_HEAL} "
                    f"здоровья и сытости, у костра сытнее")

        if item == FISH:
            return "сырой продукт: варят у костра (C)"

        if item == LOG:
            return (f"материал: плот — {RAFT_LOGS}, огонь — {COOK_LOGS}, "
                    f"а в мастерской (K) — палки и всё остальное")

        if item == STONE:
            return ("материал: вместе с палками камень идёт на оружие и "
                    "снасти в мастерской (K)")

        if item == PATRON:
            return ("боезапас ракетницы: стреляйте по X, пока в сумке "
                    "есть патроны")

        if item == ORE_ITEM:
            return "сырец: переплавьте у печи (V) в слитки"

        if item == ARROW:
            return "боезапас лука: стреляйте по X, пока стрелы есть"

        if item == FLARE_GUN:
            return ("сигнал: выстрелите (X или E) — спасатели увидят "
                    "и заберут человечка")

        if item == INGOT:
            return ("материал: из слитков в мастерской (K) выходят "
                    "железные инструменты и меч, а у жителей на них "
                    "покупают товары (T)")

        if item in WEAPON_DAMAGE:
            if item == FIREWEAPON:
                return (f"ствол: выстрел по X на {FIRE_RANGE} клеток — "
                        f"{PATRON_DAMAGE} урона за патрон, а в мастерской "
                        f"(K) из него выходит автомат")
            if item == BOW:
                return (f"лук: выстрел по X на {BOW_RANGE} клеток — "
                        f"по {ARROW_DAMAGE} урона стрелой, пока стрелы есть")
            if item == AUTOMATIC:
                return (f"ствол: по X стреляет очередями по {AUTOMATIC_BURST} "
                        f"патрона (по {AUTOMATIC_SHOT_DAMAGE} урона) на "
                        f"{AUTOMATIC_RANGE} клеток")
            if item == self.weapon_name():
                hint = f"оружие в руках: урон {WEAPON_DAMAGE[item]}"
            else:
                hint = (f"оружие: урон {WEAPON_DAMAGE[item]}, в бою человечек "
                        f"берёт сильнее")
            if item == STICK:
                hint += ", а в мастерской (K) — на оружие посерьёзнее"
            if item == PICKAXE:
                hint += (f", а скалы с ней крошатся в {PICKAXE_ROCK_BONUS} "
                         f"раза быстрее")
            if item == IRON_AXE:
                hint += (f", а дерево с ним рубится в {IRON_TOOL_BONUS} "
                         f"раз быстрее")
            if item == IRON_PICKAXE:
                hint += (f", а скалы с ней крошатся в {IRON_TOOL_BONUS} "
                         f"раз быстрее")
            return hint

        if item in CRAFT_HEAL:
            return (f"снадобье: применить (E) — "
                    f"+{CRAFT_HEAL[item]} здоровья")

        if item in CRAFT_HINT:
            return CRAFT_HINT[item]

        return ""

    def move_inv_cursor(self, step):
        """Двигает выбор по слотам сумки по кругу (стрелки или A D)."""
        items = self.inventory_order()
        if not items:
            self.inv_cursor = 0
            return False

        self.inv_cursor = (self.inv_cursor + step) % len(items)
        self.set_message(f"Выбрано: {self.selected_item()}.")
        return True

    def select_inv_slot(self, number):
        """Выбирает слот сумки по номеру (клавиши 1..9)."""
        items = self.inventory_order()
        if not 1 <= number <= len(items):
            return False

        self.inv_cursor = number - 1
        self.set_message(f"Выбрано: {self.selected_item()}.")
        return True

    def toggle_inventory(self):
        """
        Открывает или закрывает сумку поверх карты (клавиши E или I).

        В большой сумке видно каждый предмет с иконкой, числом и
        подсказкой, а выбранный предмет можно сразу использовать.
        """
        if self.game_over:
            return False

        self.inventory_open = not self.inventory_open

        if self.inventory_open:
            self.craft_open = False     # сумку и мастерскую не открывают разом
            if self.inv_cursor >= len(self.inventory_order()):
                self.inv_cursor = 0
            self.set_message("Сумка открыта: ← → — выбрать, E — использовать, "
                             "I или Esc — закрыть.")
        else:
            self.clear_message()
            self.update()

        return self.inventory_open

    def inventory_key(self, key):
        """
        Обрабатывает клавиши, пока открыта сумка.

        Стрелки и A D перебирают слоты, цифры 1..9 выбирают нужный сразу.
        """
        if key in (Qt.Key_Right, Qt.Key_D):
            return self.move_inv_cursor(1)
        if key in (Qt.Key_Left, Qt.Key_A):
            return self.move_inv_cursor(-1)
        if Qt.Key_1 <= key <= Qt.Key_9:
            return self.select_inv_slot(key - Qt.Key_1 + 1)
        return False

    def use_selected_item(self):
        """
        Использует предмет из выбранного слота сумки (E или Enter).

        Выбор слота общий с панелью быстрого доступа, поэтому в сумке
        используется ровно тот предмет, который подсвечен и в панели.
        """
        if self.game_over:
            return False

        item = self.selected_item()
        if item is None:
            self.set_message("Сумка пуста: предметы подбираются шагом "
                             "по клетке.")
            return False

        return self.use_item(item)

    def use_item(self, item):
        """
        Использует один предмет — этим занимаются и сумка, и панель.

        Блюда и бананы человечек съедает, оружие и так берёт в бой самым
        сильным, рыбу отправляют в котелок на костре, а брёвна идут
        на плот, сигнальный костёр и огонь под котелок.
        """
        if self.game_over:
            return False

        if item in DISH_HEAL:
            return self.eat_dish(item)

        if item == BANANA:
            return self.eat_raw_banana()

        if item == FISH:
            self.set_message(FISH_RAW_REFUSAL)
            return False

        if item == LOG:
            self.set_message(f"Брёвна идут на плот ({RAFT_LOGS} у моря), "
                             f"огонь под котелок (C) и палки "
                             f"в мастерской (K).")
            return False

        if item == STONE:
            self.set_message("Камни идут в мастерскую (K): из них делают "
                             "копьё и топор.")
            return False

        if item in WEAPON_DAMAGE:
            if item == self.weapon_name():
                self.set_message(f"Оружие в руках: {item} "
                                 f"(урон {WEAPON_DAMAGE[item]}).")
            else:
                self.set_message(f"{item} — про запас: в бою человечек бьёт "
                                 f"самым сильным оружием "
                                 f"({self.weapon_name()}).")
            return True

        if item in CRAFT_HEAL:
            return self.use_medicine(item)

        if item == FLARE:
            self.finish_game("Спасатели увидели сигнальный факел и забрали "
                             "человечка с острова! Esc — в меню, чтобы "
                             "сыграть снова.",
                             won=True, reason=WIN_FLARE)
            return True

        if item == FLARE_GUN:
            self.finish_game("Спасатели увидели сигнальную ракетницу "
                             "и забрали человечка с острова! Esc — в меню, "
                             "чтобы сыграть снова.",
                             won=True, reason=WIN_FLARE_GUN)
            return True

        if item == MAP:
            return self.toggle_map()

        if item in CRAFT_HINT:
            self.set_message(CRAFT_HINT[item])
            return False

        return False

    def kitchen_text(self):
        """
        Строка о готовке для панели: что варится в котелке и что уже готово.

        Пока котелок кипит на костре прямо на карте, видно, какое блюдо
        варится и сколько ему осталось секунд; иначе — что можно
        приготовить из собранных продуктов.
        """
        if self.cooking is not None:
            ready = (f"варится в котелке «{self.cooking['dish']}» — осталось "
                     f"{self.cook_left_seconds()} с")
        else:
            recipe = self.available_recipe()
            if recipe is None:
                ready = "не из чего готовить (нужны банан или рыба)"
            else:
                ready = (f"можно приготовить «{recipe['dish']}» "
                         f"(+{recipe['heal']})")

        return (f"{ready}    Продукты: {self.food_text()}    "
                f"Блюд готово: {self.cooked}")

    def raft_state_text(self):
        """
        Что происходит с плотом: не собран, стоит у берега или на борту.

        Когда человечек на борту, подсказка напоминает, как рыбачить
        с плота.
        """
        if self.on_raft:
            return "на борту (G — рыбачить)"
        if self.raft_spot is None:
            return "не собран"

        col, row = self.raft_spot[1], self.raft_spot[0]
        return f"стоит у берега ({col}, {row})"
