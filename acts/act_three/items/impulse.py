from dataclasses import dataclass, field
import random

from acts.act_three.trader_catalog import (
    ARCANE_IMPULSE_FIRE_DAMAGE,
    ARCANE_IMPULSE_FIRE_TURNS,
    ARCANE_IMPULSE_SPARK_CHANCE,
)
from acts.act_two.consumables import SCROLL_OF_ARCANE_IMPULSE, enemy_at_scroll_target
from acts.act_two.state import FireZoneState
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from logic import has_line_of_sight
from systems.grid_geometry import can_reach_adjacent_cell


IMPULSE_WINDUP_MS = 110
IMPULSE_FLIGHT_MS = 300
IMPULSE_IMPACT_DELAY_MS = IMPULSE_WINDUP_MS + IMPULSE_FLIGHT_MS
IMPULSE_SPARK_FLIGHT_MS = 180
IMPULSE_FLARE_MS = 360
IMPULSE_EFFECT_MS = IMPULSE_IMPACT_DELAY_MS + IMPULSE_SPARK_FLIGHT_MS + IMPULSE_FLARE_MS


@dataclass
class ImpulseFireZone(FireZoneState):
    tick_damage: int = ARCANE_IMPULSE_FIRE_DAMAGE
    visual_scale: float = 0.72
    ignition_delays: dict[tuple[int, int], int] = field(default_factory=dict)


def impulse_spark_candidates(floor, target):
    return tuple(
        (target[0] + dx, target[1] + dy)
        for dy in (-1, 0, 1)
        for dx in (-1, 0, 1)
        if (dx or dy) and can_reach_adjacent_cell(
            floor.map, target, (target[0] + dx, target[1] + dy), floor.barriers,
        )
    )


def valid_impulse_target(game_state, target):
    floor = game_state.floor
    return enemy_at_scroll_target(game_state, target) is not None and has_line_of_sight(
        floor.map, floor.player_column, floor.player_row, *target, floor.barriers,
    )


def ignite_impulse_target(game_state, target, current_time):
    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    candidates = impulse_spark_candidates(floor, target)
    rng = random.Random(floor.visual_seed ^ current_time ^ target[0] * 73856093 ^ target[1] * 19349663)
    spark_target = rng.choice(candidates) if candidates else None
    spark_ignites = spark_target is not None and rng.random() < ARCANE_IMPULSE_SPARK_CHANCE
    cells = (target, spark_target) if spark_ignites else (target,)
    delays = {target: IMPULSE_IMPACT_DELAY_MS}
    if spark_ignites:
        delays[spark_target] = IMPULSE_IMPACT_DELAY_MS + IMPULSE_SPARK_FLIGHT_MS
    floor.fire_zones.append(ImpulseFireZone(
        center=target,
        cells=cells,
        origin=origin,
        created_at=current_time,
        ticks_remaining=ARCANE_IMPULSE_FIRE_TURNS,
        ignition_delays=delays,
    ))
    game_state.emit(GameEvent(
        type=GameEventType.ENVIRONMENT,
        actor="hero",
        origin=origin,
        destination=target,
        positions=cells,
        data={"kind": "impulse_ignition", "item": SCROLL_OF_ARCANE_IMPULSE,
              "spark_target": spark_target, "spark_ignites": spark_ignites},
    ))
    message = f"Arcane Impulse ignites the ground for {ARCANE_IMPULSE_FIRE_TURNS} turns."
    if spark_ignites:
        message += " A stray spark ignites a nearby tile."
    add_log_message(game_state.combat_log, message, category="environment")
