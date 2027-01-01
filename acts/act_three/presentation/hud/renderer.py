import math
from acts.act_three.abilities.paladin_runes import effective_dodge_chance
from acts.act_three.bloody_altar.effects import critical_multiplier

import pygame
from presentation.log_feedback import draw_new_log_entry
from acts.act_three.presentation.hud.boss_health import draw_boss_health
from presentation.window_transitions import window_transitions
from acts.act_three.presentation.hud.belt_art import draw_belt_frame, draw_belt_abilities, draw_belt_image
from acts.act_three.presentation.hud.status_effects import draw_player_statuses
from acts.act_three.presentation.hud.slot_highlight import draw_belt_slot_highlight, draw_slot_highlight
from acts.act_three.presentation.hud.ability_tooltips import ability_tooltip_content

from acts.act_three.equipment import equipment_rank_bonus
from acts.act_three.items.use import HEALING_ITEMS
from acts.act_three.trader_catalog import TRADER_ITEMS

from acts.act_three.presentation.hud.inventory import draw_inventory, draw_inventory_drag
from acts.act_three.presentation.hud.panel_art import (
    draw_panel_equipment,
    draw_panel_image,
    draw_panel_rank_track,
    draw_panel_row_background,
)

from acts.act_three.abilities import (
    get_passive_definition,
)
from acts.act_two.bloody_altar import (
    healing_consumables_are_blocked,
)
from acts.act_two.consumables import (
    get_act_two_consumable_slots,
)
from acts.act_two.presentation.hud_tooltips import (
    consumable_tooltip_content,
)
from acts.act_three.presentation.hud.geometry import (
    get_character_panel_focus_rectangles,
    get_act_three_journal_scroll_ratio,
    get_act_three_journal_scrollbar_rectangles,
    resolve_character_panel_focus,
)
from acts.act_three.presentation.hud.layout import (
    get_layout_rect,
)
from acts.act_three.presentation.hud.tooltips import (
    character_panel_tooltip_content,
    draw_character_panel_highlight,
    get_character_panel_hover,
)
from game.progression import experience_required_for_level
from presentation.text import get_event_color, wrap_text
from presentation.tooltips import TooltipContent
from presentation.tooltips.dark import draw_tooltip
from presentation.figma_ui import (
    draw_figma_rectangle,
    draw_figma_text,
    figma_rect,
    get_figma_font as get_layout_font,
)
from acts.act_three.progression import (
    can_queue_act_three_attribute_upgrade,
    get_act_three_attribute_preview,
    get_pending_attribute_points,
)

_TEXT_COLOR = (174, 154, 143)
_EMPTY_BAR_COLOR = (13, 10, 11)
_XP_COLOR = (112, 63, 42)
_ACTIVE_CHARGE_COLOR = (161, 28, 28)
_INACTIVE_CHARGE_COLOR = (77, 73, 73)
_FLAME_SEQUENCE = (0, 1, 2, 1, 3, 2)
_FLAME_FRAME_MS = 220
_CANDLE_GLOW_CACHE = {}

_SUBCLASS_NAMES = {
    "assassin": "ASSASSIN",
    "archer": "ARCHER",
    "berserker": "BERSERKER",
    "paladin": "PALADIN",
    "summoner": "SUMMONER",
    "warlock": "WARLOCK",
}


def _ratio(value, maximum):
    if maximum <= 0:
        return 0.0

    return max(
        0.0,
        min(1.0, value / maximum),
    )


def _blit_asset(screen, assets, name, rectangle):
    image = assets.get(name)

    if image is not None:
        screen.blit(image, rectangle)


def _get_candle_glow(radius, alpha):
    cache_key = (radius, alpha)
    cached = _CANDLE_GLOW_CACHE.get(cache_key)

    if cached is not None:
        return cached

    size = radius * 2
    glow = pygame.Surface(
        (size, size),
        pygame.SRCALPHA,
    )

    pygame.draw.circle(
        glow,
        (255, 109, 28, alpha // 4),
        (radius, radius),
        radius,
    )
    pygame.draw.circle(
        glow,
        (255, 143, 42, alpha // 2),
        (radius, radius),
        max(1, radius // 2),
    )
    pygame.draw.circle(
        glow,
        (255, 196, 89, alpha),
        (radius, radius),
        max(1, radius // 5),
    )

    glow = pygame.transform.gaussian_blur(
        glow,
        max(1, radius // 3),
    )

    _CANDLE_GLOW_CACHE[cache_key] = glow
    return glow


def _draw_candle_flame(
    screen,
    frames,
    rectangle,
    current_time,
    phase_offset,
    glow_radius,
):
    sequence_position = (
        current_time // _FLAME_FRAME_MS
        + phase_offset
    ) % len(_FLAME_SEQUENCE)

    frame_index = _FLAME_SEQUENCE[
        sequence_position
    ]

    pulse = (
        math.sin(
            current_time * 0.011
            + phase_offset * 1.7
        )
        + 1.0
    ) / 2.0

    radius = glow_radius + round(pulse * 3)
    alpha = 18 + round(pulse * 10)
    glow = _get_candle_glow(
        radius,
        alpha,
    )

    glow_center = (
        rectangle.centerx,
        rectangle.centery + 2,
    )

    screen.blit(
        glow,
        glow.get_rect(center=glow_center),
    )
    screen.blit(
        frames[frame_index],
        rectangle,
    )


def _draw_candles(
    screen,
    assets,
    layout,
    current_time,
):
    flame_assets = assets["hud_candle_flames"]

    small_rectangle = get_layout_rect(
        layout,
        "top_bar",
        "candles",
        "small",
    )
    large_rectangle = get_layout_rect(
        layout,
        "top_bar",
        "candles",
        "large",
    )

    _draw_candle_flame(
        screen,
        flame_assets["small"],
        small_rectangle,
        current_time,
        0,
        20,
    )
    _draw_candle_flame(
        screen,
        flame_assets["large"],
        large_rectangle,
        current_time,
        3,
        27,
    )


def _draw_left_text(
    screen,
    font,
    text,
    rectangle,
    color=_TEXT_COLOR,
):
    surface = font.render(str(text), True, color)
    screen.blit(
        surface,
        surface.get_rect(
            midleft=rectangle.midleft,
        ),
    )
def _draw_dynamic_figma_text(
    screen,
    text_spec,
    value,
    color=None,
):
    runtime_spec = {
        **text_spec,
        "text": str(value),
    }

    if color is not None:
        runtime_spec["color"] = {
            "r": color[0],
            "g": color[1],
            "b": color[2],
            "a": (
                color[3]
                if len(color) > 3
                else 255
            ),
        }

    draw_figma_text(
        screen,
        runtime_spec,
    )

def _draw_fill(
    screen,
    rectangle,
    ratio,
    color,
    image=None,
):
    pygame.draw.rect(
        screen,
        _EMPTY_BAR_COLOR,
        rectangle,
    )

    width = round(
        rectangle.width
        * max(0.0, min(1.0, ratio))
    )

    if width <= 0:
        return

    if image is None:
        pygame.draw.rect(
            screen,
            color,
            (
                rectangle.x,
                rectangle.y,
                width,
                rectangle.height,
            ),
        )
        return

    screen.blit(
        image,
        rectangle.topleft,
        pygame.Rect(
            0,
            0,
            width,
            rectangle.height,
        ),
    )


def _draw_top_bar(
    screen,
    game_state,
    fonts,
    assets,
    layout,
    current_time,
):
    player = game_state.player

    portrait_back = get_layout_rect(
        layout,
        "top_bar",
        "portrait_back",
    )
    portrait_rect = get_layout_rect(
        layout,
        "top_bar",
        "portrait",
    )
    hp_rect = get_layout_rect(
        layout,
        "top_bar",
        "hp_fill",
    )
    xp_rect = get_layout_rect(
        layout,
        "top_bar",
        "xp_fill",
    )

    pygame.draw.rect(
        screen,
        (0, 0, 0),
        portrait_back,
    )

    portrait = assets["hud_portraits"].get(
        player.subclass
    )

    if portrait is not None:
        screen.blit(
            portrait,
            portrait_rect,
        )

    experience_required = experience_required_for_level(
        player.level
    )

    _draw_fill(
        screen,
        hp_rect,
        _ratio(
            player.health,
            player.max_health,
        ),
        _ACTIVE_CHARGE_COLOR,
        assets.get("hud_hp_fill"),
    )

    _draw_fill(
        screen,
        xp_rect,
        _ratio(
            player.experience,
            experience_required,
        ),
        _XP_COLOR,
        assets.get("hud_xp_fill"),
    )

    _blit_asset(
        screen,
        assets,
        "hud_top_bar_frame",
        get_layout_rect(
            layout,
            "top_bar",
            "frame",
        ),
    )

    _draw_candles(
        screen,
        assets,
        layout,
        current_time,
    )

    hp_text = layout["top_bar"]["hp_text"]
    xp_text = layout["top_bar"]["xp_text"]
    level_text = layout["top_bar"]["level"]

    _draw_dynamic_figma_text(
        screen,
        hp_text,
        f"{player.health}/{player.max_health}",
    )

    _draw_dynamic_figma_text(
        screen,
        xp_text,
        f"{player.experience}/{experience_required}",
    )

    _draw_dynamic_figma_text(
        screen,
        level_text,
        player.level,
    )


def _draw_combat_log(
    screen,
    game_state,
    fonts,
    assets,
    layout,
):
    combat_log = layout["down_bar"]["combat_log"]

    _blit_asset(
        screen,
        assets,
        "hud_combat_log_frame",
        get_layout_rect(
            layout,
            "down_bar",
            "combat_log",
            "frame",
        ),
    )

    viewport = get_layout_rect(
        layout,
        "down_bar",
        "combat_log",
        "viewport",
    )
    row_text = combat_log["row_template"]["text"]
    row_font = get_layout_font(row_text)
    lines = []

    for message in game_state.combat_log[-5:]:
        wrapped = wrap_text(
            row_font,
            message,
            viewport.width,
        )

        lines.extend(
            (line, message)
            for line in wrapped
        )

    row_height = max(
        17,
        combat_log["row_template"]["rect"]["height"],
    )

    for index, (line, message) in enumerate(lines[-3:]):
        rectangle = pygame.Rect(
            viewport.x,
            viewport.y + index * row_height,
            viewport.width,
            row_height,
        )

        draw_new_log_entry(screen, message, rectangle.clip(viewport))
        _draw_left_text(
            screen,
            row_font,
            line,
            rectangle,
            get_event_color(message),
        )


def _draw_consumables(
    screen,
    player,
    fonts,
    assets,
    layout,
    mouse_position,
):
    draw_belt_frame(screen, player, assets, layout)

    slots = layout[
        "down_bar"
    ]["consumable_belt"]["slots"]

    stored_items = get_act_two_consumable_slots(
        player
    )
    belt_sprites = {
        **assets.get("act_three_inventory_sprites", {}),
        **assets.get("act_three_special_item_sprites", {}),
        **assets.get("act_three_sell_item_sprites", {}),
        **assets.get("act_three_consumable_belt_sprites", {}),
    }
    healing_blocked = (
        healing_consumables_are_blocked(player)
    )
    hovered_item = None
    drag = player.act_three.item_drag
    moving = drag is not None and drag.moving

    for index, slot_name in enumerate(
        sorted(slots)
    ):
        slot = slots[slot_name]
        draw_belt_image(screen, assets, slot.get("background"))
        hitbox = figma_rect(
            slot["hitbox"]
        )

        item = (
            stored_items[index]
            if index < len(stored_items)
            else None
        )

        is_hovered = mouse_position is not None and hitbox.collidepoint(mouse_position)
        is_drag_source = moving and drag.from_belt and drag.slot == index
        if moving and not is_drag_source and index < len(stored_items):
            if drag.from_belt or drag.item in TRADER_ITEMS:
                draw_belt_slot_highlight(screen, hitbox, scale=assets.get("hud_render_scale", 1.0), focused=is_hovered)

        if item is None or is_drag_source:
            continue

        if is_hovered and not moving:
            hovered_item = item

        if not moving and (is_hovered or player.act_three.consumable_aim_slot == index):
            draw_belt_slot_highlight(
                screen, hitbox, scale=assets.get("hud_render_scale", 1.0),
                focused=player.act_three.consumable_aim_slot == index,
            )

        icon = belt_sprites.get(item)

        if icon is None:
            continue

        icon_rectangle = figma_rect(
            slot["icon"]
        )
        fitted = icon.get_rect().fit(icon_rectangle)
        displayed_icon = pygame.transform.smoothscale(icon, fitted.size)

        screen.blit(
            displayed_icon,
            fitted,
        )

        if (
            healing_blocked
            and item in HEALING_ITEMS
        ):
            disabled_overlay = pygame.Surface(
                icon_rectangle.size,
                pygame.SRCALPHA,
            )
            disabled_overlay.fill(
                (10, 7, 12, 175)
            )

            screen.blit(
                disabled_overlay,
                icon_rectangle,
            )

    for slot in slots.values():
        draw_belt_image(screen, assets, slot.get("number"))

    if hovered_item is None:
        return None

    tooltip = _belt_tooltip(player, hovered_item, healing_blocked)
    if tooltip is not None and player.act_three.inventory_unlocked and hovered_item not in ("sealed_urn", "broken_urn"):
        return TooltipContent(
            tooltip.title,
            (*tooltip.lines, "Select belt slot in character panel, then Ctrl: move to pack."),
            tooltip.accent,
        )
    return tooltip


def _belt_tooltip(player, hovered_item, healing_blocked):
    from acts.act_three.trader_catalog import TRADER_SELL_ITEMS, trader_item
    from acts.act_three.items.inventory import ORE_ITEM_NAMES
    from acts.act_three.items.special import SPECIAL_ITEM_NAMES, SPECIAL_ITEM_DESCRIPTIONS

    if hovered_item is None:
        return None
    if hovered_item in ("sealed_urn", "broken_urn"):
        lines = (
            ("Deliver it to the abandoned altar. Click or press its belt key to open it.",)
            if hovered_item == "sealed_urn" else ("Return the empty vessel to the trader.",)
        )
        return TooltipContent(hovered_item.replace("_", " ").title(), lines, (150, 104, 168))
    if hovered_item in TRADER_SELL_ITEMS:
        return TooltipContent(TRADER_SELL_ITEMS[hovered_item], ("Sell to a trader.",), (181, 145, 81))
    if hovered_item in ORE_ITEM_NAMES:
        return TooltipContent(ORE_ITEM_NAMES[hovered_item], ("Crafting material.", "Shift: drop in front."), (176, 139, 214))
    if hovered_item in SPECIAL_ITEM_NAMES:
        return TooltipContent(SPECIAL_ITEM_NAMES[hovered_item], (SPECIAL_ITEM_DESCRIPTIONS[hovered_item],), (181, 145, 81))
    item = trader_item(player, hovered_item) if hovered_item in TRADER_ITEMS else None
    if item is None:
        return consumable_tooltip_content(hovered_item, False)
    from acts.act_three.presentation.descriptions.items import consumable_lines

    lines = (*consumable_lines(player, hovered_item), "In the character panel, select this belt slot and press Shift to drop.")
    return TooltipContent(item.name, lines, (181, 145, 81))


def _draw_abilities(screen, player, assets, layout, mouse_position):
    return draw_belt_abilities(screen, player, assets, layout, mouse_position)


def _draw_gold(
    screen,
    player,
    fonts,
    assets,
    layout,
):
    _blit_asset(
        screen,
        assets,
        "hud_gold_icon",
        get_layout_rect(
            layout,
            "down_bar",
            "gold",
            "icon",
        ),
    )

    value_text = layout["down_bar"]["gold"]["value"]

    _draw_dynamic_figma_text(
        screen,
        value_text,
        player.gold_count,
    )


def _draw_tabs(
    screen,
    game_state,
    assets,
    layout,
    mouse_position,
):
    _blit_asset(
        screen,
        assets,
        "hud_tabs_frame",
        get_layout_rect(
            layout,
            "right_bar",
            "tabs",
            "frame",
        ),
    )

    if game_state.player.attribute_points > 0:
        pulse_progress = (pygame.time.get_ticks() % 1200) / 1200
        pulse_strength = 1.0 - abs(pulse_progress * 2.0 - 1.0)
        indicator = assets["hud_level_up_indicator"].copy()
        indicator.set_alpha(round(145 + 110 * pulse_strength))
        screen.blit(
            indicator,
            get_layout_rect(layout, "right_bar", "tabs", "level_up_indicator"),
        )

    active_tab = getattr(
        game_state,
        "sidebar_tab",
        "closed",
    )
    buttons = layout["right_bar"]["tabs"]["buttons"]

    for button_name, button_layout in buttons.items():
        button_rectangle = figma_rect(
            button_layout["hitbox"]
        )

        is_hovered = (
            mouse_position is not None
            and button_rectangle.collidepoint(
                mouse_position
            )
        )
        is_selected = button_name == active_tab

        if not (is_hovered or is_selected):
            continue

        draw_figma_rectangle(
            screen,
            button_layout["highlight"],
        )


def _draw_rank_track(
    screen,
    assets,
    track,
    current_rank,
):
    draw_panel_rank_track(screen, assets, track, current_rank)


def _draw_character_panel(
    screen,
    game_state,
    fonts,
    assets,
    layout,
    mouse_position,
):
    from acts.act_three.presentation.sidebar import (
        _damage_value,
    )

    player = game_state.player
    preview_player = get_act_three_attribute_preview(player)
    pending_points = get_pending_attribute_points(player)
    panel = layout["right_bar"]["character_panel"]
    belt_slots = layout["down_bar"]["consumable_belt"]["slots"]
    rectangles = get_character_panel_focus_rectangles(
        panel, belt_slots, player, layout["down_bar"]["abilities"]["slots"],
    )
    focus = resolve_character_panel_focus(rectangles, game_state.act_three.character_panel_focus)
    keyboard_focus = game_state.act_three.character_panel_keyboard_focus
    tooltip_position = rectangles[focus].midright if keyboard_focus else mouse_position
    focus_parts = focus.split(":")
    hovered_item = get_character_panel_hover(
        panel,
        None if keyboard_focus else mouse_position,
    )
    equipment_unlocked = player.act_three.inventory_unlocked and player.act_three.blacksmith_quest.get("completed", False)
    if not equipment_unlocked and hovered_item is not None and hovered_item[0] == "equipment":
        hovered_item = None
    if keyboard_focus and focus_parts[0] not in ("inventory", "belt", "ability", "confirm"):
        hovered_item = tuple(focus_parts[:2])
    _blit_asset(
        screen,
        assets,
        "hud_character_panel_frame",
        get_layout_rect(
            layout,
            "right_bar",
            "character_panel",
            "frame",
        ),
    )
    equipment = panel["equipment"]
    if equipment_unlocked:
        for track_name in ("weapon", "armor"):
            draw_panel_row_background(screen, equipment[track_name])
    for section in ("attributes", "combat_stats"):
        for row in panel[section]["rows"].values():
            draw_panel_row_background(screen, row)

    for decoration in panel["combat_stats"].get("decorations", ()):
        draw_panel_image(screen, assets, "inventory_decoration", decoration)

    confirm_state = "active" if pending_points > 0 else "deactive"
    _blit_asset(
        screen,
        assets,
        f"hud_character_panel_button_{confirm_state}",
        figma_rect(panel["confirm"][f"button_{confirm_state}"]),
    )
    draw_character_panel_highlight(
        screen,
        panel,
        hovered_item,
    )
    class_name_text = panel["class_name"]
    attribute_points = panel["attribute_points"]

    _draw_dynamic_figma_text(
        screen,
        class_name_text,
        _SUBCLASS_NAMES.get(
            player.subclass,
            "UNBOUND",
        ),
    )

    draw_figma_text(
        screen,
        attribute_points["label"],
    )

    _draw_dynamic_figma_text(
        screen,
        attribute_points["value"],
        player.attribute_points - pending_points,
    )

    ranks = preview_player.attribute_ranks

    for name, row in panel["attributes"]["rows"].items():
        if player.act_three.pending_attribute_upgrades.get(name, 0) > 0:
            draw_panel_image(screen, assets, "minus_icon", row.get("minus_icon"))
        if can_queue_act_three_attribute_upgrade(player, name):
            draw_panel_image(screen, assets, "plus_icon", row.get("plus_icon"))
        draw_figma_text(
            screen,
            row["label"],
        )

        _draw_dynamic_figma_text(
            screen,
            row["value"],
            ranks.get(name, 0),
        )

    if equipment_unlocked:
        draw_panel_equipment(screen, assets, equipment)
        draw_figma_text(screen, equipment["heading"]["label"])
        for track_name in ("weapon", "armor"):
            track_label = equipment[track_name].get("label")
            if track_label is not None:
                draw_figma_text(screen, track_label)

    weapon_rank = getattr(
        player,
        "weapon_rank",
        0,
    )
    armor_rank = getattr(
        player,
        "armor_rank",
        0,
    )

    if equipment_unlocked:
        _draw_rank_track(screen, assets, equipment["weapon"], weapon_rank)
        _draw_rank_track(screen, assets, equipment["armor"], armor_rank)
    else:
        seal = equipment.get("seal")
        if seal is None:
            bounds = figma_rect(equipment["weapon"]["hitbox"]).union(figma_rect(equipment["armor"]["hitbox"]))
            bounds = bounds.union(figma_rect(equipment["heading"]["rect"]))
            seal = {"x": bounds.x, "y": bounds.y, "width": bounds.width, "height": bounds.height}
        draw_panel_image(screen, assets, "equipment_seal", seal)

    armor_value = f"{equipment_rank_bonus(armor_rank, armor=True)}%"

    combat_values = {
        "damage": _damage_value(preview_player),
        "armor": armor_value,
        "critical_chance": (
            f"{round(preview_player.crit_chance * 100)}%"
        ),
        "critical_damage": (
            f"x{critical_multiplier(preview_player):.2f}"
        ),
        "dodge_chance": (
            f"{round(effective_dodge_chance(preview_player) * 100)}%"
        ),
    }

    for name, row in panel["combat_stats"]["rows"].items():
        draw_figma_text(
            screen,
            row["label"],
        )

        _draw_dynamic_figma_text(
            screen,
            row["value"],
            combat_values.get(name, 0),
        )

    passive_layout = panel["subclass_passive"]
    passive_definition = get_passive_definition(
        player.subclass
    )

    if passive_definition is not None:
        passive_icon = assets.get(
            passive_definition.icon_asset
        )
        passive_icon_rectangle = figma_rect(
            passive_layout["icon"]
        )

        if passive_icon is not None:
            screen.blit(
                pygame.transform.smoothscale(
                    passive_icon,
                    passive_icon_rectangle.size,
                ),
                passive_icon_rectangle,
            )

        _draw_dynamic_figma_text(
            screen,
            passive_layout["name"],
            passive_definition.name,
        )

        draw_figma_text(
            screen,
            passive_layout["value"],
            text_override=passive_definition.description,
            wrap=True,
        )

    tooltip_content = character_panel_tooltip_content(
        hovered_item,
        preview_player,
        combat_values,
    )
    inventory_tooltip = draw_inventory(
        screen,
        player,
        assets,
        panel,
        None if keyboard_focus and player.act_three.item_drag is None else mouse_position,
        focused_slot=focus_parts[1] if keyboard_focus and focus_parts[0] == "inventory" else None,
    )
    if inventory_tooltip is not None:
        tooltip_content = inventory_tooltip
    if keyboard_focus and focus_parts[0] == "belt":
        slot_index = sorted(belt_slots).index(focus_parts[1])
        item_id = get_act_two_consumable_slots(player)[slot_index]
        tooltip_content = _belt_tooltip(player, item_id, healing_consumables_are_blocked(player))
    if keyboard_focus and focus_parts[0] == "ability":
        tooltip_content = ability_tooltip_content(player, focus_parts[1])

    if keyboard_focus and (focus_parts[0] in ("belt", "ability", "confirm") or len(focus_parts) == 3):
        draw_highlight = draw_belt_slot_highlight if focus_parts[0] in ("belt", "ability") else draw_slot_highlight
        draw_highlight(
            screen, rectangles[focus], scale=assets.get("hud_render_scale", 1.0), focused=True,
        )

    if tooltip_content is not None:
        above_slot = keyboard_focus and focus_parts[0] in ("belt", "ability")
        draw_tooltip(
            screen,
            tooltip_content,
            rectangles[focus].midtop if above_slot else tooltip_position,
            scale=assets.get("hud_render_scale", 1.0),
            above=above_slot,
            beside=figma_rect(panel["frame"]) if keyboard_focus and not above_slot else None,
        )


def _draw_journal_panel(
    screen,
    game_state,
    fonts,
    assets,
    layout,
):
    journal = layout["journal_panel"]

    _blit_asset(
        screen,
        assets,
        "hud_journal_panel_frame",
        get_layout_rect(
            layout,
            "journal_panel",
            "frame",
        ),
    )

    viewport_rectangle = figma_rect(
        journal["viewport"]
    )

    row_template = journal["row_template"]
    text_template = row_template["text"]
    separator_template = row_template["separator"]

    text_template_rectangle = figma_rect(
        text_template["rect"]
    )
    separator_template_rectangle = figma_rect(
        separator_template["rect"]
    )

    text_font = get_layout_font(
        text_template
    )
    line_height = max(
        1,
        text_font.get_linesize(),
    )

    text_x = max(
        0,
        text_template_rectangle.x
        - viewport_rectangle.x,
    )
    separator_x = max(
        0,
        separator_template_rectangle.x
        - viewport_rectangle.x,
    )

    text_width = min(
        text_template_rectangle.width,
        viewport_rectangle.width - text_x,
    )
    separator_width = min(
        separator_template_rectangle.width,
        viewport_rectangle.width - separator_x,
    )

    separator_gap = max(
        0,
        separator_template_rectangle.top
        - text_template_rectangle.bottom,
    )

    rows = []
    content_height = 0

    for message in game_state.combat_log:
        wrapped_lines = wrap_text(
            text_font,
            str(message),
            text_width,
        ) or [""]

        text_height = max(
            line_height,
            len(wrapped_lines) * line_height,
        )

        rows.append(
            (
                wrapped_lines,
                message,
                text_height,
            )
        )

        content_height += (
            text_height
            + separator_gap
            + separator_template_rectangle.height
        )

    content_surface = pygame.Surface(
        (
            viewport_rectangle.width,
            max(
                viewport_rectangle.height,
                content_height,
            ),
        ),
        pygame.SRCALPHA,
    )

    content_y = 0

    for wrapped_lines, message, text_height in rows:
        draw_new_log_entry(content_surface, message, pygame.Rect(0, content_y, viewport_rectangle.width, text_height))
        text_color = get_event_color(message)
        runtime_text_spec = {
            **text_template,
            "rect": {
                "x": text_x,
                "y": content_y,
                "width": text_width,
                "height": text_height,
            },
        }

        _draw_dynamic_figma_text(
            content_surface,
            runtime_text_spec,
            "\n".join(wrapped_lines),
            text_color,
        )

        separator_y = (
            content_y
            + text_height
            + separator_gap
        )

        runtime_separator_spec = {
            **separator_template,
            "rect": {
                "x": separator_x,
                "y": separator_y,
                "width": separator_width,
                "height": (
                    separator_template_rectangle.height
                ),
            },
        }

        draw_figma_rectangle(
            content_surface,
            runtime_separator_spec,
        )

        content_y = (
            separator_y
            + separator_template_rectangle.height
        )

    maximum_scroll = max(
        0,
        content_height - viewport_rectangle.height,
    )

    scroll_ratio = get_act_three_journal_scroll_ratio(game_state)

    content_scroll = round(
        maximum_scroll * scroll_ratio
    )

    screen.blit(
        content_surface,
        viewport_rectangle.topleft,
        pygame.Rect(
            0,
            content_scroll,
            viewport_rectangle.width,
            viewport_rectangle.height,
        ),
    )

    _, thumb_rectangle = get_act_three_journal_scrollbar_rectangles(layout, scroll_ratio)

    _blit_asset(
        screen,
        assets,
        "hud_journal_scrollbar_thumb",
        thumb_rectangle,
    )


def draw_act_three_hud(
    screen,
    game_state,
    fonts,
    assets,
    current_time,
    mouse_position=None,
):
    layout = assets["act_three_hud_layout"]
    player = game_state.player
    if game_state.sidebar_tab == "stats" and game_state.act_three.character_panel_keyboard_focus:
        mouse_position = None

    _draw_top_bar(
        screen,
        game_state,
        fonts,
        assets,
        layout,
        current_time,
    )
    draw_boss_health(screen, game_state, assets, layout, current_time)
    _draw_combat_log(
        screen,
        game_state,
        fonts,
        assets,
        layout,
    )
    hud_tooltip = _draw_consumables(
        screen,
        player,
        fonts,
        assets,
        layout,
        mouse_position,
    )

    ability_tooltip = _draw_abilities(
        screen,
        player,
        assets,
        layout,
        mouse_position,
    )

    if ability_tooltip is not None:
        hud_tooltip = ability_tooltip
    status_tooltip = draw_player_statuses(screen, player, assets, layout, mouse_position)
    if status_tooltip is not None:
        hud_tooltip = status_tooltip
    if mouse_position is not None and get_layout_rect(layout, "down_bar", "gold").collidepoint(mouse_position):
        hud_tooltip = TooltipContent(
            "GOLD", ("Drag to a free adjacent tile to drop one coin.",), (181, 145, 81),
        )
    if mouse_position is not None and figma_rect(layout["top_bar"]["hp_text"]["rect"]).collidepoint(mouse_position):
        from acts.act_three.presentation.descriptions.combat import health_lines
        from acts.act_three.presentation.descriptions.items import healing_lines

        hud_tooltip = TooltipContent("HEALTH", (*health_lines(player), *healing_lines(player)), (139, 74, 89))
    _draw_gold(
        screen,
        player,
        fonts,
        assets,
        layout,
    )

    _draw_tabs(
        screen,
        game_state,
        assets,
        layout,
        mouse_position,
    )

    active_tab = getattr(
        game_state,
        "sidebar_tab",
        "closed",
    )

    transitions = window_transitions(assets, "hud_window_transitions", screen, game_state)
    scale = assets.get("hud_render_scale", 1.0)
    transitions.draw(
        "character", screen, active_tab == "stats", current_time,
        lambda layer: _draw_character_panel(
            layer,
            game_state,
            fonts,
            assets,
            layout,
            mouse_position,
        ),
        offset=(round(8 * scale), 0),
    )
    transitions.draw(
        "journal", screen, active_tab == "journal", current_time,
        lambda layer: _draw_journal_panel(
            layer,
            game_state,
            fonts,
            assets,
            layout,
        ),
        offset=(-round(8 * scale), 0),
    )
    if hud_tooltip is not None and player.act_three.item_drag is None:
        draw_tooltip(
            screen,
            hud_tooltip,
            mouse_position,
            scale=assets.get("hud_render_scale", 1.0),
        )
    draw_inventory_drag(screen, player, assets, mouse_position)
