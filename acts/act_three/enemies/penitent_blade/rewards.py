from acts.act_three.items.drops import place_ground_drop
from acts.act_three.items.special import HEART_OF_THE_DEPTHS, PENITENT_KEY
from acts.act_three.world_geometry import reachable_cells


def drop_heart(game_state, enemy, key_cell, now):
    from acts.act_three.enemies.penitent_blade.encounter import occupied_arena_cells

    quest = game_state.player.act_three.blacksmith_quest
    if quest.get("heart_dropped"):
        return
    floor = game_state.floor
    hero = (floor.player_column, floor.player_row)
    body = (enemy.column, enemy.row)
    reachable = reachable_cells(
        floor.map, hero, floor.barriers, blocked=occupied_arena_cells(game_state) - {hero}
    )
    occupied = {drop.destination for drop in floor.dropped_consumables}
    candidates = reachable - {key_cell, body}
    if not candidates:
        return
    destination = min(
        candidates,
        key=lambda cell: (
            cell in occupied,
            abs(cell[0] - body[0]) + abs(cell[1] - body[1]),
            cell,
        ),
    )
    place_ground_drop(floor, HEART_OF_THE_DEPTHS, destination, now, animate=True, origin=body)
    quest["heart_dropped"] = True


def recover_heart_drop(game_state, enemy, now):
    if game_state.player.act_three.blacksmith_quest.get("heart_dropped"):
        return
    floor = game_state.floor
    key_cell = next(
        (drop.destination for drop in floor.dropped_consumables if drop.kind == PENITENT_KEY),
        (floor.player_column, floor.player_row),
    )
    drop_heart(game_state, enemy, key_cell, now)
