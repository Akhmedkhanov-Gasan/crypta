from logic import can_move_to, has_line_of_sight
from systems.grid_geometry import can_reach_adjacent_cell


ATTACKS = {
    "goblin": ("iron_thrust", "iron_flank"),
    "brute": ("iron_cleave", "iron_slam"),
    "archer": ("iron_volley", "iron_pierce"),
    "sentinel": ("iron_lance", "iron_sweep"),
    "priest": ("iron_seal", "iron_hex"),
}


def attack_pattern(floor, enemy, target, mode, blockers):
    origin = enemy.column, enemy.row
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    distance = max(abs(dx), abs(dy))
    if not distance or distance > (7 if enemy.type in ("archer", "priest") else 3):
        return []
    direction = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
    forward_x, forward_y = direction
    side_x, side_y = -forward_y, forward_x
    cells = []
    if mode in ("iron_thrust", "iron_lance"):
        cells = [(origin[0] + forward_x * step, origin[1] + forward_y * step) for step in range(1, 4)]
    elif mode in ("iron_flank", "iron_cleave", "iron_sweep"):
        reach = 3 if mode == "iron_cleave" else 2
        cells = [(origin[0] + forward_x * step + side_x * side,
                  origin[1] + forward_y * step + side_y * side)
                 for step in range(1, reach + 1) for side in ((0,) if step == 1 else (-1, 0, 1))]
    elif mode == "iron_slam":
        cells = [(target[0] + x, target[1] + y) for x, y in ((0, 0), (0, -1), (1, 0), (0, 1), (-1, 0))]
    elif mode in ("iron_volley", "iron_pierce"):
        length = max(1, distance)
        center_line = list(dict.fromkeys(
            (origin[0] + round(dx * step / length), origin[1] + round(dy * step / length))
            for step in range(1, (7 if mode == "iron_pierce" else length) + 1)
        ))
        cells = center_line
        if mode == "iron_volley":
            cells += [(target[0] + side_x * side, target[1] + side_y * side) for side in (-1, 1)]
    elif mode == "iron_hex":
        cells = [target, (target[0] + side_x, target[1] + side_y), (target[0] - side_x, target[1] - side_y)]
    result = []
    for cell in cells:
        if cell in blockers or cell in floor.trial_safe_cells or not can_move_to(floor.map, *cell):
            continue
        length = max(abs(cell[0] - origin[0]), abs(cell[1] - origin[1]), 1)
        obstructed = any(
            (origin[0] + round((cell[0] - origin[0]) * step / length),
             origin[1] + round((cell[1] - origin[1]) * step / length)) in blockers
            for step in range(1, length + 1)
        )
        if not obstructed and has_line_of_sight(floor.map, *origin, *cell, floor.barriers):
            result.append(cell)
    if target not in result:
        return []
    player = floor.player_column, floor.player_row
    if target == player:
        occupied = {(other.column, other.row) for other in floor.enemies if other.health > 0}
        threats = {cell for other in floor.enemies if other is not enemy and other.health > 0
                   for cell in other.attack_targets}
        from acts.act_three.enemies.brute_aftershocks import warning_cells

        threats.update(warning_cells(floor))
        for pattern in (result, [target]):
            safe = any(
                (cell := (player[0] + x, player[1] + y)) not in set(pattern) | threats | occupied | blockers
                and can_reach_adjacent_cell(floor.map, player, cell, floor.barriers)
                for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y
            )
            if safe:
                return list(dict.fromkeys(pattern))
        return []
    return list(dict.fromkeys(result))
