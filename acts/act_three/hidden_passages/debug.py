def prepare_confessor_win(game_state):
    from game.factories import create_floor_state
    from game.state import EnemyBehaviorState
    from systems.player_combat import resolve_enemy_defeat

    index = game_state.floor_index
    floor = create_floor_state(index, trial_subclass=game_state.player.subclass)
    encounter = floor.confessor_encounter
    if encounter is None:
        return "The Confessor arena is unavailable."
    game_state.floor = floor
    game_state.visited_floors[index] = floor
    enemy = encounter["enemy"]
    enemy.health = 0
    enemy.behavior_state = EnemyBehaviorState.DEAD
    enemy.attack_targets = []
    encounter.update(phase="complete", scene=None, pending=None, hazard_pending=None,
                     prisoner="prisoner_idle", prisoner_released=False, storm=0.0,
                     fractures=set(), darkness=set(), cast_effect=None)
    from acts.act_three.enemies.confessor.geometry import apply_map

    apply_map(floor)
    floor.player_column, floor.player_row = encounter["home"][0], encounter["home"][1] + 1
    state = game_state.act_three
    state.passage_journey = None
    state.map_open = False
    state.map_mode = "floor"
    state.passage_origin = None
    state.passage_tutorial_complete = False
    state.passage_tutorial_map_opened = False
    state.passage_prisoner_departed = False
    from acts.act_three.hidden_passages.guide import remove_guide

    for visited in game_state.visited_floors.values():
        remove_guide(visited)
    resolve_enemy_defeat(game_state, enemy)
    game_state.player.movement_origin = None
    game_state.player.movement_animation_started_at = 0
    game_state.player.act_three.facing_direction = (0, -1)
    game_state.player_attack_targets = []
    return "Confessor defeated. Click the bound prisoner beside you to begin."
