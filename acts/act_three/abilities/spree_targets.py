from collections import Counter

from acts.act_three.settings import ASSASSIN_ULTIMATE_RANGE
from logic import get_enemy_occupied_positions, has_line_of_sight


def spree_targets(game_state):
    floor = game_state.floor
    origin = game_state.player.ultimate_origin or (floor.player_column, floor.player_row)
    targets = []
    for enemy in floor.enemies:
        if enemy.health <= 0:
            continue
        cells = []
        for cell in get_enemy_occupied_positions(enemy):
            distance = max(abs(cell[0] - origin[0]), abs(cell[1] - origin[1]))
            if (
                distance <= ASSASSIN_ULTIMATE_RANGE
                and cell in floor.visible_cells
                and has_line_of_sight(floor.map, *origin, *cell, floor.barriers)
            ):
                cells.append((distance, cell))
        if cells:
            distance, cell = min(cells)
            targets.append((distance, cell, enemy.name))
    return {name: cell for _, cell, name in sorted(targets)}


def plan_spree(targets, count, previous=()):
    counts = Counter(previous)
    names = tuple(targets)
    result = []
    for _ in range(count):
        if not names:
            break
        name = min(names, key=lambda name: counts[name])
        result.append(name)
        counts[name] += 1
    return result
