# -*- coding: utf-8 -*-
"""
Названия предметов с правильными формами слов: «1 банан», «2 банана»,
«5 бананов». Здесь же собирается текст рецепта («1 рыба + 2 банана»).
"""

from .config import BANANA, FISH, LOG, PATRON, STONE

def banana_word(count):
    """Возвращает слово «банан» в правильной форме: 1 банан, 2 банана, 5 бананов."""
    if count % 10 == 1 and count % 100 != 11:
        return "банан"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "банана"
    return "бананов"


def log_word(count):
    """Возвращает слово «бревно» в правильной форме: 1 бревно, 2 бревна, 5 брёвен."""
    if count % 10 == 1 and count % 100 != 11:
        return "бревно"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "бревна"
    return "брёвен"


def fish_word(count):
    """Возвращает слово «рыба» в правильной форме: 1 рыба, 2 рыбы, 5 рыб."""
    if count % 10 == 1 and count % 100 != 11:
        return "рыба"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "рыбы"
    return "рыб"


def stone_word(count):
    """Возвращает слово «камень» в правильной форме: 1 камень, 2 камня, 5 камней."""
    if count % 10 == 1 and count % 100 != 11:
        return "камень"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "камня"
    return "камней"


def patron_word(count):
    """Возвращает слово «патрон» в правильной форме: 1 патрон, 2 патрона, 5 патронов."""
    if count % 10 == 1 and count % 100 != 11:
        return "патрон"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "патрона"
    return "патронов"


def item_count_text(item, count):
    """
    Название предмета с числом в правильной форме: «2 банана», «1 рыба».

    Для еды и брёвен слово ставится в нужную форму, для остальных
    предметов (оружие, блюда) используется привычное «сабля × 2».
    """
    if item == BANANA:
        return f"{count} {banana_word(count)}"
    if item == FISH:
        return f"{count} {fish_word(count)}"
    if item == LOG:
        return f"{count} {log_word(count)}"
    if item == STONE:
        return f"{count} {stone_word(count)}"
    if item == PATRON:
        return f"{count} {patron_word(count)}"
    return f"{item} × {count}"


def ingredients_text(ingredients):
    """Перечисляет продукты рецепта: «1 рыба + 2 банана»."""
    return " + ".join(item_count_text(item, count)
                      for item, count in ingredients.items())
