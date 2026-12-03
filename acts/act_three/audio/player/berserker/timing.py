from acts.act_three.settings import (
    BERSERKER_CRUSHING_LEAP_RANGE,
    BERSERKER_RENDING_SPIN_ANIMATION_MS,
)


def spin_contact_delay(player, cell):
    origin = player.berserker_crushing_leap_origin
    cells = player.berserker_crushing_leap_preview_cells
    if origin is None or not cells:
        return round(BERSERKER_RENDING_SPIN_ANIMATION_MS * 0.45)
    destination = cells[-1]
    dx, dy = destination[0] - origin[0], destination[1] - origin[1]
    distance_squared = dx * dx + dy * dy
    if distance_squared == 0:
        return round(BERSERKER_RENDING_SPIN_ANIMATION_MS * 0.45)
    progress = (
        (cell[0] - origin[0]) * dx + (cell[1] - origin[1]) * dy
    ) / distance_squared
    progress = max(0.0, min(1.0, progress))
    low, high = 0.0, 1.0
    for _ in range(20):
        phase = (low + high) / 2
        if phase * phase * (3 - 2 * phase) < progress:
            low = phase
        else:
            high = phase
    travel_ms = (
        BERSERKER_RENDING_SPIN_ANIMATION_MS * 0.8
        * len(cells) / BERSERKER_CRUSHING_LEAP_RANGE
    )
    return max(100, round((low + high) / 2 * travel_ms))
