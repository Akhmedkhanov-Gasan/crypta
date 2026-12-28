from dataclasses import dataclass, field


@dataclass
class TraderSealQuestState:
    started: bool = False
    seal_recovered: bool = False
    completed: bool = False
    dialogue_page: int | None = None
    trader_floor_index: int | None = None
    trader_position: tuple[int, int] | None = None
    return_prompt_open: bool = False
    return_teleport_used: bool = False
    act_three_reached: bool = False


@dataclass
class ActTwoQuestState:
    trader_seal: TraderSealQuestState = field(
        default_factory=TraderSealQuestState,
    )


def trader_seal_modal_open(game_state):
    quest = game_state.act_two_quests.trader_seal
    return (
        game_state.floor.presentation_act == 2
        and (quest.dialogue_page is not None or quest.return_prompt_open)
    )


__all__ = [
    "ActTwoQuestState",
    "TraderSealQuestState",
    "trader_seal_modal_open",
]
