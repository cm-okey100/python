# -*- coding: utf-8 -*-
"""
Действия человечка на карте: бой с пиратами, рубка деревьев, сборка
плота-лодки и сигнального костра, рыбалка с плота, готовка у костра,
еда, ход пиратов и завершение игры.
"""

import random

from .config import *                # noqa: F401,F403
from .texts import *                 # noqa: F401,F403
from .world import *                 # noqa: F401,F403


class ActionMixin:
    """Бой, рубка, плот, костёр, готовка и еда человечка."""

    # -----------------------------------------------------------------
    # Пираты, оружие и бой
    # -----------------------------------------------------------------
    def pirate_at(self, row, col):
        """Возвращает пирата, который стоит на клетке (строка, столбец)."""
        for pirate in self.pirates:
            if pirate["row"] == row and pirate["col"] == col:
                return pirate
        return None

    def villager_at(self, row, col):
        """Возвращает жителя деревни на клетке (строка, столбец) или None."""
        for villager in self.villagers:
            if villager["row"] == row and villager["col"] == col:
                return villager
        return None

    def weapon_name(self):
        """Название лучшего оружия в инвентаре (или «кулаки», если оружия нет)."""
        best_name = "кулаки"
        best_damage = PUNCH_DAMAGE

        for item in self.inventory:
            if WEAPON_DAMAGE.get(item, 0) > best_damage:
                best_name = item
                best_damage = WEAPON_DAMAGE[item]

        return best_name

    def attack_damage(self):
        """Урон человечка: лучшим оружием из инвентаря или кулаками."""
        damages = [PUNCH_DAMAGE]
        damages += [WEAPON_DAMAGE[item] for item in self.inventory
                    if item in WEAPON_DAMAGE]
        return max(damages)

    def drop_item(self, row, col, reward):
        """
        Кладёт добычу побеждённого врага на его клетку.

        Если клетка уже занята другим предметом (например, бананом из
        клада), добыча НЕ пропадает: ищется ближайшая свободная
        проходимая клетка рядом, а если и там тесно — добыча сразу
        попадает в сумку.
        """
        if (row, col) not in self.items:
            self.items[(row, col)] = reward
            return
        for radius in (1, 2, 3):
            for dr in range(-radius, radius + 1):
                for dc in range(-radius, radius + 1):
                    if max(abs(dr), abs(dc)) != radius:
                        continue
                    spot = (row + dr, col + dc)
                    if not map_inside(self.world, *spot):
                        continue
                    if self.world[spot[0]][spot[1]] not in WALKABLE:
                        continue
                    if spot in self.items:
                        continue
                    self.items[spot] = reward
                    return
        self.inventory[reward] = self.inventory.get(reward, 0) + 1

    def ready_to_attack(self):
        """Разрешает следующий удар (вызывается после небольшой паузы)."""
        self.attack_ready = True

    def attack(self, drow, dcol):
        """
        Бьёт или рубит в направлении (drow, dcol).

        Если на клетке стоит пират — человечек бьёт его, если растёт
        дерево — рубит дерево, а если там пусто — бьёт воздух.
        """
        if self.game_over:
            return False

        self.facing = (drow, dcol)
        row = self.player_row + drow
        col = self.player_col + dcol
        pirate = self.pirate_at(row, col)
        villager = self.villager_at(row, col)
        tree_strength = self.trees.get((row, col))
        rock_strength = self.rocks.get((row, col))
        ore_strength = self.ores.get((row, col))

        if (pirate is None and tree_strength is None
                and rock_strength is None and ore_strength is None
                and villager is None):
            self.set_message("Здесь никого нет — удар пришёлся по воздуху.")
            return False

        # Жители мирные: по ним не бьют, с ними торгуют
        if (villager is not None and pirate is None
                and tree_strength is None and rock_strength is None
                and ore_strength is None):
            self.set_message("Житель мирный — по нему не бьют. "
                             "С жителями торгуют (T).")
            return False

        if not self.attack_ready:
            self.set_message("Вы ещё не успели замахнуться...")
            return False

        self.attack_ready = False
        self.attack_timer.start()

        if pirate is not None:
            return self.hit_pirate(pirate, row, col)

        if tree_strength is not None:
            return self.chop_tree(row, col, tree_strength)

        if rock_strength is not None:
            return self.chop_rock(row, col, rock_strength)

        return self.chop_ore(row, col, ore_strength)

    def hit_pirate(self, pirate, row, col, damage=None, label=None):
        """
        Бьёт врага: отнимает здоровье, а когда оно кончится — убирает
        его с карты и оставляет на его месте добычу.

        Обычный пират оставляет банан, статичный босс (Корешок) — саблю,
        главарь Спут — огнестрельное оружие, а его слуги просто падают.

        damage — урон удара (по умолчанию — оружие из инвентаря или кулаки),
        label — подпись атаки в сообщении (по умолчанию «Удар (оружие)»).
        """
        if damage is None:
            damage = self.attack_damage()
        if label is None:
            label = f"Удар ({self.weapon_name()})"
        pirate["health"] -= damage

        if pirate.get("is_boss"):
            # Победа над статичным боссом (Корешок) выдаёт его добычу
            return self.hit_boss(pirate, row, col, damage, label)

        if pirate.get("is_spurt"):
            # Победа над главарём Спут отдаёт его огнестрельное оружие
            return self.kill_spurt(pirate, row, col, damage, label)

        if pirate.get("is_minion"):
            # Слуга Спут падает без особой добычи
            return self.kill_minion(pirate, row, col, damage, label)

        if pirate["health"] <= 0:
            self.pirates = [other for other in self.pirates if other is not pirate]
            self.defeated += 1
            self.drop_item(row, col, BANANA)

            if self.pirates:
                self.set_message(f"Пират повержен! Осталось пиратов: "
                                 f"{len(self.pirates)}. На месте боя лежит банан.")
            else:
                self.set_message("Все пираты повержены! "
                                 "Теперь можно спокойно собирать бананы.")
        else:
            self.set_message(f"{label}: −{damage} здоровья. "
                             f"У пирата осталось {pirate['health']}.")

        self.update()
        return True

    def hit_boss(self, boss, row, col, damage, label):
        """
        Побеждает статичного босса грота (Корешка или Стража). Пока он
        жив, стоит на месте и бьёт рядом; победив его, на его клетке
        появляется добыча.
        """
        name = boss.get("name", SPROUT_BOSS_NAME)
        if boss["health"] <= 0:
            self.pirates = [other for other in self.pirates if other is not boss]
            reward = boss.get("drops", BANANA)
            self.drop_item(row, col, reward)
            self.set_message(f"{name} повержен! Выпадает {reward} — "
                             f"шагните на эту клетку, чтобы подобрать.")
        else:
            self.set_message(f"{label}: −{damage} здоровья. "
                             f"У {name} осталось {boss['health']}.")

        self.update()
        return True

    def kill_spurt(self, boss, row, col, damage, label):
        """
        Побеждает главаря Спут: когда его здоровье кончится, он отступает,
        а вместе с ним сходят его слуги; на его клетке появляется добыча —
        огнестрельное оружие, которое нужно подобрать.
        """
        if boss["health"] <= 0:
            # Спут повержен: убиваем его и всех его слуг
            self.pirates = [other for other in self.pirates
                            if other is not boss and not other.get("is_minion")]
            self.defeated += 1
            reward = boss.get("drops", BANANA)
            self.drop_item(row, col, reward)
            self.set_message(f"{SPURT_NAME} повержен! Он отступает, "
                             f"а из-под него торчит {reward} — шагните на "
                             f"эту клетку, чтобы подобрать.")
        else:
            self.set_message(f"{label}: −{damage} здоровья. "
                             f"У {SPURT_NAME} осталось {boss['health']}.")

        self.update()
        return True

    def kill_minion(self, minion, row, col, damage, label):
        """
        Побеждает слугу Спут: когда её здоровье кончится, она падает,
        а на её клетке появляется добыча (по умолчанию — банан).
        """
        if minion["health"] <= 0:
            self.pirates = [other for other in self.pirates if other is not minion]
            self.defeated += 1
            reward = minion.get("drops", BANANA)
            self.drop_item(row, col, reward)
            self.set_message("Слуга Спут упокоилась. На её месте лежит "
                             f"{reward}.")
        else:
            self.set_message(f"{label}: −{damage} здоровья. "
                             f"У слуги осталось {minion['health']}.")

        self.update()
        return True

    # -----------------------------------------------------------------
    # Дальнобойный выстрел ракетницей (патроны, клавиша X)
    # -----------------------------------------------------------------
    def fire_range(self):
        """
        Дальность выстрела в клетках вдоль взгляда.

        Автомат бьёт на AUTOMATIC_RANGE клеток, ракетница на FIRE_RANGE,
        а лук — на BOW_RANGE (короче, зато стрелы дешёвые).
        """
        if self.inventory.get(AUTOMATIC, 0) > 0:
            return AUTOMATIC_RANGE
        if self.inventory.get(PATRON, 0) > 0:
            return FIRE_RANGE
        return BOW_RANGE

    def line_of_sight(self):
        """
        Ищет клетку, в которую попадёт выстрел, вдоль взгляда.

        Идём клетка за клеткой в направлении self.facing: встреченный
        пират — цель, непроходимая клетка (дерево, камень, вода) — то,
        во что упрётся пуля, а если не встретилось ничего — пуля летит
        до предела дальности (см. fire_range) и гаснет в пустоте.
        Возвращаем (пират или None, (row, col)) — клетку попадания.
        """
        drow, dcol = self.facing
        row = self.player_row
        col = self.player_col
        for _ in range(self.fire_range()):
            row += drow
            col += dcol
            if not map_inside(self.world, row, col):
                row -= drow
                col -= dcol
                break
            pirate = self.pirate_at(row, col)
            if pirate is not None:
                return pirate, (row, col)
            if self.world[row][col] not in WALKABLE:
                return None, (row, col)
        return None, (row, col)

    def fire(self):
        """
        Выстрел по клавише X в сторону, куда смотрит человечек.

        Боезапас выбирается сам: с патронами стреляет ракетница (или
        автомат — очередью), без патронов, но со стрелами — лук. Пуля
        или стрела летит вдоль взгляда и бьёт первое, что встретится —
        пирата, дерево или скалу, а в пустоту просто улетает. Урон
        наносится, когда пуля долетит (см. on_bullet_tick).
        """
        if self.game_over:
            return False

        # Сигнальная ракетница — не оружие, а победа: выстрел в небо,
        # и спасатели забирают человечка (то же, что «использовать»)
        if self.inventory.get(FLARE_GUN, 0) > 0:
            self.finish_game("Спасатели увидели сигнальную ракетницу "
                             "и забрали человечка с острова! Esc — в меню, "
                             "чтобы сыграть снова.",
                             won=True, reason=WIN_FLARE_GUN)
            return True

        patrons = self.inventory.get(PATRON, 0)
        arrows = self.inventory.get(ARROW, 0)

        if patrons <= 0 and arrows <= 0:
            self.set_message("Боезапас кончился: патроны и стрелы "
                             "мастерят в мастерской (K).")
            return False

        pirate, (row, col) = self.line_of_sight()

        if patrons > 0:
            # Огнестрел приоритетнее: очередь из автомата или одиночный
            # выстрел ракетницы
            if self.inventory.get(AUTOMATIC, 0) > 0:
                shots = min(AUTOMATIC_BURST, patrons)
                shot_damage = AUTOMATIC_SHOT_DAMAGE
                label = f"Выстрел ({AUTOMATIC})"
            else:
                shots = 1
                shot_damage = PATRON_DAMAGE
                label = f"Выстрел ({FIREWEAPON})"
            self.inventory[PATRON] -= shots
        else:
            # Лук: стрелы дешёвые, но и бьёт слабее огнестрела
            if self.inventory.get(BOW, 0) <= 0:
                self.set_message("Стрелы есть, а лука нет — смастерите "
                                 "лук в мастерской (K).")
                return False
            shots = 1
            shot_damage = ARROW_DAMAGE
            label = f"Выстрел ({BOW})"
            self.inventory[ARROW] -= 1

        # Создаём пули: очередь вылетает пуля за пулей, поэтому у каждой
        # следующей — задержка в несколько тиков анимации
        for index in range(shots):
            bullet = {
                "row": float(self.player_row),
                "col": float(self.player_col),
                "target_row": row,
                "target_col": col,
                "pirate": pirate,
                "damage": shot_damage,
                "label": label,
                "delay": index * AUTOMATIC_BURST_TICKS,
            }
            self.bullets.append(bullet)

        if shots > 1:
            self.set_message(f"Очередь! Потрачено {shots} {patron_word(shots)}.")
        elif patrons > 0:
            self.set_message("Выстрел! Патрон израсходован.")
        else:
            self.set_message("Выстрел! Стрела израсходована.")
        self.attack_ready = False
        self.attack_timer.start()
        self.bullet_timer.start()
        self.update()
        return True

    def on_bullet_tick(self):
        """
        Продвигает каждую пулю на BULLET_STEP клеток к цели.

        Пули очереди ждут свою задержку (delay тиков), поэтому вылетают
        одна за другой. Когда пуля достигает целевой клетки — наносит
        урон пирату и удаляется из списка. Таймер останавливается,
        когда все пули долетели.
        """
        still_flying = []
        for b in self.bullets:
            if b.get("delay", 0) > 0:
                # Пуля очереди ещё не вылетела — ждём свой тик
                b["delay"] -= 1
                still_flying.append(b)
                continue

            dr = b["target_row"] - b["row"]
            dc = b["target_col"] - b["col"]
            dist = (dr * dr + dc * dc) ** 0.5

            if dist <= BULLET_STEP:
                # Пуля достигла клетки попадания
                b["row"] = float(b["target_row"])
                b["col"] = float(b["target_col"])
                self.bullet_hit(b)
            else:
                # Продвигаем пулю на один шаг в сторону цели
                b["row"] += dr / dist * BULLET_STEP
                b["col"] += dc / dist * BULLET_STEP
                still_flying.append(b)

        self.bullets = still_flying
        if not self.bullets:
            self.bullet_timer.stop()
        self.update()

    def bullet_hit(self, bullet):
        """
        Пуля долетела до клетки попадания: бьёт пирата, дерево или скалу,
        а в пустую клетку или в воду просто гаснет — патрон при этом уже
        потрачен (см. fire).
        """
        pirate = bullet.get("pirate")
        if pirate is not None and pirate in self.pirates:
            self.hit_pirate(pirate, bullet["target_row"],
                            bullet["target_col"], damage=bullet["damage"],
                            label=bullet["label"])
            return

        row, col = bullet["target_row"], bullet["target_col"]
        if (row, col) in self.trees:
            self.shoot_tree(row, col, bullet["damage"])
        elif (row, col) in self.rocks:
            self.shoot_rock(row, col, bullet["damage"])
        elif map_inside(self.world, row, col) \
                and self.world[row][col] in (WATER, RAFT):
            self.set_message("Пуля утонула в море.")

    def shoot_tree(self, row, col, damage):
        """
        Пуля попадает в дерево: отнимает у него прочность, как удар,
        и срубленное выстрелом дерево по-прежнему даёт брёвна.
        """
        strength = self.trees[(row, col)]
        left = strength - damage

        if left > 0:
            self.trees[(row, col)] = left
            self.set_message(f"Пуля в дерево: −{damage} прочности. "
                             f"Дерево ещё стоит: осталось {left}.")
            self.update()
            return True

        self.trees.pop((row, col), None)
        self.world[row][col] = GRASS
        self.inventory[LOG] = self.inventory.get(LOG, 0) + LOGS_PER_TREE
        self.wood_collected += LOGS_PER_TREE
        self.set_message(f"Выстрел срубил дерево! Получено {LOGS_PER_TREE} "
                         f"{log_word(LOGS_PER_TREE)}.")
        self.update()
        return True

    def shoot_rock(self, row, col, damage):
        """
        Пуля попадает в скалу: отнимает у неё прочность, как удар,
        и расколотая выстрелом скала по-прежнему даёт камни.
        """
        strength = self.rocks[(row, col)]
        left = strength - damage

        if left > 0:
            self.rocks[(row, col)] = left
            self.set_message(f"Пуля в скалу: −{damage} прочности. "
                             f"Скала ещё стоит: осталось {left}.")
            self.update()
            return True

        self.rocks.pop((row, col), None)
        self.world[row][col] = GRASS
        self.inventory[STONE] = self.inventory.get(STONE, 0) + STONES_PER_ROCK
        self.stone_collected += STONES_PER_ROCK
        self.set_message(f"Выстрел расколол скалу! Получено "
                         f"{STONES_PER_ROCK} {stone_word(STONES_PER_ROCK)}.")
        self.update()
        return True

    # -----------------------------------------------------------------
    # Деревня жителей: торговля (клавиша T)
    # -----------------------------------------------------------------
    def trade_text(self, trade):
        """Строка обмена: «2 банана → 2 патрона»."""
        return (f"{ingredients_text(trade['give'])} → "
                f"{ingredients_text(trade['get'])}")

    def trade(self):
        """
        Торговля по клавише T: лицом к жителю поменять товары.

        У каждого жителя свой обмен из таблицы VILLAGE_TRADES: если
        нужный товар в сумке есть, обмен происходит сразу, иначе
        житель просто напоминает, что ждёт.
        """
        if self.game_over:
            return False

        drow, dcol = self.facing
        row = self.player_row + drow
        col = self.player_col + dcol
        villager = self.villager_at(row, col)

        if villager is None:
            self.set_message("Торгуют с жителями деревни: подойдите "
                             "к жителю и повернитесь к нему (T).")
            return False

        trade = VILLAGE_TRADES[villager["trade"]]
        enough = all(self.inventory.get(item, 0) >= count
                     for item, count in trade["give"].items())
        if not enough:
            self.set_message(f"Житель предлагает: {self.trade_text(trade)}. "
                             f"Не хватает товара.")
            return False

        self.take_items(trade["give"])
        for item, count in trade["get"].items():
            self.inventory[item] = self.inventory.get(item, 0) + count

        self.set_message(f"Обменялись: {self.trade_text(trade)}. "
                         f"В инвентаре: {self.inventory_text()}")
        self.update()
        return True

    def villagers_step(self):
        """
        Ход жителей деревни: бродят возле хижин, обходя друг друга
        и человечка. Пираты на них не охотятся, а жители никого не бьют.
        """
        for villager in self.villagers:
            position = (villager["row"], villager["col"])
            blocked = {(other["row"], other["col"])
                       for other in self.villagers if other is not villager}
            blocked.add((self.player_row, self.player_col))

            step = patrol_step(self.world, position, blocked)
            if step is not None and manhattan(step, VILLAGE_CENTER) <= VILLAGE_RADIUS:
                villager["row"], villager["col"] = step

    def chop_tree(self, row, col, strength):
        """
        Рубит дерево: отнимает у него прочность, а срубленное дерево
        открывает проход и даёт брёвна.

        Брёвна нужны и для сигнального костра, и для плота. Топором
        дерево валится втрое быстрее, чем палкой или кулаками, а
        железным топором — в пять раз.
        """
        damage = self.attack_damage()
        if self.weapon_name() == AXE:
            damage *= AXE_TREE_BONUS
        elif self.weapon_name() == IRON_AXE:
            damage *= IRON_TOOL_BONUS

        left = strength - damage

        if left > 0:
            self.trees[(row, col)] = left
            self.set_message(f"Удар ({self.weapon_name()}): −{damage} прочности. "
                             f"Дерево ещё стоит: осталось {left}.")
            self.update()
            return True

        # Дерево срублено: клетка становится травой, а человечек
        # забирает брёвна в инвентарь
        self.trees.pop((row, col), None)
        self.world[row][col] = GRASS
        self.inventory[LOG] = self.inventory.get(LOG, 0) + LOGS_PER_TREE
        self.wood_collected += LOGS_PER_TREE

        self.set_message(f"Дерево срублено! Получено {LOGS_PER_TREE} "
                         f"{log_word(LOGS_PER_TREE)}. В инвентаре: "
                         f"{self.inventory_text()}")
        self.update()
        return True

    def chop_rock(self, row, col, strength):
        """
        Разбивает скалу: отнимает у неё прочность, а расколотая скала
        даёт камни, из которых в мастерской (K) мастерят оружие.

        Скала лежит на месте, пока у неё есть прочность; когда она
        треснула — клетка становится травой, и по ней можно ходить.
        Кирка крошит камень втрое быстрее, как топор крошит дерево,
        а железная кирка — в пять раз.
        """
        damage = self.attack_damage()
        if self.weapon_name() == PICKAXE:
            damage *= PICKAXE_ROCK_BONUS
        elif self.weapon_name() == IRON_PICKAXE:
            damage *= IRON_TOOL_BONUS

        left = strength - damage

        if left > 0:
            self.rocks[(row, col)] = left
            self.set_message(f"Удар ({self.weapon_name()}): −{damage} прочности. "
                             f"Скала ещё стоит: осталось {left}.")
            self.update()
            return True

        # Скала расколота: клетка становится травой, а человечек
        # забирает камни в инвентарь
        self.rocks.pop((row, col), None)
        self.world[row][col] = GRASS
        self.inventory[STONE] = self.inventory.get(STONE, 0) + STONES_PER_ROCK
        self.stone_collected += STONES_PER_ROCK

        self.set_message(f"Скала расколота! Получено {STONES_PER_ROCK} "
                         f"{stone_word(STONES_PER_ROCK)}. В инвентаре: "
                         f"{self.inventory_text()}")
        self.update()
        return True

    def chop_ore(self, row, col, strength):
        """
        Выбивает рудную жилу в гроте: отнимает у неё прочность, а
        выбитая жила даёт руду для переплавки у печи.

        Жила лежит на месте, пока у неё есть прочность; когда она
        выбита — клетка становится полом грота. Кирка крошит жилу
        втрое быстрее, как скалу, а железная кирка — в пять раз.
        """
        damage = self.attack_damage()
        if self.weapon_name() == PICKAXE:
            damage *= PICKAXE_ROCK_BONUS
        elif self.weapon_name() == IRON_PICKAXE:
            damage *= IRON_TOOL_BONUS

        left = strength - damage

        if left > 0:
            self.ores[(row, col)] = left
            self.set_message(f"Удар ({self.weapon_name()}): −{damage} прочности. "
                             f"Жила ещё держится: осталось {left}.")
            self.update()
            return True

        self.ores.pop((row, col), None)
        self.world[row][col] = CAVE
        self.inventory[ORE_ITEM] = self.inventory.get(ORE_ITEM, 0) + ORES_PER_NODE

        self.set_message(f"Рудная жила выбита! Получено {ORES_PER_NODE} "
                         f"{item_count_text(ORE_ITEM, ORES_PER_NODE)}. "
                         f"В инвентаре: {self.inventory_text()}")
        self.update()
        return True

    # -----------------------------------------------------------------
    # Сборка плота и сигнального костра
    # -----------------------------------------------------------------
    def logs_in_inventory(self):
        """Сколько брёвен лежит у человечка в инвентаре."""
        return self.inventory.get(LOG, 0)

    def take_logs(self, count):
        """Забирает брёвна из инвентаря на постройку."""
        left = self.logs_in_inventory() - count
        if left > 0:
            self.inventory[LOG] = left
        else:
            self.inventory.pop(LOG, None)
        return left

    def build(self):
        """
        Строительство по клавише B.

        С печью в сумке и взглядом на ровную клетку человечек ставит
        печь (на острове — на траву или песок, в гроте — на пол), а на
        берегу брёвна складываются в плот. Сигнальный костёр больше
        не спасает: сигнал подают только ракетницей из грота Стража.
        """
        if self.game_over:
            return False

        # Печь ставят первой: с ней в сумке B ставит печь, только когда
        # человечек смотрит на ровную землю или на пол грота
        if self.inventory.get(FURNACE_ITEM, 0) > 0:
            drow, dcol = self.facing
            row = self.player_row + drow
            col = self.player_col + dcol
            if (map_inside(self.world, row, col)
                    and self.world[row][col] in {GRASS, SAND, CAVE}):
                return self.place_furnace(row, col)

        if self.in_cave:
            self.set_message("В пещере ничего не собрать: плот делают "
                             "на берегу. Выход из грота — лестница.")
            return False

        # Сигнальный костёр больше не спасает: дым спасатели не видят.
        # Сигнал подают только сигнальной ракетницей из грота Стража.
        if self.world[self.player_row][self.player_col] == FIRE:
            self.set_message("Сигнальный костёр больше не спасает: дым "
                             "спасатели не видят. Сигнал подают только "
                             "сигнальной ракетницей из грота Стража.")
            return False

        return self.build_raft()

    def place_furnace(self, row, col):
        """
        Ставит печь на клетку, на которую смотрит человечек.

        Печь — переносная: ставится на траву, песок или пол грота,
        остаётся на месте до конца партии. Рядом с ней руду плавят
        в слитки (клавиша P).
        """
        self.take_items({FURNACE_ITEM: 1})
        self.world[row][col] = FURNACE

        self.set_message("Печь стоит! Встань рядом, повернись к ней "
                         "и плавь руду (V): 1 руда + 1 бревно = 1 слиток.")
        self.update()
        return True

    def build_raft(self):
        """
        Собирает плот из брёвен на морской клетке перед человечком.

        Плот строят у самой воды: клетка, в которую смотрит человечек,
        должна быть морем. Готовый плот остаётся на воде, и по нему
        пираты ходить не могут — взойти на борт можно, только шагнув
        в плот. Уплыть на плоту домой нельзя, зато на нём доплывают
        до дальних островов, где тоже есть еда и лес.
        """
        if self.game_over:
            return False

        if self.raft_spot is not None:
            self.set_message("Плот уже собран — шагните в него, "
                             "чтобы взойти на борт.")
            return False

        if self.facing not in sea_neighbors(self.world, self.player_row,
                                            self.player_col):
            self.set_message("Плот собирают у самой воды: встаньте на пляж "
                             "и повернитесь к морю.")
            return False

        logs = self.logs_in_inventory()
        if logs < RAFT_LOGS:
            self.set_message(f"Для плота нужно {RAFT_LOGS} "
                             f"{log_word(RAFT_LOGS)}, а у человечка только "
                             f"{logs} {log_word(logs)}.")
            return False

        drow, dcol = self.facing
        row = self.player_row + drow
        col = self.player_col + dcol

        self.take_logs(RAFT_LOGS)
        self.world[row][col] = RAFT
        self.raft_spot = (row, col)

        self.set_message(f"Плот собран из {RAFT_LOGS} брёвен! Шагните в него "
                         f"и гребите к другим островам — G: рыбачить.")
        self.update()
        return True

    def board_raft(self, row, col):
        """
        Человечек забирается на собранный плот и становится на борт.

        С плота можно грести по любой морской клетке, рыбачить (G), сойти
        обратно на берег, а если это берег другого острова — пойти по нему
        пешком. За край карты плот не выходит: там открытое море.
        """
        if self.game_over:
            return False

        self.on_raft = True
        self.player_row = row
        self.player_col = col
        self.raft_spot = (row, col)
        self.steps += 1

        self.set_message("Человечек взошёл на плот. Гребите стрелками "
                         "к острову, G — рыбачить, шаг на берег — сойти "
                         "на сушу.")
        self.update()
        return True

    def sail_to(self, row, col):
        """
        Гребёт на плоту к морской клетке: плот плывёт вместе с человечком.

        Клетка, с которой плот уплыл, снова становится водой, поэтому плот
        всегда находится там, где стоит человечек.
        """
        if not self.on_raft:
            return False

        self.world[self.player_row][self.player_col] = WATER
        self.world[row][col] = RAFT
        self.player_row = row
        self.player_col = col
        self.raft_spot = (row, col)
        self.steps += 1

        self.update()
        return True

    def stop_at_map_edge(self):
        """
        Плот доходит до края карты и дальше не идёт.

        Обычно этого не случается: карта растёт во все стороны, и у любого
        её края генератор приписывает новые чанки (см. island_game/growth.py).
        Но если расти дальше некуда, человечек остаётся на месте, а
        подсказка напоминает, что плот — это лодка для поездок между
        островами, а домой забирают только спасатели по сигнальному костру.
        """
        if not self.on_raft:
            return False

        self.set_message("Дальше — край открытого моря: плыть некуда. "
                         "Гребите к берегу другого острова.")
        self.update()
        return False

    def fishing_luck(self):
        """
        Шанс улова с плота: удочка и сеть из мастерской его повышают.

        Без снастей рыба клюёт как раньше (FISHING_LUCK), а со снастями
        шанс растёт и не поднимается выше FISHING_LUCK_MAX.
        """
        luck = FISHING_LUCK
        if self.inventory.get(FISHING_ROD, 0) > 0:
            luck += FISHING_ROD_BONUS
        if self.inventory.get(NET, 0) > 0:
            luck += FISHING_NET_BONUS
        return min(FISHING_LUCK_MAX, luck)

    def fish_from_raft(self):
        """
        Рыбалка по клавише G: с плота человечек забрасывает удочку в море.

        Рыбачить можно только с плота — с берега рыба пугается. Иногда
        рыба срывается с крючка, тогда человечек остаётся без улова,
        а удочка и сеть из мастерской делают клёв чаще.
        """
        if self.game_over:
            return False

        on_water = self.world[self.player_row][self.player_col] == RAFT
        if not (self.on_raft and on_water):
            self.set_message("Рыбачат с плота: соберите плот (B у моря), "
                             "взойдите на него и забросьте удочку (G).")
            return False

        if random.random() < self.fishing_luck():
            self.inventory[FISH] = self.inventory.get(FISH, 0) + 1
            self.fish_caught += 1

            count = self.inventory[FISH]
            self.set_message(f"Рыба клюнула! В сумке {count} "
                             f"{fish_word(count)} — её варят у костра (C).")
            self.update()
            return True

        self.set_message("Рыба сорвалась с крючка — попробуйте ещё раз.")
        self.update()
        return False

    def move_delay(self):
        """
        Задержка между шагами при ходьбе.

        С веслом из мастерской человечек гребёт на плоту быстрее, поэтому
        шаги идут чаще (см. RAFT_PADDLE_DELAY_MS).
        """
        if self.on_raft and self.inventory.get(PADDLE, 0) > 0:
            return RAFT_PADDLE_DELAY_MS
        return MOVE_DELAY_MS

    # -----------------------------------------------------------------
    # Готовка прямо на карте: котелок на костре, рецепты и еда
    # -----------------------------------------------------------------
    def take_items(self, ingredients):
        """Забирает продукты из инвентаря: {продукт: сколько штук}."""
        for item, count in ingredients.items():
            left = self.inventory.get(item, 0) - count
            if left > 0:
                self.inventory[item] = left
            else:
                self.inventory.pop(item, None)

    def available_recipe(self):
        """
        Возвращает самое сытное блюдо, на которое хватает продуктов.

        Рецепты (RECIPES) идут от сытных к простым, поэтому первое
        подходящее — самое полезное, а None означает «готовить не из чего».
        """
        for recipe in RECIPES:
            if all(self.inventory.get(item, 0) >= count
                   for item, count in recipe["ingredients"].items()):
                return recipe
        return None

    def best_dish(self):
        """Возвращает самое сытное готовое блюдо из сумки (или None)."""
        dishes = [dish for dish in DISH_HEAL if self.inventory.get(dish, 0) > 0]
        if not dishes:
            return None
        return max(dishes, key=lambda dish: DISH_HEAL[dish])

    def fire_tile(self):
        """
        Возвращает клетку костра, у которой человечек может готовить.

        Костёр — это плита прямо на карте: готовить можно, стоя на клетке
        с костром или рядом с ней, глядя на огонь. Если костра ни на своей
        клетке, ни перед человечком нет, возвращает None.
        """
        if self.world[self.player_row][self.player_col] == FIRE:
            return (self.player_row, self.player_col)

        drow, dcol = self.facing
        row = self.player_row + drow
        col = self.player_col + dcol
        if not map_inside(self.world, row, col):
            return None
        if self.world[row][col] == FIRE:
            return (row, col)
        return None

    def cook_left_seconds(self):
        """Сколько секунд блюду ещё вариться в котелке на костре."""
        if self.cooking is None:
            return 0

        # remainingTime() у Qt иногда чуть больше интервала, поэтому
        # показываем не больше, чем блюдо варится всего
        left = self.cook_timer.remainingTime()
        if left < 0 or left > COOK_TIME_MS:
            left = COOK_TIME_MS
        return max(1, (left + 999) // 1000)

    def cook(self):
        """
        Готовка по клавише C: человечек ставит котелок на костёр.

        Костёр — плита прямо на карте: готовить можно, стоя на его клетке
        или рядом с ним, глядя на огонь. Продукты и бревно на огонь
        списываются сразу, а блюдо варится COOK_TIME_MS миллисекунд: пока
        над котелком поднимается пар, в панели видно, что варится, а потом
        блюдо само попадает в инвентарь (см. finish_cooking).
        """
        if self.game_over:
            return False

        if self.cooking is not None:
            dish = self.cooking["dish"]
            self.set_message(f"В котелке уже варится «{dish}» — осталось "
                             f"{self.cook_left_seconds()} с.")
            return False

        if self.fire_tile() is None:
            self.set_message("Готовят прямо на карте, у костра: встаньте "
                             "на клетку с огнём или повернитесь к нему.")
            return False

        logs = self.logs_in_inventory()
        if logs < COOK_LOGS:
            self.set_message(f"Для огня под блюдо нужно {COOK_LOGS} "
                             f"{log_word(COOK_LOGS)}, а у человечка только "
                             f"{logs} {log_word(logs)}. Срубите дерево.")
            return False

        recipe = self.available_recipe()
        if recipe is None:
            self.set_message("Готовить не из чего: нужны бананы или сырая "
                             "рыба. Поищите продукты на острове.")
            return False

        self.take_items(recipe["ingredients"])
        self.take_logs(COOK_LOGS)
        self.cooking = recipe
        self.cook_timer.start()

        self.set_message(f"Котелок на костре: варится «{recipe['dish']}» из "
                         f"{ingredients_text(recipe['ingredients'])}. "
                         f"Будет готово через {COOK_TIME_MS // 1000} с.")
        self.update()
        return True

    def finish_cooking(self):
        """
        Снимает готовое блюдо с костра (вызывается по таймеру готовки).

        Котелок стоит на костре прямо на карте, поэтому блюдо доварится,
        даже если человечек успел отойти по делам.
        """
        if self.cooking is None:
            return False

        recipe = self.cooking
        self.cooking = None
        self.cook_timer.stop()

        dish = recipe["dish"]
        self.inventory[dish] = self.inventory.get(dish, 0) + 1
        self.cooked += 1

        self.set_message(f"Готово: {dish}! Съешьте его (E) — это "
                         f"+{recipe['heal']} здоровья.")
        self.update()
        return True

    # -----------------------------------------------------------------
    # Печь и плавка: руда из гротов становится слитками (клавиша P)
    # -----------------------------------------------------------------
    def furnace_tile(self):
        """
        Возвращает клетку печи, у которой человечек может плавить.

        Печь — это непроходимая клетка, поэтому плавят, повернувшись
        к ней, как к костру при готовке. Если печи рядом нет,
        возвращает None.
        """
        drow, dcol = self.facing
        row = self.player_row + drow
        col = self.player_col + dcol
        if not map_inside(self.world, row, col):
            return None
        if self.world[row][col] == FURNACE:
            return (row, col)
        return None

    def smelt_left_seconds(self):
        """Сколько секунд руде ещё плавиться в печи."""
        if self.smelting is None:
            return 0

        # remainingTime() у Qt иногда чуть больше интервала, поэтому
        # показываем не больше, чем руда плавится всего
        left = self.smelt_timer.remainingTime()
        if left < 0 or left > SMELT_TIME_MS:
            left = SMELT_TIME_MS
        return max(1, (left + 999) // 1000)

    def smelt(self):
        """
        Плавка по клавише P: человечек кладёт руду и бревно в печь,
        а готовый слиток вынимает через SMELT_TIME_MS (см. finish_smelting).

        Плавить можно, только стоя рядом с печью и повернувшись к ней.
        """
        if self.game_over:
            return False

        if self.smelting is not None:
            self.set_message(f"В печи уже плавится руда — осталось "
                             f"{self.smelt_left_seconds()} с.")
            return False

        if self.furnace_tile() is None:
            self.set_message("Плавят у печи: смастерите её (K), поставьте "
                             "на землю (B) и повернитесь к ней.")
            return False

        if self.inventory.get(ORE_ITEM, 0) < SMELT_ORE:
            self.set_message("Плавить нечего: руду киркой выбивают "
                             "из жил в пещерах.")
            return False

        logs = self.logs_in_inventory()
        if logs < SMELT_LOGS:
            self.set_message(f"На огонь под плавку нужно {SMELT_LOGS} "
                             f"{log_word(SMELT_LOGS)}, а у человечка только "
                             f"{logs} {log_word(logs)}. Срубите дерево.")
            return False

        self.take_items({ORE_ITEM: SMELT_ORE})
        self.take_logs(SMELT_LOGS)
        self.smelting = True
        self.smelt_timer.start()

        self.set_message(f"Печь гудит: плавится руда (бревно ушло на огонь). "
                         f"Слиток будет через {SMELT_TIME_MS // 1000} с.")
        self.update()
        return True

    def finish_smelting(self):
        """
        Вынимает готовый слиток из печи (вызывается по таймеру плавки).

        Печь стоит на месте, поэтому руда доплавится, даже если человечек
        успел отойти по делам — ровно как блюдо на костре.
        """
        if self.smelting is None:
            return False

        self.smelting = None
        self.smelt_timer.stop()
        self.inventory[INGOT] = self.inventory.get(INGOT, 0) + 1

        self.set_message(f"Готов слиток! Из слитков в мастерской (K) "
                         f"выходят железные инструменты и меч. "
                         f"В инвентаре: {self.inventory_text()}")
        self.update()
        return True

    def eat_dish(self, dish):
        """
        Съедает готовое блюдо и возвращает здоровье по его рецепту.

        Так человечек ест выбранное блюдо: из панели быстрого доступа
        и из сумки блюдо берётся по выбору игрока, а когда панель пуста,
        клавиша E кормит самым сытным блюдом из сумки.
        """
        if self.game_over or self.inventory.get(dish, 0) <= 0:
            return False

        self.take_items({dish: 1})
        heal = DISH_HEAL[dish]
        self.health = min(PLAYER_MAX_HEALTH, self.health + heal)
        self.hunger = min(HUNGER_MAX, self.hunger + heal)
        self.meals += 1

        self.set_message(f"Съедено: {dish} (+{heal} здоровья и сытости). "
                         f"Здоровье: {self.health}/{PLAYER_MAX_HEALTH}.")
        self.update()
        return True

    def eat_raw_banana(self):
        """Съедает сырой банан: он сытный мало, но немного подкрепляет."""
        if self.game_over or self.inventory.get(BANANA, 0) <= 0:
            return False

        self.take_items({BANANA: 1})
        self.health = min(PLAYER_MAX_HEALTH, self.health + RAW_BANANA_HEAL)
        self.hunger = min(HUNGER_MAX, self.hunger + RAW_BANANA_HEAL)
        self.meals += 1

        self.set_message(f"Сырой банан — так себе еда (+{RAW_BANANA_HEAL} "
                         f"здоровья и сытости). У костра из бананов выйдет "
                         f"сытнее. Здоровье: {self.health}/{PLAYER_MAX_HEALTH}.")
        self.update()
        return True

    def use_best_medicine(self):
        """
        Применяет по клавише R самое сильное снадобье из сумки:
        аптечку, отвар или бинт (в этом порядке).

        Как и с едой: человечек берёт лучшее, что есть. Если снадобий
        нет — напоминает, где их мастерят.
        """
        if self.game_over:
            return False

        for item in (FIRST_AID, MEDICINE, BANDAGE):
            if self.inventory.get(item, 0) > 0:
                return self.use_medicine(item)

        self.set_message("Снадобий нет: бинт, отвар и аптечку мастерят "
                         "в мастерской (K).")
        return False

    def use_medicine(self, item):
        """
        Применяет снадобье из мастерской: бинт, отвар или аптечку.

        Снадобье тратится и возвращает здоровье — как готовое блюдо,
        только крепче. Это то, что человечек мастерит не из оружия.
        """
        if self.game_over or self.inventory.get(item, 0) <= 0:
            return False

        heal = CRAFT_HEAL[item]
        self.take_items({item: 1})
        self.health = min(PLAYER_MAX_HEALTH, self.health + heal)

        self.set_message(f"Применено: {item} (+{heal} здоровья). "
                         f"Здоровье: {self.health}/{PLAYER_MAX_HEALTH}.")
        self.update()
        return True

    def eat(self):
        """
        Еда человечка: он съедает самое сытное готовое блюдо из сумки.

        Так клавиша E работает, когда в панели быстрого доступа ничего
        не выбрано. Готовое блюдо возвращает столько здоровья, сколько
        записано в рецепте. Если блюд нет, можно съесть сырой банан —
        он сытный мало, а сырую рыбу есть нельзя: её сначала варят
        на костре.
        """
        if self.game_over:
            return False

        dish = self.best_dish()
        if dish is not None:
            return self.eat_dish(dish)

        if self.inventory.get(BANANA, 0) > 0:
            return self.eat_raw_banana()

        if self.inventory.get(FISH, 0) > 0:
            self.set_message(FISH_RAW_REFUSAL)
            return False

        self.set_message("В сумке нет еды: поищите бананы под пальмами "
                         "и рыбу на берегу.")
        return False

    def on_hunger_tick(self):
        """
        Тик голода: сытость тратится со временем, пока идёт игра.

        Сытость кончилась — человечек слабеет от голода и теряет
        здоровье, пока не поест. Предупреждаем один раз, когда сытость
        опускается ниже HUNGER_WARN, и каждый тик на нуле.
        """
        if self.game_over:
            return

        was_hungry = self.hunger < HUNGER_WARN
        self.hunger = max(0, self.hunger - HUNGER_LOSS)

        if self.hunger <= 0:
            self.hurt_player(STARVE_DAMAGE,
                             "Человечек голодает! −1 здоровья. "
                             "Съешьте банан или блюдо (E).")
            if self.game_over:
                # надпись про пиратов тут ни при чём — поправим её
                self.message = ("Человечек ослаб от голода. Нажмите Esc, "
                                "чтобы выйти в меню.")
                self.defeat_title = "Голод одолел человечка!"
                self.update()
        elif self.hunger < HUNGER_WARN and not was_hungry:
            self.set_message("Человечек проголодался — пора поесть: "
                             "бананы и блюда восстанавливают сытость.")
        else:
            self.update()

    def hurt_player(self, amount, message):
        """
        Отнимает здоровье у человечка и проверяет, не проиграл ли он.

        Кольчуга из четырёх слитков и шлем смягчают каждый удар:
        пока они в сумке, урон снижается на ARMOR_BLOCK и HELMET_BLOCK
        соответственно (но не ниже единицы).
        """
        if self.inventory.get(CHAINMAIL, 0) > 0:
            amount = max(1, amount - ARMOR_BLOCK)
            message = f"{message} Кольчуга смягчила удар."
        if self.inventory.get(HELMET, 0) > 0:
            amount = max(1, amount - HELMET_BLOCK)
            message = f"{message} Шлем смягчил удар."

        self.health = max(0, self.health - amount)

        if self.health <= 0:
            self.finish_game()
        else:
            self.set_message(message)

    def on_pirate_timer(self):
        """
        Ход врагов: на острове бродят пираты, а в гроте — Спут со слугами.

        Пираты замечают человечка в радиусе PIRATE_ALERT_RADIUS, обходят
        деревья и скалы по кратчайшему пути, а пока не заметили — бродят.
        В гроте Спут и его слуги, пока человечек в пещере, идут к нему
        и кусают, а в пещеру не спускается ни один пират.
        """
        if self.game_over:
            return

        if self.in_cave:
            self.spurt_step()
            self.guard_step()
        else:
            self.island_pirate_step()

    def island_pirate_step(self):
        """
        Ход пиратов на острове: каждый либо бьёт человечка, либо идёт к нему.

        Пират замечает человечка в радиусе PIRATE_ALERT_RADIUS и обходит
        деревья и скалы по кратчайшему пути, а пока не заметил — бродит
        по острову. В пещеру пираты не спускаются: пока человечек в гроте,
        они остаются ждать его на острове.
        """
        if self.game_over or self.in_cave:
            return

        player = (self.player_row, self.player_col)
        hits = 0

        for pirate in self.pirates:
            position = (pirate["row"], pirate["col"])

            # Пират стоит рядом с человечком — он бьёт, а не идёт
            if manhattan(position, player) == 1:
                hits += 1
                continue

            # На клетку человечка и на других пиратов заходить нельзя,
            # но своя собственная клетка пирату не мешает
            blocked = {player}
            blocked.update((other["row"], other["col"]) for other in self.pirates
                           if other is not pirate)

            if manhattan(position, player) <= PIRATE_ALERT_RADIUS:
                step = next_step_towards(self.world, position, player, blocked)
            else:
                step = patrol_step(self.world, position, blocked)

            if step is not None:
                pirate["row"], pirate["col"] = step

        if hits == 1:
            self.hurt_player(PIRATE_DAMAGE,
                             f"Пират ударил вас саблей! −{PIRATE_DAMAGE} здоровья.")
        elif hits:
            self.hurt_player(hits * PIRATE_DAMAGE,
                             f"{hits} пирата окружили вас! "
                             f"−{hits * PIRATE_DAMAGE} здоровья.")
        else:
            self.update()

        # Жители деревни тоже делают свой шод — мирно, возле хижин
        self.villagers_step()

    def guard_step(self):
        """
        Ход Стража в его гроте: босс гонится за человечком по кратчайшему
        пути и бьёт, когда догоняет.

        Страж — живой босс (в отличие от статичного Корешка): он сам
        движется по пещере и хлещёт на полную силу, когда оказывается
        рядом. Корешок при этом по-прежнему стоит на месте.
        """
        if self.game_over:
            return

        player = (self.player_row, self.player_col)
        hits = 0
        damage = 0

        for boss in self.pirates:
            if not boss.get("is_boss") or boss.get("kind") != "guard":
                continue
            if boss.get("health", 1) <= 0:
                continue

            position = (boss["row"], boss["col"])

            # Страж вплотную к человечку — бьёт, а не идёт
            if manhattan(position, player) == 1:
                hits += 1
                damage += boss.get("damage", GUARD_BOSS_DAMAGE)
                continue

            # На клетку человечка и других врагов заходить нельзя
            blocked = {player}
            blocked.update((other["row"], other["col"])
                           for other in self.pirates if other is not boss)

            step = next_step_towards(self.world, position, player, blocked)
            if step is not None:
                boss["row"], boss["col"] = step

        if hits == 1:
            self.hurt_player(damage,
                             f"Страж бьёт вас! −{damage} здоровья.")
        elif hits:
            self.hurt_player(damage,
                             f"Стражи бьют вас! −{damage} здоровья.")
        else:
            self.update()

        if self.game_over:
            # надпись «пираты одолели» тут не про пиратов — поправим её
            self.message = ("Страж одолел человечка! Нажмите Esc, "
                            "чтобы выйти в меню.")
            self.defeat_title = "Страж одолел человечка!"
            self.update()

    def spurt_step(self):
        """
        Ход Спут со слугами в гроте: пока человечек в пещере, все они
        идут к нему по кратчайшему пути, а подойдя вплотную — кусают.

        Спут и слуги — живые враги (в отличие от статичного Корешка):
        они бродят по гроту, обходят друг друга и кусают, когда
        человечек оказывается рядом. Обычные пираты в пещеру не спускаются.
        """
        if self.game_over:
            return

        player = (self.player_row, self.player_col)
        hits = 0
        damage = 0

        for member in self.pirates:
            if not (member.get("is_spurt") or member.get("is_minion")):
                continue
            if member.get("health", 1) <= 0:
                continue

            position = (member["row"], member["col"])

            # Спут или слуга стоит вплотную к человечку — кусает, а не идёт
            if manhattan(position, player) == 1:
                hits += 1
                damage += self.spurt_member_damage(member)
                continue

            # На клетку человечка и на других врагов заходить нельзя,
            # но своя собственная клетка врагу не мешает
            blocked = {player}
            blocked.update((other["row"], other["col"]) for other in self.pirates
                           if other is not member)

            step = next_step_towards(self.world, position, player, blocked)
            if step is not None:
                member["row"], member["col"] = step

        if hits == 1:
            self.hurt_player(damage,
                             f"Спут кусает вас клешнёй! −{damage} здоровья.")
        elif hits:
            self.hurt_player(damage,
                             f"{hits} твари Спут шипят на вас! −{damage} здоровья.")
        else:
            self.update()

        if self.game_over:
            # надпись «пираты одолели» тут не про пиратов — поправим её
            self.message = (f"{SPURT_NAME} одолел человечка, кусая его клешнёй! "
                            f"Нажмите Esc, чтобы выйти в меню.")
            self.defeat_title = f"{SPURT_NAME} одолел человечка!"
            self.update()

    def spurt_member_damage(self, member):
        """Урон врага Спут: клешня главаря мощнее укуса его слуги."""
        if member.get("is_spurt"):
            return SPURT_DAMAGE
        return SPURT_MINION_DAMAGE

    def finish_game(self, message=None, won=False, reason=""):
        """
        Заканчивает игру: останавливает таймеры и показывает итоговую надпись.

        won=True — человечек спасся с острова: для этого в лагере нужно
        сложить сигнальный костёр, поэтому reason всегда говорит про
        костёр; по нему рисуется заголовок на экране победы.
        """
        if message is None:
            message = "Пираты одолели человечка. Нажмите Esc, чтобы выйти в меню."

        self.game_over = True
        self.won = won
        self.win_reason = reason if won else ""
        # Заголовок экрана финала: победу уточняет win_reason, а при
        # поражении «пираты» — умолчание; убийца (Страж, Спут, голод)
        # поправляет его там же, где правит self.message
        self.defeat_title = "Пираты одолели человечка!"
        self.pirate_timer.stop()
        self.hunger_timer.stop()
        self.timer.stop()
        self.attack_timer.stop()
        self.cook_timer.stop()
        self.smelt_timer.stop()
        self.message_timer.stop()

        self.cooking = None     # игру человечек заканчивает без котелка
        self.smelting = None    # и с погашенной печью
        self.inventory_open = False     # сумку на экране финала закрываем
        self.craft_open = False         # и мастерскую тоже
        self.map_open = False           # и карту сворачивают

        self.move_dx = 0
        self.move_dy = 0
        self.message = message

        self.update()

