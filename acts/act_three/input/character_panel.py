import pygame

from acts.act_three.input.consumables import BELT_SLOTS_BY_KEY
from acts.act_three.input.journal import handle_journal_key
from acts.mage_targeting import mage_aiming
from acts.act_three.items.discard import discard_item
from acts.act_three.items.inventory import assign_inventory_item_to_belt, get_inventory_slots, move_belt_item_to_inventory
from acts.act_three.items.use import belt_item
from acts.act_three.presentation.hud.geometry import (
    get_character_panel_focus_rectangles,
    resolve_character_panel_focus,
)
from acts.act_three.presentation.hud.layout import get_player_hud_layout
from acts.act_three.progression import (
    cancel_act_three_attribute_upgrade,
    clear_act_three_attribute_upgrades,
    confirm_act_three_attribute_upgrades,
    queue_act_three_attribute_upgrade,
)
from application.directional_input import CHORD_MOVEMENT_KEYS, movement_direction_for_key
from game.combat_log import add_log_message
from presentation.directional_focus import move_panel_focus


def can_open_character_panel(game_state, movement_available):
    player = game_state.player
    return (
        movement_available
        and game_state.act_three.barrage_turn is None
        and not mage_aiming(player)
        and not player.archer_basic_aiming
        and not player.archer_piercing_aiming
        and not player.summoner_aiming
        and not player.summoner_familiar_summon_aiming
        and not player.act_three.summoner_manifestation_aiming
        and not player.act_three.summoner_cataclysm_aiming
    )


def set_sidebar_tab(game_state, tab):
    if game_state.sidebar_tab == "stats":
        clear_act_three_attribute_upgrades(game_state.player)
        game_state.player.act_three.item_drag = None
    game_state.sidebar_tab = tab
    game_state.act_three.journal_dragging = False
    game_state.act_three.journal_drag_offset = 0.0
    game_state.act_three.character_panel_focus = None
    game_state.act_three.character_panel_keyboard_focus = tab == "stats"
    if tab == "stats":
        layout = get_player_hud_layout(game_state.player)
        panel = layout["right_bar"]["character_panel"]
        belt_slots = layout["down_bar"]["consumable_belt"]["slots"]
        rectangles = get_character_panel_focus_rectangles(
            panel, belt_slots, game_state.player, layout["down_bar"]["abilities"]["slots"],
        )
        focus = next((name for name in rectangles if name.startswith("attribute:") and name.endswith(":plus")), None)
        if focus is None:
            focus = next((name for name in rectangles if name.startswith("belt:")), None)
        game_state.act_three.character_panel_focus = focus
    if tab == "journal":
        game_state.act_three.journal_scroll_ratio = 1.0


def confirm_character_panel_upgrades(game_state):
    if confirm_act_three_attribute_upgrades(game_state.player):
        add_log_message(
            game_state.combat_log, "Attribute upgrades confirmed.", category="progress",
        )


def activate_character_attribute(game_state, name, action):
    game_state.act_three.character_panel_focus = f"attribute:{name}:{action}"
    change = queue_act_three_attribute_upgrade if action == "plus" else cancel_act_three_attribute_upgrade
    change(game_state.player, name)


def handle_character_panel_key(event, game_state, can_open):
    if handle_journal_key(event, game_state, can_open):
        return True
    state = game_state.act_three
    panel_open = game_state.sidebar_tab == "stats"
    if event.key == pygame.K_TAB:
        if panel_open:
            if not getattr(event, "repeat", False):
                set_sidebar_tab(game_state, "closed")
            return True
        if can_open and not getattr(event, "repeat", False):
            set_sidebar_tab(game_state, "stats")
            return True
        return False
    if not panel_open:
        return False

    if getattr(event, "automatic_movement", False):
        return True
    if event.key == pygame.K_ESCAPE:
        if game_state.player.act_three.item_drag is not None:
            game_state.player.act_three.item_drag = None
        else:
            set_sidebar_tab(game_state, "closed")
        return True
    if game_state.player.act_three.item_drag is not None:
        return True

    layout = get_player_hud_layout(game_state.player)
    panel = layout["right_bar"]["character_panel"]
    belt_slots = layout["down_bar"]["consumable_belt"]["slots"]
    rectangles = get_character_panel_focus_rectangles(
        panel, belt_slots, game_state.player, layout["down_bar"]["abilities"]["slots"],
    )
    focus = resolve_character_panel_focus(rectangles, state.character_panel_focus)
    state.character_panel_focus = focus
    state.character_panel_keyboard_focus = True

    focus_parts = focus.split(":")
    if (
        focus_parts[0] == "attribute"
        and focus_parts[1] in game_state.player.act_three.pending_attribute_upgrades
        and game_state.player.attribute_points > 0
        and event.key in (pygame.K_a, pygame.K_d, pygame.K_LEFT, pygame.K_RIGHT)
    ):
        if not getattr(event, "repeat", False):
            change = (
                cancel_act_three_attribute_upgrade
                if event.key in (pygame.K_a, pygame.K_LEFT)
                else queue_act_three_attribute_upgrade
            )
            change(game_state.player, focus_parts[1])
        state.character_panel_focus = f"attribute:{focus_parts[1]}"
        return True

    if event.key in CHORD_MOVEMENT_KEYS:
        state.character_panel_focus = move_panel_focus(
            rectangles, focus, movement_direction_for_key(event.key),
        )
    elif focus_parts[0] == "ability" and event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
        if not getattr(event, "repeat", False):
            set_sidebar_tab(game_state, "closed")
            pygame.event.post(pygame.event.Event(
                pygame.KEYDOWN, key={"e": pygame.K_e, "q": pygame.K_q, "f": pygame.K_f}[focus_parts[1]],
            ))
    elif event.key == pygame.K_SPACE and not getattr(event, "repeat", False):
        confirm_character_panel_upgrades(game_state)
    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and not getattr(event, "repeat", False):
        if focus.startswith("attribute:"):
            _, name, *actions = focus.split(":")
            activate_character_attribute(game_state, name, actions[0] if actions else "plus")
        elif focus == "confirm":
            confirm_character_panel_upgrades(game_state)
    elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT) and not getattr(event, "repeat", False):
        section, _, slot_name = focus.partition(":")
        if section in ("inventory", "belt"):
            slots = belt_slots if section == "belt" else panel["inventory"]["slots"]
            discard_item(
                game_state, sorted(slots).index(slot_name), pygame.time.get_ticks(),
                from_belt=section == "belt",
            )
    elif event.key in (pygame.K_LCTRL, pygame.K_RCTRL) and not getattr(event, "repeat", False):
        if focus_parts[0] == "belt":
            _move_focused_belt_item(game_state, panel, belt_slots, focus_parts[1])
    elif focus.startswith("inventory:") and not getattr(event, "repeat", False):
        belt_slot = BELT_SLOTS_BY_KEY.get(event.key)
        if belt_slot is not None:
            slot_name = focus.split(":", 1)[1]
            source_index = sorted(panel["inventory"]["slots"]).index(slot_name)
            assign_inventory_item_to_belt(game_state, source_index, belt_slot)
    return True


def _move_focused_belt_item(game_state, panel, belt_slots, slot_name):
    player = game_state.player
    source = sorted(belt_slots).index(slot_name)
    if not player.act_three.inventory_unlocked or belt_item(player, source) is None:
        return
    target = next((index for index, item in enumerate(get_inventory_slots(player)) if item is None), None)
    if target is None:
        add_log_message(game_state.combat_log, "Make room in your pack first.", category="warning")
    elif move_belt_item_to_inventory(player, source, target):
        inventory_slots = sorted(panel["inventory"]["slots"])
        if target < len(inventory_slots):
            game_state.act_three.character_panel_focus = f"inventory:{inventory_slots[target]}"
