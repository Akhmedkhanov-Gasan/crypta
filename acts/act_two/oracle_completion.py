from levels import FLOOR_CONFIGS


def can_leave_oracle_arena(game_state, target_floor_index):
    current = FLOOR_CONFIGS[game_state.floor_index]
    if not (
        game_state.floor.presentation_act == 2
        and current["act"] == 2
        and current.get("boss_room_layout") == "oracle_arena"
        and target_floor_index == game_state.floor_index + 1
        and 0 <= target_floor_index < len(FLOOR_CONFIGS)
        and FLOOR_CONFIGS[target_floor_index]["act"] == 3
    ):
        return False
    phase_two = game_state.floor.oracle_phase_two
    return phase_two is not None and phase_two.defeated_pending
