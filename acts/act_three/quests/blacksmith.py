from acts.act_three.dialogue.runtime import queue_dialogue
from acts.act_three.items.inventory import IRON_ORE_CHUNK, get_inventory_slots, store_inventory_item
from acts.act_three.items.keys import KEYRING_ITEMS
from acts.act_three.items.special import PICKAXE
from game.combat_log import add_log_message


VICTORY_LINES = {
    "assassin": "Stay dead this time. Let's see what you were sitting on.",
    "archer": "Finally. That lantern won't be watching anyone again. Time to search the heap.",
    "berserker": "And stay the fuck down. Now, what were you guarding?",
    "paladin": "May those trapped souls find peace. I should search what remains.",
    "warlock": "Your light has gone out. Let's see what was worth all that trouble.",
    "summoner": "It's over. Easy, friend. Let's check the remains before we leave.",
}
PICKAXE_LINES = {
    "assassin": "There it is. The blacksmith's pickaxe. He mentioned iron here; that vein should do for a first try.",
    "archer": "Aha, the pickaxe the blacksmith told me about. He said there was iron here. I'll try that vein.",
    "berserker": "So that's the bloody pickaxe. The smith said there was iron here. Let's hit that vein for a change.",
    "paladin": "The pickaxe the blacksmith spoke of. He mentioned iron in these rooms. I should try that vein.",
    "warlock": "A pickaxe, just as the blacksmith promised. He mentioned iron nearby. Let's test it on that vein.",
    "summoner": "Found it! The blacksmith's pickaxe. He said there was iron here. Come on, let's try that vein.",
}
UNKNOWN_PICKAXE_LINES = {
    "assassin": "A pickaxe? Odd thing to guard. Might come in handy.",
    "archer": "What's this? A pickaxe. I'll keep it; there must be a use for it down here.",
    "berserker": "All that for a bloody pickaxe? Fine. I'm keeping it.",
    "paladin": "A pickaxe. Someone must have used it down here. Best take it with me.",
    "warlock": "A pickaxe? A curious prize for such an unpleasant keeper.",
    "summoner": "Oh, what's this? A pickaxe! Let's take it along.",
}

BLACKSMITH_REPLIES = {
    "assassin": (
        "Someone else alive down here? Wasn't expecting that.",
        "A blacksmith, then. Could you do something about my equipment?",
        "I'll need something to dig it out with.",
        "Of course it's guarded. What do you need first?",
        "Here's your iron. That heap nearly buried me with it.",
    ),
    "archer": (
        "Another living soul? I thought I'd be walking these halls alone.",
        "You work steel? My equipment could use some attention.",
        "Where would I find a pickaxe?",
        "I'll watch my step. What should I bring back?",
        "Found the pickaxe. And the iron you asked for.",
    ),
    "berserker": (
        "Well, shit. Someone down here who isn't trying to kill me.",
        "A smith? Good. My gear's taken a beating.",
        "And I dig it out with my fucking hands?",
        "Wouldn't be this place without something trying to eat me. What ore first?",
        "Your iron. Next time, mention how big the bloody guard is.",
    ),
    "paladin": (
        "Someone still lives here? I had almost given up hope.",
        "Then perhaps you could help mend my equipment.",
        "I have no tools for mining. Where should I look?",
        "I'll be careful. What would you have me bring first?",
        "I found the pickaxe and brought you iron, as promised.",
    ),
    "warlock": (
        "A living resident? This crypt still has a few surprises left.",
        "A blacksmith. What would it cost to improve my equipment?",
        "Ore needs a pickaxe. I seem to be missing one.",
        "Naturally, there's a catch. What should I bring you first?",
        "Iron, as agreed. Your old pickaxe had acquired a rather unpleasant keeper.",
    ),
    "summoner": (
        "Oh! Someone lives here? We thought we were the only ones.",
        "You're a blacksmith? Could you help with my equipment?",
        "Do you know where we could find a pickaxe?",
        "We'll keep close. What should we look for first?",
        "We found it! And brought you a piece of iron.",
    ),
}


def has_pickaxe(player):
    return PICKAXE in get_inventory_slots(player)


def _has_iron(player):
    return IRON_ORE_CHUNK in get_inventory_slots(player) or IRON_ORE_CHUNK in player.act_two.consumable_slots


def claim_pickaxe_drop(game_state, enemy):
    from game.floor_identity import tower_floor_number

    encounter = game_state.floor.lantern_encounter
    quest = game_state.player.act_three.blacksmith_quest
    if tower_floor_number(game_state.floor_index) != 9 or encounter is None or encounter["enemy"] is not enemy or quest.get("pickaxe_spawned"):
        return False
    quest["pickaxe_spawned"] = True
    return True


def note_pickaxe_pickup(player):
    quest = player.act_three.blacksmith_quest
    if not quest.get("pickaxe_recovered"):
        quest["pickaxe_recovered"] = True
        quest["pickaxe_comment_pending"] = True
        quest["pickaxe_hint_known"] = quest.get(
            "pickaxe_hint_given", quest.get("met", quest.get("introduced", False))
        )


def on_loot_closed(game_state):
    quest = game_state.player.act_three.blacksmith_quest
    if quest.pop("heart_comment_pending", False):
        speaker = game_state.player.subclass or "assassin"
        lines = HEART_REPLIES.get(speaker, HEART_REPLIES["assassin"])
        queue_dialogue(game_state, speaker, lines[quest.get("forge_rank_4_explained", False)])
    if quest.pop("pickaxe_comment_pending", False):
        speaker = game_state.player.subclass or "assassin"
        lines = PICKAXE_LINES if quest.get("pickaxe_hint_known", quest.get("introduced", False)) else UNKNOWN_PICKAXE_LINES
        queue_dialogue(game_state, speaker, lines.get(speaker, lines["assassin"]))


def blacksmith_dialogue(game_state):
    player = game_state.player
    quest = player.act_three.blacksmith_quest
    speaker = player.subclass or "assassin"
    surprise, equipment, tools, danger, delivery = BLACKSMITH_REPLIES.get(speaker, BLACKSMITH_REPLIES["assassin"])
    spoke_before = quest.get("introduced") or "blacksmith" in game_state.act_three.npc_conversations_completed
    has_pack = player.act_three.inventory_unlocked
    asked_for_pack = quest.get("pack_requested", spoke_before and not quest.get("introduced"))
    carrying_pickaxe = has_pickaxe(player) or PICKAXE in player.act_two.consumable_slots
    has_iron = _has_iron(player)

    if quest.get("completed") and has_pack:
        return (("blacksmith", "Back for more? Show me what needs work."),)

    lines = ()
    if not spoke_before:
        lines = (
            (speaker, surprise),
            ("blacksmith", "I'm the blacksmith. Lived here so long, I've stopped being surprised by anything. Even visitors."),
            (speaker, "You've lived here a while. Do you know who was locked up in the cells below?"),
            ("blacksmith", "Never went that far down. Heard plenty of stories, and every one of them ends differently."),
            (speaker, equipment),
            ("blacksmith", "I can improve weapons and armour. Bring me ore. You'll find veins throughout the crypt, even in the old passages."),
        )
    elif asked_for_pack and has_pack:
        lines = ((speaker, "I've got a pack now. Can we get to work?"),)

    if carrying_pickaxe and not quest.get("pickaxe_shown"):
        lines += (
            ("blacksmith", "You'll need a pickaxe. I remember seeing one in a rubbish heap in the distant rooms."),
            (speaker, "You mean this one? Took it off a very unpleasant monster."),
            ("blacksmith", "You killed that thing? Well, that's a surprise. Was there any iron nearby?"),
        )
        if has_iron:
            lines += ((speaker, "Yes. Here, I brought some iron."),)
        else:
            lines += ((speaker, "I saw a vein. I haven't brought any iron back yet."),)
    elif not carrying_pickaxe and quest.get("pickaxe_recovered"):
        lines += ((speaker, "I found the pickaxe, but I don't have it with me right now."),)
        if has_iron:
            lines += ((speaker, "I did bring some iron, though."),)
    elif has_pack and carrying_pickaxe:
        lines += ((speaker, delivery if has_iron else "I've got the pickaxe. What do you need first?"),)

    if not has_pack:
        return lines + (
            ("blacksmith", "I can work on your gear, but you'll need a pack to carry the materials. Ask the trader for one, then come back."),
        )
    if quest.get("pickaxe_recovered") and has_iron:
        return lines + (
            ("blacksmith", "Good find. Keep the iron for your equipment. This keyring is a gift: three keys on the ring, any more stay loose."),
            (speaker, "And my equipment?"),
            ("blacksmith", "Choose a weapon or armour and I'll start working that iron into it. We can finish the job when you bring more."),
        )
    if quest.get("pickaxe_recovered"):
        return lines + (
            ("blacksmith", "Bring me one piece of iron first. Try the vein near that heap, and keep the pickaxe in your pack."),
        )
    return lines + (
        (speaker, tools),
        ("blacksmith", "There's a pickaxe in a rubbish heap in the distant rooms. Mind yourself. Something dangerous has settled there."),
        (speaker, danger),
        ("blacksmith", "One piece of iron. There's a vein near that heap. Bring it back, then we'll put the forge to work."),
    )


def finish_blacksmith_dialogue(game_state):
    player = game_state.player
    quest = player.act_three.blacksmith_quest
    quest["introduced"] = True
    if has_pickaxe(player) or PICKAXE in player.act_two.consumable_slots:
        quest["pickaxe_shown"] = True
    if not player.act_three.inventory_unlocked:
        quest["pack_requested"] = True
        quest.setdefault("pickaxe_hint_given", False)
        return False
    quest.pop("pack_requested", None)
    if not quest.get("pickaxe_recovered"):
        quest["pickaxe_hint_given"] = True
    if not quest.get("completed") and quest.get("pickaxe_recovered"):
        if _has_iron(player):
            if not any(item in KEYRING_ITEMS for item in get_inventory_slots(player)) and not store_inventory_item(player, KEYRING_ITEMS[0]):
                add_log_message(game_state.combat_log, "Make room for the blacksmith's keyring. Keep your iron for forging.", category="warning")
                return False
            quest["completed"] = True
            add_log_message(game_state.combat_log, "The blacksmith gives you a keyring and opens the forge. Your iron stays in your pack.", category="quest")
    return quest.get("completed", False)


HEART_REPLIES = {
    "assassin": ("What the hell is this? It's still pulsing.", "Hm. This must be what the blacksmith meant."),
    "archer": ("What is that? It's glowing like an ember.", "That must be the substance the blacksmith was looking for."),
    "berserker": ("What the fuck is that? A heart made of stone?", "Well, shit. Bet this is what the smith needs."),
    "paladin": ("What is this? It feels almost alive.", "Could this be the substance the blacksmith spoke of?"),
    "warlock": ("Curious. Stone that remembers how to beat.", "I suspect this is the substance the blacksmith couldn't name."),
    "summoner": ("What is that thing? Wait, don't touch it yet.", "Look. I think this is what the blacksmith asked for."),
}


def queue_forge_dialogue(game_state, rank, complete, ready_at):
    quest = game_state.player.act_three.blacksmith_quest
    speaker = game_state.player.subclass or "assassin"
    lines = ()
    if not complete and not quest.get("forge_explained"):
        quest["forge_explained"] = True
        curses = {
            "assassin": "Shit. Nothing down here comes easy.",
            "archer": "Damn it. More trips into the dark, then.",
            "berserker": "Four bloody rocks. Of course one wasn't enough.",
            "paladin": "Damn this place. Very well, I'll bring more.",
            "warlock": "Of course. Even steel has a bloody appetite here.",
            "summoner": "Damn it. Come on, we'll have to find more.",
        }
        lines = (
            (speaker, "Well? I can't see any difference in my equipment."),
            ("blacksmith", "Thought one piece would do it? That only starts the work. The first improvement takes four pieces of iron."),
            ("blacksmith", "Harder work needs more ore, and more kinds of it. What you've brought is already worked in; bring the rest and I'll finish."),
            (speaker, curses.get(speaker, curses["assassin"])),
        )
    elif complete and not quest.get(f"forge_rank_{rank}_explained"):
        quest["forge_explained"] = True
        quest[f"forge_rank_{rank}_explained"] = True
        messages = {
            1: "Good. That's a proper improvement. The next rank needs four iron and four black ore. Bring both.",
            2: "That's stronger steel. Next time, bring iron, black ore and four pieces of bloodvein. Look for dark turquoise stone with red veins when you return to the old floors beyond the refuge.",
            3: "For the fourth tempering I need black ore, bloodvein and ashsilver. Look for ashsilver on the oldest floors, past the Warden's hall.",
            4: "I can temper it once more, but I need a strange substance, like stone with a pulse. I don't know where to find it. Sorry.",
            5: "That's the last tempering. Whatever that heart was, it held.",
        }
        lines = (("blacksmith", messages[rank]),)
    for actor, text in lines:
        queue_dialogue(game_state, actor, text, ready_at=ready_at, allow_npc=True)
