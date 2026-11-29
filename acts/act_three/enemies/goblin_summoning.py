import random

from acts.act_three.abilities.summoner_runes import summon_cell_is_free
from game.state import EnemyBehaviorState
from systems.enemy_ai.goblin import GOBLIN_SUMMON_COUNT, resolve_goblin_summon
from systems.grid_geometry import can_reach_adjacent_cell


def summon_positions(game_state, summoner, hazard_costs):
    floor = game_state.floor
    player = game_state.player
    origin = (summoner.column, summoner.row)
    occupied = set(floor.trial_safe_cells)
    if player.summoner_familiar_active and player.summoner_familiar_position is not None:
        occupied.add(player.summoner_familiar_position)
    candidates = [
        (origin[0] + dx, origin[1] + dy)
        for dy in (-1, 0, 1) for dx in (-1, 0, 1)
        if (dx or dy)
    ]
    random.shuffle(candidates)
    if summoner.movement_bounds is not None:
        left, top, right, bottom = summoner.movement_bounds
        candidates = [cell for cell in candidates if left <= cell[0] <= right and top <= cell[1] <= bottom]
    candidates = [
        cell for cell in candidates
        if cell not in occupied
        and summon_cell_is_free(game_state, cell)
        and can_reach_adjacent_cell(floor.map, origin, cell, floor.barriers)
    ]
    candidates.sort(key=lambda cell: hazard_costs.get(cell, 0))
    return candidates[:GOBLIN_SUMMON_COUNT]


def advance_goblin_summon(game_state, enemy, hazard_costs):
    if enemy.stun_turns > 0 or enemy.possessed_by_summoner:
        enemy.behavior_state = EnemyBehaviorState.CHASING
        enemy.summon_windup_turns_remaining = 0
        enemy.summon_animation_started_at = -1
        return
    enemy.summon_windup_turns_remaining = max(0, enemy.summon_windup_turns_remaining - 1)
    if enemy.summon_windup_turns_remaining:
        return
    before = len(game_state.floor.enemies)
    resolve_goblin_summon(game_state, enemy, hazard_costs, summon_positions(game_state, enemy, hazard_costs))
    for reinforcement in game_state.floor.enemies[before:]:
        reinforcement.movement_bounds = enemy.movement_bounds
