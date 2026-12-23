from acts.act_three.enemies.armored.patterns import ATTACKS, attack_pattern
from acts.act_three.enemies.armored.seals import activate_seals, seal_targets
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState
from logic import move_enemy_toward_cell
from systems.enemy_ai.common import move_toward_player, movement_is_ready, prepare_enemy_attack
from systems.grid_geometry import can_reach_adjacent_cell


def resolve_armored_preparation(game_state, enemy):
    if not enemy.is_armored:
        return False
    if enemy.armored_recovery > 0:
        enemy.armored_recovery -= 1
        return True
    mode = enemy.prepared_attack_mode
    if enemy.behavior_state is not EnemyBehaviorState.PREPARING_ATTACK or not (mode or "").startswith("iron_"):
        return False
    if mode == "iron_seal":
        cells = tuple(enemy.attack_targets)
        enemy.attack_targets = []
        enemy.prepared_attack_mode = None
        enemy.behavior_state = EnemyBehaviorState.CHASING
        activate_seals(game_state, enemy, cells)
        game_state.emit(GameEvent(type=GameEventType.ATTACK, actor=enemy.name,
                                  origin=(enemy.column, enemy.row), positions=cells,
                                  data={"mode": mode, "enemy_type": enemy.type}))
        return True
    enemy.armored_recovery = 1 if enemy.armored_actions % 2 == 0 else 0
    return False


def take_armored_turn(game_state, enemy, occupied, blockers, hazards):
    if not enemy.is_armored or not enemy.is_aggro:
        return False
    from acts.act_three.ai.familiar import _familiar_is_preferred_target, _summoner_target

    target_kind = "hero"
    target = game_state.floor.player_column, game_state.floor.player_row
    if _familiar_is_preferred_target(game_state, enemy):
        target_kind, target = _summoner_target(game_state, enemy)
    modes = ATTACKS[enemy.type]
    mode = modes[enemy.armored_actions % len(modes)]
    if mode == "iron_seal":
        if target_kind == "hero" and max(abs(enemy.column - target[0]), abs(enemy.row - target[1])) <= 7:
            cells = seal_targets(game_state, enemy)
        else:
            cells = []
        if not cells:
            mode = "iron_hex"
            cells = attack_pattern(game_state.floor, enemy, target, mode, blockers)
    else:
        cells = attack_pattern(game_state.floor, enemy, target, mode, blockers)
    if not cells:
        if movement_is_ready(enemy):
            if enemy.type == "goblin":
                _move_goblin_to_attack_lane(game_state, enemy, target, occupied, blockers, hazards)
            else:
                move_toward_player(game_state, enemy, occupied, hazards)
        return True
    enemy.prepared_attack_target = target_kind
    enemy.armored_actions += 1
    prepare_enemy_attack(game_state, enemy, cells, mode)
    return True


def _move_goblin_to_attack_lane(game_state, enemy, target, occupied, blockers, hazards):
    def resolve_lane(dungeon_map, goblin, _column, _row, occupied_positions, barriers, hazard_costs):
        x, y = target
        occupied_cells = occupied_positions | blockers
        lanes = {(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                 if (x + dx, y + dy) not in occupied_cells
                 and can_reach_adjacent_cell(dungeon_map, target, (x + dx, y + dy), barriers)}
        current = goblin.column, goblin.row
        lanes.discard(current)
        if not lanes:
            return current
        return move_enemy_toward_cell(
            dungeon_map, goblin, x, y, occupied_cells, barriers, hazard_costs,
            step_validator=lambda _, cell: cell != target, destination_test=lanes.__contains__,
        )

    move_toward_player(game_state, enemy, occupied, hazards, movement_resolver=resolve_lane)
