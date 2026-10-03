# -*- coding: utf-8 -*-
"""
Рост карты: чем дальше заходит человечек, тем больше мир.

Карта собирается чанками (см. island_game/generator.py), но не вся сразу:
пока человечек топчется по домашнему архипелагу, карта не меняется, а как
только он подходит к любому краю открытого мира — на юг, восток, север
или запад, — grow_world() приписывает к карте новые чанки, и там сразу
появляются острова, пальмы, бананы, рыба, пираты и пещеры с кладом.
Координаты уже открытых клеток при этом не меняются: карта помнит свой
сдвиг (row0, col0), поэтому рост не сдвигает ни предметы, ни пиратов.

GrowthMixin ведёт этот рост в самой игре: достраивает карту, раскладывает
находки новых островов (предметы, деревья, пиратов и пещеры) и обновляет
числа на панели — сколько на карте островов, пещер и клеток.
"""

from .config import *                # noqa: F401,F403
from .world import *                 # noqa: F401,F403


class GrowthMixin:
    """Рост карты во время игры: новые чанки, острова и пещеры."""

    def grow_map(self):
        """
        Достраивает карту у того края, к которому подошёл человечек.

        Вызывается на каждом шаге человечка: если он подошёл к краю
        открытого мира, grow_world() приписывает новые чанки с той
        стороны, а игра раскладывает по ним находки. Пока человечек
        далеко от края, ничего не происходит — карта и так достаточно
        большая. Пока он в пещере, карта тоже не растёт: мир ждёт его
        возвращения.

        Возвращает True, если карта выросла.
        """
        if self.game_over or self.in_cave:
            return False

        new_chunks = grow_world(self.world, self.player_row, self.player_col)
        if not new_chunks:
            return False

        self.add_chunks(new_chunks)
        self.growth_count += 1

        # Острова и пещеры заново считать не нужно: генератор кладёт каждый
        # остров целиком в свой чанк, поэтому к числам на панели просто
        # прибавляются острова и гроты новых чанков (и большая карта
        # не пересчитывается целиком)
        self.island_count += len([plan
                                  for plan in world_plans(self.world,
                                                          new_chunks)
                                  if plan["island"]])
        self.cave_count += len([cave for cave in self.caves
                                if chunk_of(*cave["mouth"])
                                in set(new_chunks)])

        self.set_message(
            f"Карта выросла: впереди открылись новые острова "
            f"({len(new_chunks)} чанков). Всего островов "
            f"{self.island_count}, пещер {self.cave_count}.")
        return True

    def add_chunks(self, chunks):
        """
        Раскладывает по новым чанкам всё, что придумал генератор.

        Бананы и рыба ложатся на карту как предметы, пальмы попадают
        в список деревьев, пираты встают на новые острова, а гроты
        становятся новыми пещерами-локациями.
        """
        self.items.update(build_items(self.world, chunks))
        self.trees.update(build_trees(self.world, chunks))
        self.rocks.update(build_rocks(self.world, chunks))
        self.pirates.extend(build_pirates(self.world, chunks))
        self.caves.extend(build_caves(self.world, chunks))

    def map_text(self):
        """Размер карты и сколько раз она выросла — строчка для панели."""
        size = f"{len(self.world[0])} x {len(self.world)} клеток"
        if self.growth_count:
            return f"{size}, карта росла {self.growth_count} раз"
        return size
