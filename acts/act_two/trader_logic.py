from acts.act_two.consumables import (
    GUILD_SEAL,
    get_act_two_consumable_slots,
    remove_act_two_consumable_kind,
    store_act_two_consumable,
)
from acts.act_two.trader_catalog import (
    DEFAULT_TRADER_STOCK,
    TRADER_ITEMS,
)
from game.combat_log import add_log_message
from acts.act_two.quests.trader_seal import FIRST_MEETING_LINES


def interact_with_trader(
    game_state,
    trader_position,
):
    from acts.act_three.bloody_altar.catalog import services_are_blocked

    if services_are_blocked(game_state.player):
        add_log_message(game_state.combat_log, "The trader recoils from your altar mark and refuses your business.", category="trade")
        return None
    game_state.player.act_two.trade_from_console = False
    quest = game_state.act_two_quests.trader_seal

    if quest.completed:
        game_state.trade_screen_open = True

        add_log_message(
            game_state.combat_log,
            (
                "Trader: Good to see you again. "
                "Take a look at my wares."
            ),
            category="dialogue",
        )
        return "trader_normal"

    if quest.seal_recovered and GUILD_SEAL in get_act_two_consumable_slots(game_state.player):
        quest.started = True
        quest.completed = True
        quest.return_prompt_open = False
        remove_act_two_consumable_kind(
            game_state.player,
            GUILD_SEAL,
        )

        game_state.trade_screen_open = True

        add_log_message(
            game_state.combat_log,
            (
                "Trader: You found the guild seal... "
                "I thought it was lost with them. "
                "Thank you. Let us trade."
            ),
            category="dialogue",
        )
        add_log_message(
            game_state.combat_log,
            "The trader's wares are now available.",
            category="quest",
        )
        return "trader_normal"

    if quest.trader_position is None:
        quest.trader_floor_index = game_state.floor_index
        quest.trader_position = trader_position

    if not quest.started:
        quest.started = True
        quest.dialogue_page = 0
        dialogue = FIRST_MEETING_LINES[0]
    else:
        dialogue = "The guild seal should still be with my caravan in the upper crypt."

    add_log_message(
        game_state.combat_log,
        f"Trader: {dialogue}",
        category="dialogue",
    )

    return "trader_meeting"


def buy_trader_item(game_state, slot_name):
    from acts.act_three.bloody_altar.catalog import services_are_blocked

    if services_are_blocked(game_state.player):
        return False
    quest = game_state.act_two_quests.trader_seal
    console_trade = (
        game_state.floor.presentation_act == 2
        and game_state.trade_screen_open
        and game_state.player.act_two.trade_from_console
    )

    if not quest.completed and not console_trade:
        add_log_message(
            game_state.combat_log,
            "The trader cannot trade without the guild seal.",
            category="warning",
        )
        return False

    item_id = DEFAULT_TRADER_STOCK.get(slot_name)

    if item_id is None:
        return False

    item = TRADER_ITEMS[item_id]
    player = game_state.player

    if player.gold_count < item.price:
        add_log_message(
            game_state.combat_log,
            "Not enough gold.",
            category="warning",
        )
        return False

    if not store_act_two_consumable(player, item.id):
        add_log_message(
            game_state.combat_log,
            "The consumable belt is full.",
            category="warning",
        )
        return False

    player.gold_count -= item.price
    game_state.run_stats.gold_spent += item.price

    add_log_message(
        game_state.combat_log,
        f"Purchased {item.name} for {item.price} gold.",
        category="trade",
    )
    return True
