from acts.act_three.enemies.armored.patterns import ATTACKS, attack_pattern
from acts.act_three.enemies.armored.seals import activate_seals, seal_targets
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState
from systems.enemy_ai.common import move_toward_player, movement_is_ready, prepare_enemy_attack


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
            move_toward_player(game_state, enemy, occupied, hazards)
        return True
    enemy.prepared_attack_target = target_kind
    enemy.armored_actions += 1
    prepare_enemy_attack(game_state, enemy, cells, mode)
    return True
