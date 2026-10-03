# -*- coding: utf-8 -*-
"""
Панель быстрого доступа (хотбар) как в Minecraft: девять слотов внизу
экрана, выбор цифрами 1..9, колесом мыши или щелчком, а клавиша E
использует предмет из выбранного слота.

Отдельного хранилища у панели нет: она показывает первые HOTBAR_SLOTS
слотов сумки (inventory_order()), поэтому числа и иконки в ней всегда
актуальные, а выбор слота общий с большой сумкой, которую открывает
клавиша I.
"""

from PyQt5.QtCore import Qt

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403


class HotbarMixin:
    """Панель быстрого доступа: слоты, выбор, использование и щелчки мыши."""

    # -----------------------------------------------------------------
    # Слоты панели и тексты о них
    # -----------------------------------------------------------------
    def hotbar_items(self):
        """Предметы панели: первые HOTBAR_SLOTS слотов сумки."""
        return self.inventory_order()[:HOTBAR_SLOTS]

    def hotbar_selected(self):
        """
        Номер выбранного слота панели (0..HOTBAR_SLOTS-1) или -1.

        Выбор один на панель и сумку, поэтому курсор может уйти и дальше
        девятого слота — тогда в панели ничего не подсвечено.
        """
        items = self.inventory_order()
        if not items:
            return -1

        index = self.inv_cursor % len(items)
        return index if index < HOTBAR_SLOTS else -1

    def hotbar_item(self):
        """Предмет в выбранном слоте панели (или None, если слот не выбран)."""
        index = self.hotbar_selected()
        if index < 0:
            return None
        return self.hotbar_items()[index]

    def hotbar_title(self):
        """
        Название выбранного предмета — подпись над панелью, как в Minecraft.

        Вместе с названием видно и число: «2 банана», «3 бревна».
        """
        item = self.hotbar_item()
        if item is None:
            return "Панель быстрого доступа пуста"
        return item_count_text(item, self.inventory.get(item, 0))

    def hotbar_slot_text(self):
        """Строка о панели для нижней панели: что выбрано и что это даёт."""
        item = self.hotbar_item()

        if item is None:
            if self.inventory_order():
                return ("выбран предмет из сумки: он лежит дальше девятого "
                        "слота панели")
            return "пусто: предметы попадают в панель при подборе"

        return f"слот {self.hotbar_selected() + 1}: {self.item_hint(item)}"

    # -----------------------------------------------------------------
    # Выбор слота: клавиши 1..9, колесо мыши и щелчки
    # -----------------------------------------------------------------
    def select_hotbar_slot(self, number):
        """Выбирает слот панели по номеру (клавиши 1..9)."""
        if not 1 <= number <= HOTBAR_SLOTS:
            return False

        if number > len(self.hotbar_items()):
            self.set_message(f"Слот {number} панели пуст: предметы кладутся "
                             f"в панель, когда человечек их подбирает.")
            return False

        return self.select_inv_slot(number)

    def scroll_hotbar(self, step):
        """
        Листает слоты панели по кругу — так работает колесо мыши.

        По кругу ходят только девять слотов панели, как в Minecraft,
        поэтому курсор снова возвращается в видимую часть сумки.
        """
        items = self.hotbar_items()
        if not items:
            self.set_message("Панель быстрого доступа пуста: подберите предмет.")
            return False

        current = self.hotbar_selected()
        if current < 0:
            current = 0

        self.inv_cursor = (current + step) % len(items)
        self.set_message(f"Выбрано в панели: {self.hotbar_title()}.")
        self.update()
        return True

    # -----------------------------------------------------------------
    # Геометрия панели и щелчки мыши
    # -----------------------------------------------------------------
    def hotbar_layout(self):
        """
        Где нарисована панель: (left, top, size, step) в пикселях окна.

        Панель лежит по центру у нижнего края карты и чуть заходит на само
        игровое поле — как хотбар в Minecraft.
        """
        size = HOTBAR_SLOT_SIZE
        step = size + HOTBAR_STEP
        width = HOTBAR_SLOTS * step - HOTBAR_STEP
        left = (self.width() - width) // 2
        top = VIEW_ROWS * TILE_SIZE - HOTBAR_BOTTOM_MARGIN - size
        return left, top, size, step

    def hotbar_slot_at(self, pos):
        """Номер слота панели под точкой pos (или None, если промахнулись)."""
        left, top, size, step = self.hotbar_layout()

        for index in range(HOTBAR_SLOTS):
            x = left + index * step
            if x <= pos.x() <= x + size and top <= pos.y() <= top + size:
                return index
        return None

    # -----------------------------------------------------------------
    # Использование предмета из панели
    # -----------------------------------------------------------------
    def use_hotbar_item(self):
        """
        Использует предмет из выбранного слота панели (E или правая кнопка).

        Если панель пуста, человечек просто ест самое сытное из сумки:
        раньше так работала клавиша E.
        """
        if self.game_over:
            return False

        item = self.hotbar_item()
        if item is None:
            return self.eat()

        return self.use_item(item)

    def wheelEvent(self, event):
        """Колесо мыши листает слоты панели по кругу — как в Minecraft."""
        if not self.game_over and not self.craft_open:
            delta = event.angleDelta().y() or event.pixelDelta().y()
            self.scroll_hotbar(1 if delta < 0 else -1)

        event.accept()

    def mousePressEvent(self, event):
        """
        Щелчок по панели: левой кнопкой — выбрать слот, правой — использовать.

        Как в Minecraft, где колесо мыши и цифры берут предмет в руку,
        а применяют его правой кнопкой.
        """
        if self.game_over or self.craft_open:
            event.accept()
            return

        index = self.hotbar_slot_at(event.pos())
        if index is None:
            super().mousePressEvent(event)
            return

        if event.button() == Qt.RightButton:
            self.use_hotbar_item()
        elif event.button() == Qt.LeftButton:
            self.select_hotbar_slot(index + 1)

        event.accept()
