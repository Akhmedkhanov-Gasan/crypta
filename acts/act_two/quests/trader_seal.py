from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from acts.act_two.consumables import (
    GUILD_SEAL,
    store_act_two_consumable,
)

FIRST_MEETING_LINES = (
    "A customer! Unless you're a ghost. I've apologized to three ghosts today. "
    "None of them bought anything. You're the quiet sort, then?",
    "My caravan was ambushed in the upper crypt. I heard my clerk call my name. "
    "I kept running. He was still carrying the guild seal when I left him.",
    "Head back to the upper crypt, where your descent began. Look among the bodies "
    "of my caravan. Bring me the seal, and I'll open my stock to you.",
)


def advance_trader_dialogue(game_state):
    quest = game_state.act_two_quests.trader_seal
    page = quest.dialogue_page + 1
    if page == len(FIRST_MEETING_LINES):
        quest.dialogue_page = None
        add_log_message(
            game_state.combat_log,
            "Find the trader's guild seal in the upper crypt.",
            category="quest",
        )
        return
    quest.dialogue_page = page
    add_log_message(
        game_state.combat_log,
        f"Trader: {FIRST_MEETING_LINES[page]}",
        category="dialogue",
    )


def open_seal_return_prompt(game_state):
    from acts.act_two.quests.seal_return import seal_return_available

    quest = game_state.act_two_quests.trader_seal
    quest.return_prompt_open = quest.seal_recovered and seal_return_available(game_state)


def collect_guild_seal(
    game_state,
    player_position,
):
    revisit_state = (
        game_state.floor.act_one_revisit
    )

    if (
        revisit_state is None
        or revisit_state.guild_seal_position
        != player_position
    ):
        return False

    quest = game_state.act_two_quests.trader_seal

    if quest.completed or quest.seal_recovered:
        revisit_state.guild_seal_position = None
        return False

    if not store_act_two_consumable(
            game_state.player,
            GUILD_SEAL,
    ):
        add_log_message(
            game_state.combat_log,
            (
                "The consumable belt is full. "
                "Make room for the guild seal."
            ),
            category="warning",
        )
        return False

    quest.seal_recovered = True
    revisit_state.guild_seal_position = None
    open_seal_return_prompt(game_state)

    game_state.emit(
        GameEvent(
            type=GameEventType.PICKUP,
            actor="hero",
            destination=player_position,
            data={"kind": "guild_seal"},
        )
    )

    add_log_message(
        game_state.combat_log,
        "The hero recovers the lost guild seal.",
        category="quest",
    )

    if quest.started:
        add_log_message(
            game_state.combat_log,
            "The trader will want this returned.",
            category="quest",
        )
    else:
        add_log_message(
            game_state.combat_log,
            (
                "The seal bears the mark "
                "of a merchant guild."
            ),
            category="quest",
        )

    return True


__all__ = ["collect_guild_seal"]
