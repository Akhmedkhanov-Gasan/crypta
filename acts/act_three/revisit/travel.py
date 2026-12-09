from acts.act_three.revisit.generation import build_floor, revisit_indices


def ensure_refuge_exit(floor):
    from levels import FLOOR_CONFIGS
    from game.state import PassageState
    from acts.act_three.room_generation import _passage_positions

    target = next(i for i, config in enumerate(FLOOR_CONFIGS) if config["act"] == 2 and config["act_floor"] == 3)
    passage = next((item for item in floor.passages if item.passage_id == "exit_down"), None)
    if passage is not None:
        passage.target_floor_index = target
        passage.target_passage_id = "exit_up"
        return
    marker = next(item for item in floor.connectors if item["name"] in ("exit_south", "exit_down"))
    wall, approach = _passage_positions(marker)
    floor.passages.append(PassageState(passage_id="exit_down", wall_position=wall, trigger_position=approach,
                                      target_floor_index=target, target_passage_id="exit_up", requires_clear=False))


def allows_transition(game_state, target_index):
    from levels import FLOOR_CONFIGS

    floor = game_state.floor
    return bool(floor.presentation_act == 3 and target_index is not None
                and (floor.act_three_revisit is not None or FLOOR_CONFIGS[game_state.floor_index].get("hidden_passage_room"))
                and any(passage.target_floor_index == target_index for passage in floor.passages))


def prepare_floor(game_state, index):
    if index not in revisit_indices() or game_state.floor.presentation_act != 3:
        return
    previous = game_state.visited_floors.get(index)
    if previous is not None and previous.act_three_revisit is not None:
        from acts.act_three.enemies.armored.generation import configure_revisit

        configure_revisit(previous, index)
        return
    from game.factories import create_floor_state
    from acts.act_three.revisit.progress import restore_progress

    floor = create_floor_state(index, floor_data=build_floor(index))
    from acts.act_three.enemies.armored.generation import configure_revisit

    configure_revisit(floor, index)
    restore_progress(game_state.player, floor, previous)
    game_state.visited_floors[index] = floor
