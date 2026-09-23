# -*- coding: utf-8 -*-
"""
Текстовая игра-квест: Выживание на необитаемом острове.
У игрока 100 здоровья и пустой инвентарь.
Каждый ход игра предлагает 3 случайных действия.
В конце каждого хода выводится статус игрока.
"""

import random

# Состояние игрока
player = {
    "health": 100,
    "inventory": [],
}


def add_item(item):
    """Добавляет предмет в инвентарь (если его ещё нет)."""
    if item not in player["inventory"]:
        player["inventory"].append(item)
        return True
    return False


def show_status(turn):
    """Выводит статус игрока в конце хода."""
    print("-" * 40)
    print(f"Ход {turn}")
    print(f"Здоровье: {player['health']}/100")
    if player["inventory"]:
        print(f"Инвентарь: {', '.join(player['inventory'])}")
    else:
        print("Инвентарь: (пусто)")
    print("-" * 40)


# ------------------------------------------------------------------
# Функции событий (каждая возвращает текст произошедшего)
# ------------------------------------------------------------------

def search_food():
    """Искать еду."""
    options = [
        ("Нашёл спелые бананы!", lambda: player.update(health=min(100, player["health"] + 10))),
        ("Нашёл кокосовые орехи!", lambda: add_item("Кокос")),
        ("Еды не нашёл, устал...", lambda: player.update(health=player["health"] - 5)),
        ("Нашёл улиток у берега и поел!", lambda: player.update(health=min(100, player["health"] + 15))),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def build_shelter():
    """Строить шалаш."""
    options = [
        ("Собрал прочный шалаш из пальмовых листьев!", lambda: add_item("Шалаш")),
        ("Шалаш готов, можно спать спокойно.", lambda: (add_item("Шалаш"), player.update(health=min(100, player["health"] + 10)))),
        ("Дерево упало и поцарапало вас!", lambda: player.update(health=player["health"] - 10)),
        ("Порезал руки, собирая ветки...", lambda: player.update(health=player["health"] - 5)),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def explore_cave():
    """Исследовать пещеру."""
    options = [
        ("В пещере нашёл обломки корабля и бутылку воды!", lambda: add_item("Бутылок с водой")),
        ("Нашёл старый нож в пещере!", lambda: add_item("Нож")),
        ("В пещере опасно, порезались о камни!", lambda: player.update(health=player["health"] - 15)),
        ("Нашёл свежие ягоды в пещере!", lambda: (add_item("Ягоды"), player.update(health=min(100, player["health"] + 5)))),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def collect_water():
    """Собрать пресную воду."""
    options = [
        ("Нашёл ручей и наполнил бутылку!", lambda: add_item("Бутылок с водой")),
        ("Собрал воду из листьев и кокоса.", lambda: (add_item("Бутылок с водой"), player.update(health=min(100, player["health"] + 5)))),
        ("Выпил только что собранную воду.", lambda: player.update(health=min(100, player["health"] + 10))),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def make_fire():
    """Развести костёр."""
    options = [
        ("Развёл костёр, стало теплее!", lambda: (add_item("Костёр"), player.update(health=min(100, player["health"] + 10)))),
        ("Дым попал в глаза, немного болит!", lambda: player.update(health=player["health"] - 5)),
        ("Не удалось разжечь, руки в саже.", lambda: None),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def fish_catch():
    """Поймать рыбу."""
    options = [
        ("Поймал рыбу на самодельную удочку!", lambda: (add_item("Рыба"), player.update(health=min(100, player["health"] + 10)))),
        ("Рыба выскользнула и укусила за палец!", lambda: player.update(health=player["health"] - 10)),
        ("Ничего не поймал, только устал.", lambda: player.update(health=player["health"] - 3)),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def signal_rescue():
    """Сделать сигнал для спасателей."""
    options = [
        ("Развёл большой костёр-сигнал!", lambda: (add_item("Сигнальный костёр"), player.update(health=min(100, player["health"] + 5)))),
        ("Написал SOS на берегу, но волна смыла надпись...", lambda: player.update(health=player["health"] - 3)),
        ("Никто не отреагировал, но вы укрепили дух.", lambda: player.update(health=min(100, player["health"] + 3))),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def rest_sleep():
    """Отдохнуть и поспать."""
    options = [
        ("Хорошо выспался, силы вернулись!", lambda: player.update(health=min(100, player["health"] + 20))),
        ("Проснулся с головной болью.", lambda: player.update(health=player["health"] - 5)),
        ("Сон был тревожным, но силы немного восстановились.", lambda: player.update(health=min(100, player["health"] + 10))),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def fight_crab():
    """Отбиться от краба."""
    options = [
        ("Отбил краба палкой!", lambda: player.update(health=min(100, player["health"] + 3))),
        ("Краб защипнул за ногу!", lambda: player.update(health=player["health"] - 8)),
        ("Краб убежал, ничего не произошло.", lambda: None),
    ]
    text, effect = random.choice(options)
    effect()
    return text


def fight_pirate():
    """
    Отбиться от пирата.

    С ножом из пещеры бой идёт легче: можно прогнать пирата
    и забрать его саблю в качестве трофея.
    """
    if "Нож" in player["inventory"]:
        options = [
            ("Вы отбились ножом и прогнали пирата!", lambda: player.update(health=player["health"] - 5)),
            ("Пират испугался ножа и уплыл на плоту!",
             lambda: (add_item("Пиратская сабля"), player.update(health=min(100, player["health"] + 5)))),
        ]
    else:
        options = [
            ("Вы отбились от пирата голыми руками, но сильно устали!",
             lambda: player.update(health=player["health"] - 15)),
            ("Пират ударил вас саблей и убежал!", lambda: player.update(health=player["health"] - 20)),
            ("Пират оказался добрым и поделился едой!",
             lambda: player.update(health=min(100, player["health"] + 5))),
        ]
    text, effect = random.choice(options)
    effect()
    return text


# ------------------------------------------------------------------
# Список всех действий и их функций
# ------------------------------------------------------------------

ACTIONS = [
    ("Искать еду", search_food),
    ("Построить шалаш", build_shelter),
    ("Исследовать пещеру", explore_cave),
    ("Собрать пресную воду", collect_water),
    ("Развести костёр", make_fire),
    ("Поймать рыбу", fish_catch),
    ("Сделать сигнал для спасателей", signal_rescue),
    ("Отдохнуть и поспать", rest_sleep),
    ("Отбиться от краба", fight_crab),
    ("Отбиться от пирата", fight_pirate),
]


def get_player_choice(num_options):
    """Просит игрока выбрать действие и возвращает валидный номер."""
    while True:
        try:
            choice = int(input("Выберите действие (1-3, 0 — выход): "))
        except ValueError:
            print("Пожалуйста, введите число.")
            continue
        if choice == 0 or 1 <= choice <= num_options:
            return choice
        print("Неверный выбор, попробуйте ещё раз.")


def main():
    """Основной цикл игры."""
    print("=" * 50)
    print("   ВЫЖИВАНИЕ НА НЕОБИТАЕМОМ ОСТРОВЕ")
    print("=" * 50)
    print("Вы очнулись на необитаемом острове.")
    print("У вас 100 здоровья и пустой инвентарь.")
    print("Выбирайте действия, чтобы выжить!")

    turn = 0

    while True:
        turn += 1
        # Выбор трёх случайных действий для этого хода
        turn_actions = random.sample(ACTIONS, 3)

        print(f"\n--- ХОД {turn} ---")
        print("Что вы хотите сделать?")
        for i, (label, _) in enumerate(turn_actions, start=1):
            print(f"  {i}) {label}")
        print("  0) Выйти из игры")

        choice = get_player_choice(len(turn_actions))

        if choice == 0:
            print("\nСпасибо за игру!")
            break

        # Выполняем выбранное действие
        label, action_fn = turn_actions[choice - 1]
        print(f"\n> Вы решили: {label}")
        print(f"Результат: {action_fn()}")

        show_status(turn)

        # Проверка проигрыша
        if player["health"] <= 0:
            print("\nК сожалению, вы не выжили на острове...")
            print("Игра окончена. Спасибо, что играли!")
            break


if __name__ == "__main__":
    main()