from acts.act_two.consumables import GUILD_SEAL, remove_act_two_consumable_kind
from acts.act_three.quests.trader_lines import FIRST_MEETING_REPLIES, FIRST_VOICE_REPLIES, GREETING_REPLIES, SEAL_RETURN_REPLIES


def has_guild_seal(player):
    return GUILD_SEAL in player.act_three.inventory_slots or GUILD_SEAL in player.act_two.consumable_slots


def seal_handover_lines(game_state):
    speaker = game_state.player.subclass or "assassin"
    return (
        (speaker, SEAL_RETURN_REPLIES.get(speaker, SEAL_RETURN_REPLIES["assassin"])),
        ("trader", "My guild seal! I thought I'd lost it with the caravan. Thank you. I'll keep it close this time."),
    )


def first_meeting_lines(game_state):
    player = game_state.player
    quest = game_state.act_two_quests.trader_seal
    speaker = player.subclass or "assassin"
    known = quest.started or quest.completed or quest.trader_position is not None
    greeting, reply = GREETING_REPLIES.get(speaker, GREETING_REPLIES["assassin"])
    lines = [
        ("trader", "Well, look who made it. Come closer, let me see you." if known else "A living customer! Come closer. I'm a trader, and you're welcome to look. Nothing here bites."),
        (speaker, greeting if known else FIRST_MEETING_REPLIES.get(speaker, FIRST_MEETING_REPLIES["assassin"])),
    ]
    if not quest.completed and has_guild_seal(player):
        lines.extend(seal_handover_lines(game_state))
    elif quest.completed:
        lines.append(("trader", "After you brought back my guild seal? Of course I'm pleased. Most people down here take things. You actually returned something."))
    elif known:
        lines.append(("trader", "Good to see you alive. No luck with my guild seal? Never mind for now. You've clearly had enough trouble."))
    else:
        lines.append(("trader", "Lost my caravan in the upper crypt. And my guild seal with it. Still, a man has to make a living."))
    if known:
        recognition, question = FIRST_VOICE_REPLIES.get(speaker, FIRST_VOICE_REPLIES["assassin"])
        lines.extend((
            ("trader", recognition),
            (speaker, question),
            ("trader", "I wish I knew. I keep to the halls I know. The rest is guesswork."),
        ))
    lines.extend((
        ("trader", "How have you been keeping? You look as though the road's been arguing with you."),
        (speaker, reply),
        ("trader", "Good. The usual supplies are here. I also buy monster parts now, along with gems, silverware and old relics. Bring what you find."),
    ))
    return tuple(lines)


def prepare_carried_seal(game_state):
    quest = game_state.act_two_quests.trader_seal
    quest.act_three_reached = True
    quest.return_prompt_open = False
    quest.dialogue_page = None
    player = game_state.player
    if GUILD_SEAL not in player.act_two.consumable_slots:
        return
    slots = player.act_three.inventory_slots
    if None in slots:
        slots[slots.index(None)] = GUILD_SEAL
        remove_act_two_consumable_kind(player, GUILD_SEAL)


def return_guild_seal(game_state):
    player = game_state.player
    quest = game_state.act_two_quests.trader_seal
    if quest.completed or not has_guild_seal(player):
        return False
    for index, item in enumerate(player.act_three.inventory_slots):
        if item == GUILD_SEAL:
            player.act_three.inventory_slots[index] = None
    while remove_act_two_consumable_kind(player, GUILD_SEAL):
        pass
    quest.started = True
    quest.seal_recovered = True
    quest.completed = True
    quest.return_prompt_open = False
    quest.dialogue_page = None
    return True
