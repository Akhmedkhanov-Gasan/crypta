from game.events import GameEventType
from game.state import EnemyBehaviorState


def record_goblin_summon_feedback(game_state, started_at):
    goblins = {enemy.name: enemy for enemy in game_state.floor.enemies if enemy.type == "goblin"}
    for event in game_state.events:
        if event.data.get("enemy_type") != "goblin":
            continue
        enemy = goblins.get(event.actor)
        if event.type is GameEventType.PREPARE_SUMMON and enemy is not None:
            if enemy.behavior_state is EnemyBehaviorState.PREPARING_SUMMON and enemy.summon_animation_started_at < 0:
                enemy.summon_animation_started_at = started_at
        elif event.type is GameEventType.SUMMON and event.data.get("summoned_names"):
            if enemy is not None and enemy.summon_animation_started_at < 0:
                enemy.summon_animation_started_at = started_at
            for name in event.data["summoned_names"]:
                reinforcement = goblins.get(name)
                if reinforcement is not None and reinforcement.summon_spawn_animation_started_at < 0:
                    reinforcement.summon_spawn_animation_started_at = started_at
