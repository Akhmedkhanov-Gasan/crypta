from acts.act_three.revisit.generation import build_floor, revisit_indices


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
    previous = game_state.visited_floors.get(index)
    needs_first_floor_loop = (
        index == min(revisit_indices()) and previous is not None
        and previous.act_three_revisit is not None
        and previous.act_three_revisit.get("loop_version", 0) < 1
    )
    if previous is not None and previous.act_three_revisit is not None and not needs_first_floor_loop:
        refresh_passages(previous, index)
        from acts.act_three.enemies.armored.generation import configure_revisit

        configure_revisit(previous, index)
        return
    from game.factories import create_floor_state
    from acts.act_three.revisit.progress import restore_progress

    floor = create_floor_state(index, floor_data=build_floor(index))
    from acts.act_three.enemies.armored.generation import configure_revisit

    configure_revisit(floor, index)
    restore_progress(game_state.player, floor, previous)
    if needs_first_floor_loop:
        floor.act_three_revisit["merchants_spoken"] = previous.act_three_revisit.get("merchants_spoken", False)
    game_state.visited_floors[index] = floor
