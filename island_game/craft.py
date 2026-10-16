# -*- coding: utf-8 -*-
"""
Мастерская (крафт): из собранных материалов человечек мастерит оружие.

Клавиша K открывает мастерскую — окно со списком рецептов CRAFT_RECIPES.
Рецепты идут от простого к сложному: бревно щепается на палки, а из палки
и камня выходят копьё и топор. Доступные рецепты подсвечены зелёным,
недоступные — красным, выбранный рецепт собирают клавишей E или Enter.
Оружие это то же, что и найденное на карте, поэтому у крафта те же иконки,
а готовый предмет усиливает удар человечка в бою (см. WEAPON_DAMAGE).

Мастерскую и большую сумку одновременно не открывают: обе нарисованы
поверх карты, а выбор в них листают стрелками. Камни для крафта дают
расколотые скалы, а палки — расколотые брёвна.
"""

from PyQt5.QtCore import Qt

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403


class CraftMixin:
    """Мастерская: рецепты, выбор рецепта и сборка оружия из материалов."""

    # -----------------------------------------------------------------
    # Рецепты и проверка материалов
    # -----------------------------------------------------------------
    def craft_recipes(self):
        """Список рецептов мастерской (CRAFT_RECIPES)."""
        return CRAFT_RECIPES

    def can_craft(self, recipe):
        """Хватает ли в сумке материалов на рецепт."""
        return all(self.inventory.get(item, 0) >= count
                   for item, count in recipe["ingredients"].items())

    def available_crafts(self):
        """Рецепты, на которые хватает материалов."""
        return [recipe for recipe in CRAFT_RECIPES if self.can_craft(recipe)]

    def best_craft(self):
        """
        Самый сильный рецепт, который можно собрать сейчас (или None).

        Рецепты дают разное оружие, поэтому из доступных берём то, у которого
        урон больше (см. WEAPON_DAMAGE): так подсказка всегда советует лучшее
        оружие, даже если список рецептов переставили.
        """
        ready = self.available_crafts()
        if not ready:
            return None
        return max(ready, key=lambda recipe: WEAPON_DAMAGE.get(recipe["item"], 0))

    def recipe_text(self, recipe):
        """Строка рецепта: «палка × 2 ← 1 бревно»."""
        return (f"{recipe['item']} × {recipe['count']} ← "
                f"{ingredients_text(recipe['ingredients'])}")

    def recipe_effect_text(self, recipe):
        """Коротко, что даёт готовый предмет: урон, лечение или роль."""
        item = recipe["item"]
        if item in WEAPON_DAMAGE:
            return f"урон {WEAPON_DAMAGE[item]}"
        if item in CRAFT_HEAL:
            return f"лечит +{CRAFT_HEAL[item]} здоровья"
        hint = CRAFT_HINT.get(item, "")
        if "— " in hint:
            hint = hint.split("— ", 1)[1]
        return hint

    def recipe_group(self, recipe):
        """Полка мастерской для рецепта: оружие, материалы, инструменты…"""
        return craft_group(recipe["item"])

    # -----------------------------------------------------------------
    # Открытие, закрытие и выбор рецепта
    # -----------------------------------------------------------------
    def toggle_craft(self):
        """Открывает или закрывает мастерскую (клавиша K)."""
        if self.game_over:
            return False

        self.craft_open = not self.craft_open

        if self.craft_open:
            self.inventory_open = False     # сумку и мастерскую не открывают разом
            if not 0 <= self.craft_index < len(CRAFT_RECIPES):
                self.craft_index = 0
            self.set_message("Мастерская открыта: ↑ ↓ — выбрать рецепт, "
                             "E или Enter — смастерить, K — закрыть.")
        else:
            self.clear_message()
            self.update()

        return self.craft_open

    def selected_recipe(self):
        """Рецепт в выбранной строке мастерской (или None, если их нет)."""
        if not CRAFT_RECIPES:
            return None
        return CRAFT_RECIPES[self.craft_index % len(CRAFT_RECIPES)]

    def move_craft_cursor(self, step):
        """Листает рецепты по кругу (стрелки или W A S D)."""
        if not CRAFT_RECIPES:
            return False

        self.craft_index = (self.craft_index + step) % len(CRAFT_RECIPES)
        recipe = CRAFT_RECIPES[self.craft_index]
        state = "можно" if self.can_craft(recipe) else "не хватает материалов"
        self.set_message(f"Рецепт: {self.recipe_text(recipe)} — {state}.")
        self.update()
        return True

    def select_craft_slot(self, number):
        """Выбирает рецепт по номеру (клавиши 1..9)."""
        if not 1 <= number <= len(CRAFT_RECIPES):
            return False

        self.craft_index = number - 1
        recipe = CRAFT_RECIPES[self.craft_index]
        self.set_message(f"Рецепт {number}: {self.recipe_text(recipe)}.")
        self.update()
        return True

    def craft_key(self, key):
        """Клавиши, пока мастерская открыта: стрелки и цифры."""
        if key in (Qt.Key_Down, Qt.Key_S):
            return self.move_craft_cursor(1)
        if key in (Qt.Key_Up, Qt.Key_W):
            return self.move_craft_cursor(-1)
        if Qt.Key_1 <= key <= Qt.Key_9:
            return self.select_craft_slot(key - Qt.Key_1 + 1)
        return False

    # -----------------------------------------------------------------
    # Сборка предмета
    # -----------------------------------------------------------------
    def craft_selected(self):
        """Собирает предмет из выбранного рецепта (E или Enter)."""
        if self.game_over:
            return False

        recipe = self.selected_recipe()
        if recipe is None:
            return False
        return self.craft(recipe)

    def craft(self, recipe):
        """
        Мастерит предмет по рецепту: списывает материалы и кладёт результат.

        Мастерская работает прямо на карте: были бы материалы в сумке.
        Брёвна человечек рубит деревьями, а камни достаёт из скал.
        """
        if self.game_over:
            return False

        if not self.can_craft(recipe):
            self.set_message(f"Не хватает материалов на «{recipe['item']}»: "
                             f"нужно {ingredients_text(recipe['ingredients'])}. "
                             f"Рубите деревья и разбивайте скалы.")
            return False

        self.take_items(recipe["ingredients"])

        item = recipe["item"]
        count = recipe["count"]
        self.inventory[item] = self.inventory.get(item, 0) + count
        self.crafted += 1

        effect = self.recipe_effect_text(recipe)
        tail = f" ({effect})" if effect else ""
        self.set_message(f"Смастерено: {item_count_text(item, count)}{tail}! "
                         f"В инвентаре: {self.inventory_text()}")
        self.update()
        return True

    def craft_hint(self):
        """Подсказка к выбранному рецепту для окна мастерской."""
        recipe = self.selected_recipe()
        if recipe is None:
            return ""

        state = ("можно смастерить" if self.can_craft(recipe)
                 else "не хватает материалов")
        return f"{state}: {ingredients_text(recipe['ingredients'])}"

    def craft_text(self):
        """Строка о мастерской для нижней панели: что можно собрать."""
        ready = self.available_crafts()
        if not ready:
            return (f"не из чего мастерить "
                    f"(нужны брёвна, палки и камни), смастерено {self.crafted}")

        best = self.best_craft()
        return (f"можно смастерить «{best['item']}» "
                f"({ingredients_text(best['ingredients'])}), "
                f"смастерено {self.crafted}")

