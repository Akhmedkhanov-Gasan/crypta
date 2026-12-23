from acts.act_three.revisit.generation import build_floor, revisit_indices
from acts.act_three.penitent_gate import revisit_floor_index


def ensure_refuge_exit(floor):
    from levels import FLOOR_CONFIGS
    from game.state import PassageState
    from acts.act_three.room_generation import _passage_positions

    target = next(i for i, config in enumerate(FLOOR_CONFIGS) if config["act"] == 2 and config["act_floor"] == 3)
    passage = next((item for item in floor.passages if item.passage_id == "exit_down"), None)
    if passage is not None:
        passage.target_floor_index = target
        passage.target_passage_id = "exit_down"
        return
    marker = next(item for item in floor.connectors if item["name"] in ("exit_south", "exit_down"))
    wall, approach = _passage_positions(marker)
    floor.passages.append(PassageState(passage_id="exit_down", wall_position=wall, trigger_position=approach,
                                      target_floor_index=target, target_passage_id="exit_down", requires_clear=False))


def allows_transition(game_state, target_index):
    from levels import FLOOR_CONFIGS

    floor = game_state.floor
    return bool(floor.presentation_act == 3 and target_index is not None
                and (floor.act_three_revisit is not None or FLOOR_CONFIGS[game_state.floor_index].get("hidden_passage_room"))
                and any(passage.target_floor_index == target_index for passage in floor.passages))


def refresh_passages(floor, index):
    from acts.act_three.revisit.generation import passage_targets

    if floor.act_three_revisit is None:
        from levels import FLOOR_CONFIGS

        if FLOOR_CONFIGS[index].get("hidden_passage_room"):
            ensure_refuge_exit(floor)
        return
    if floor.act_three_revisit.get("passage_routes_version") == 1:
        return
    targets = passage_targets(index)
    for passage in floor.passages:
        if passage.passage_id in targets:
            passage.target_floor_index, passage.target_passage_id = targets[passage.passage_id]
    floor.passages[:] = [passage for passage in floor.passages if passage.target_floor_index is not None]
    floor.act_three_revisit["passage_routes_version"] = 1


def prepare_floor(game_state, index):
    if index not in revisit_indices() or game_state.floor.presentation_act != 3:
        return
    previous = game_state.floor if game_state.floor_index == index else game_state.visited_floors.get(index)
    needs_first_floor_loop = (
        index == revisit_floor_index() and previous is not None
        and previous.act_three_revisit is not None
        and (previous.act_three_revisit.get("loop_version", 0) < 2 or previous.penitent_gate is None)
    )
    if previous is not None and previous.act_three_revisit is not None and not needs_first_floor_loop:
        refresh_passages(previous, index)
        from acts.act_three.enemies.armored.generation import configure_revisit

        configure_revisit(previous, index)
        game_state.visited_floors[index] = previous
        return
    from game.factories import create_floor_state
    from acts.act_three.revisit.progress import restore_progress

    floor = create_floor_state(index, floor_data=build_floor(index))
    from acts.act_three.enemies.armored.generation import configure_revisit

    configure_revisit(floor, index)
    restore_progress(game_state.player, floor, previous)
    if needs_first_floor_loop:
        floor.act_three_revisit["merchants_spoken"] = previous.act_three_revisit.get("merchants_spoken", False)
        discovered = {passage.passage_id for passage in previous.passages if passage.discovered}
        for passage in floor.passages:
            passage.discovered = passage.passage_id in discovered
    game_state.visited_floors[index] = floor


def refresh_penitent_revisit(game_state):
    old = game_state.floor
    index = game_state.floor_index
    if (old.penitent_gate is not None or old.act_three_revisit is None
            or index != revisit_floor_index() or game_state.floor_transition_started_at >= 0):
        return
    prepare_floor(game_state, index)
    updated = game_state.visited_floors[index]
    old_exit = next((passage.trigger_position for passage in old.passages if passage.passage_id == "exit_down"), None)
    new_exit = next((passage.trigger_position for passage in updated.passages if passage.passage_id == "exit_down"), None)
    if old_exit is not None and new_exit is not None:
        from logic import can_move_to, get_enemy_occupied_positions

        x = old.player_column + new_exit[0] - old_exit[0]
        y = old.player_row + new_exit[1] - old_exit[1]
        if can_move_to(updated.map, x, y) and not any(
            enemy.health > 0 and (x, y) in get_enemy_occupied_positions(enemy) for enemy in updated.enemies
        ):
            updated.player_column, updated.player_row = x, y
    game_state.floor = updated
    game_state.player.movement_origin = None
    game_state.player_attack_targets = []
