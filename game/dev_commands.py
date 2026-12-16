import pygame

from acts.act_three.level_feedback import start_level_up_effect
from acts.act_one.dev_commands import (
    ACT_ONE_CONSOLE_HELP,
    execute_act_one_console_command,
)
from acts.act_two.dev_commands import (
    ACT_TWO_CONSOLE_HELP,
    execute_act_two_console_command,
)
from acts.act_three.dev_commands import (
    ACT_THREE_CONSOLE_HELP,
    execute_act_three_console_command,
)


CONSOLE_COMMANDS = (
    "help",
    "clear",
    "level",
    "level_1",
    "gold",
    "gold_10",
    "teleport",
    "wake",
    "wake3",
    "wake3_warrior",
    "wake3_rogue",
    "wake3_mage",
    "seal",
    "rune",
    "altar",
    "baltar",
    "trade",
    "skills",
    "trial",
    "trialwin",
    "lantern",
    "confessor",
    "confessor_win",
    "penitent",
    "blacksmith",
    "runemaster",
    "runetrial",
)

CONSOLE_HELP = (
    "help     - list commands",
    "clear    - clear console output",
    "level[_X] - add X levels and attribute points (default: 1)",
    "gold     - add 10 gold",
    "gold_X   - add X gold",
    "teleport[_XX] - travel to a tower floor; omit XX to list available floors",
    *ACT_ONE_CONSOLE_HELP,
    *ACT_TWO_CONSOLE_HELP,
    *ACT_THREE_CONSOLE_HELP,
    "Tab      - complete command",
    "Up / Down - suggestions or command history",
    "W / S    - previous or next active suggestion",
    "Esc / ~  - close console",
)


def console_commands(game_state):
    from game.floor_teleport import available_floors

    return (*CONSOLE_COMMANDS, *(f"teleport_{number}" for number in sorted(available_floors(game_state))))


def execute_console_command(
    game_state,
    command,
    close_console,
    request_debug_jump,
):
    parts = command.lower().replace("_", " ").split()

    if not parts:
        return ""

    name = parts[0]
    player = game_state.player

    if name == "teleport":
        from game.floor_teleport import teleport_to_floor

        return teleport_to_floor(game_state, parts, close_console)

    if name == "level":
        if len(parts) > 2:
            return "Usage: level or level_X"

        amount = 1

        if len(parts) == 2:
            try:
                amount = int(parts[1])
            except ValueError:
                return "Level amount must be a positive integer."

        if amount <= 0:
            return "Level amount must be a positive integer."

        player.level += amount
        player.attribute_points += amount

        if game_state.floor.presentation_act == 3:
            start_level_up_effect(player, pygame.time.get_ticks(), amount)
            if close_console is not None:
                close_console()

        return (
            f"Level: {player.level} (+{amount}). "
            f"Attribute points: {player.attribute_points} (+{amount})."
        )

    if name == "gold":
        if len(parts) > 2:
            return "Usage: gold or gold_X"

        amount = 10

        if len(parts) == 2:
            try:
                amount = int(parts[1])
            except ValueError:
                return "Gold amount must be a positive integer."

        if amount <= 0:
            return "Gold amount must be a positive integer."

        player.gold_count += amount

        return f"Gold: {player.gold_count} (+{amount})."

    result = execute_act_one_console_command(
        parts,
        close_console,
        request_debug_jump,
    )
    if result is not None:
        return result

    result = execute_act_three_console_command(
        game_state,
        parts,
        close_console,
        request_debug_jump,
    )
    if result is not None:
        return result

    result = execute_act_two_console_command(
        game_state,
        parts,
        close_console,
    )
    if result is not None:
        return result

    return "Unknown command. Type help."
