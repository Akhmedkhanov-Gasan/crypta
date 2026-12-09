def revisit_depth(index):
    from acts.act_three.revisit.generation import revisit_indices
    from levels import FLOOR_CONFIGS

    forward_depth = max(config["act_floor"] for config in FLOOR_CONFIGS if config["act"] == 3)
    return forward_depth + 1 + sorted(revisit_indices(), reverse=True).index(index)


def combat_depth(game_state):
    floor = game_state.floor
    if floor.combat_depth > 0:
        return floor.combat_depth
    if floor.act_three_revisit is not None:
        return revisit_depth(game_state.floor_index)
    from levels import FLOOR_CONFIGS

    return FLOOR_CONFIGS[game_state.floor_index]["act_floor"]
