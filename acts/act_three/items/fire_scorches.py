import random

from acts.act_two.consumables import advance_fire_zones as advance_shared_fire_zones


FIRE_SCORCH_CHANCE = 0.35
FIRE_SCORCH_VARIANTS = ("soot", "charred", "ash")


def advance_fire_zones(game_state, *, tick_damage):
    floor = game_state.floor
    burning_before = {
        cell: zone.created_at
        for zone in floor.fire_zones
        for cell in zone.cells
    }
    advance_shared_fire_zones(game_state, tick_damage=tick_damage)
    burning_after = {cell for zone in floor.fire_zones for cell in zone.cells}
    for column, row in sorted(burning_before.keys() - burning_after):
        cell = column, row
        if cell in floor.act_three_fire_scorches:
            continue
        seed = (
            floor.visual_seed ^ column * 73856093 ^ row * 19349663 ^ burning_before[cell]
        )
        rng = random.Random(seed)
        if rng.random() < FIRE_SCORCH_CHANCE:
            floor.act_three_fire_scorches[cell] = rng.randrange(len(FIRE_SCORCH_VARIANTS) * 4)
