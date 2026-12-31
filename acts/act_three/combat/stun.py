from acts.act_three.enemies.lantern_warden.settings import warden_is_charging


def apply_act_three_enemy_stun(
    game_state,
    enemy,
    turns,
    current_time,
):
    enemy.stun_turns = max(enemy.stun_turns, turns)
    if warden_is_charging(enemy):
        return
    enemy.attack_targets = []
    enemy.prepared_attack_mode = None
    enemy.attack_windup_turns_remaining = 0
    enemy.heal_target = None
    if enemy.type == "goblin":
        from game.state import EnemyBehaviorState

        if enemy.behavior_state is EnemyBehaviorState.PREPARING_SUMMON:
            enemy.behavior_state = EnemyBehaviorState.CHASING
            enemy.summon_windup_turns_remaining = 0
            enemy.summon_animation_started_at = -1
    game_state.act_three.enemy_stun_visuals[
        id(enemy)
    ] = current_time


def finish_act_three_enemy_stun(game_state, enemy):
    return (
        game_state.act_three.enemy_stun_visuals.pop(
            id(enemy),
            None,
        )
        is not None
    )
