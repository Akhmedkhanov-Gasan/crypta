from collections import deque
from random import randint, shuffle

from acts.act_three.enemies.lantern_warden.settings import warden_is_enraged
from logic import can_move_between, get_enemy_occupied_positions


CARDINAL_STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def strike_distances(floor, enemy, blocked, reach):
    footprint = get_enemy_occupied_positions(enemy)
    distances = dict.fromkeys(footprint, 0)
    frontier = deque(sorted(footprint))
    while frontier:
        origin = frontier.popleft()
        if distances[origin] >= reach:
            continue
        for dx, dy in CARDINAL_STEPS:
            cell = (origin[0] + dx, origin[1] + dy)
            if cell in distances or cell in blocked:
                continue
            if can_move_between(floor.map, *origin, *cell, floor.barriers):
                distances[cell] = distances[origin] + 1
                frontier.append(cell)
    return distances


def ragged_strike_cells(floor, enemy, aim, base, distances, occupied):
    enraged = warden_is_enraged(enemy)
    footprint = get_enemy_occupied_positions(enemy)
    hero = (floor.player_column, floor.player_row)
    safe = set()
    if hero in base or aim == hero:
        exits = []
        for dx, dy in CARDINAL_STEPS:
            cell = (hero[0] + dx, hero[1] + dy)
            if cell not in occupied and cell not in footprint and cell != aim and can_move_between(
                floor.map, *hero, *cell, floor.barriers,
            ):
                exits.append(cell)
        if not exits:
            return []
        shuffle(exits)
        safe.add(exits[0])
    targets = [aim, *(cell for cell in base if cell != aim and cell not in safe)]
    candidates = [
        cell for cell, distance in distances.items()
        if 0 < distance <= (4 if enraged else 3) and cell != hero and cell not in safe and cell not in targets
    ]
    shuffle(candidates)
    targets.extend(candidates[:randint(2, 5) if enraged else randint(1, 3)])
    return targets
