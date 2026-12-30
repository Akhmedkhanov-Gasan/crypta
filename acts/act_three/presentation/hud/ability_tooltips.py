import pygame
from acts.act_three.presentation.descriptions.abilities import ability_damage_lines

from acts.act_three.abilities import (
    get_ability_definition,
    is_ability_slot_unlocked,
)
from acts.act_three.abilities.charges import (
    ability_charge_hint,
    ability_active,
    get_act_three_ability_charge_state,
)
from acts.act_two.presentation.hud_tooltips import (
    ability_tooltip_content as inherited_ability_tooltip_content,
)
from game.rune_catalog import RUNES_BY_ID
from presentation.figma_ui import figma_rect
from presentation.tooltips import TooltipContent


_ABILITY_ACCENT = (126, 105, 168)
_LOCKED_ACCENT = (111, 73, 73)

_PASSIVE_RUNES = frozenset({
    "rune_of_the_veil",
    "rune_of_resonance",
    "rune_of_impact",
})


def hovered_ability_slot(
    slots,
    mouse_position,
):
    if mouse_position is None:
        return None

    for slot_name, slot_layout in slots.items():
        if figma_rect(
            slot_layout["hitbox"]
        ).collidepoint(mouse_position):
            return slot_name.removeprefix(
                "ability_"
            )

    return None


def draw_ability_slot_highlight(
    screen,
    slot_layout,
    locked,
):
    rectangle = figma_rect(
        slot_layout["hitbox"]
    )
    accent = (
        _LOCKED_ACCENT
        if locked
        else _ABILITY_ACCENT
    )

    highlight = pygame.Surface(
        rectangle.size,
        pygame.SRCALPHA,
    )

    pygame.draw.rect(
        highlight,
        (*accent, 35),
        highlight.get_rect(),
        border_radius=6,
    )
    pygame.draw.rect(
        highlight,
        (*accent, 180),
        highlight.get_rect(),
        width=1,
        border_radius=6,
    )

    screen.blit(
        highlight,
        rectangle,
    )


def _format_charge(value):
    if float(value).is_integer():
        return str(int(value))

    return f"{value:.1f}"


def _ability_charge(
    player,
    slot,
    ability,
):
    return get_act_three_ability_charge_state(
        player,
        slot,
    )


def ability_tooltip_content(
    player,
    slot,
):
    if slot is None or not is_ability_slot_unlocked(player, slot):
        return None

    ability = get_ability_definition(
        player.subclass,
        slot,
    )

    if ability is None:
        return None

    if ability.inherited:
        selected_rune = RUNES_BY_ID.get(
            player.selected_rune_id
        )
        inherited_content = (
            inherited_ability_tooltip_content(
                player.player_class,
                selected_rune,
            )
        )
        title = inherited_content.title
        description_lines = inherited_content.lines
    else:
        from acts.act_three.rune_master.definitions import equipped_rune

        rune = equipped_rune(player, slot)
        title = rune.name if rune else ability.name
        description_lines = (
            rune.description if rune else ability.description,
        )

    description_lines = (*description_lines, *ability_damage_lines(player, slot))
    slot_title = (
        f"{slot.upper()}  |  {title}"
    )

    from acts.act_three.abilities.charges import ability_is_passive

    if ability_is_passive(player, slot):
        return TooltipContent(
            title=slot_title,
            lines=(
                *description_lines,
                "Passive effect. No activation or charge required.",
            ),
            accent=_ABILITY_ACCENT,
        )

    if player.subclass == "warlock":
        from acts.act_three.abilities.blood_magic import can_pay_skill, skill_health_cost, skill_charge_state
        from acts.act_three.abilities.warlock_runes import demon_attack_cost
        from acts.act_three.bloody_altar.catalog import has_pact
        from math import ceil

        cost = skill_health_cost(player, slot)
        extra = demon_attack_cost(player) if slot == "e" else 0
        current, required = skill_charge_state(player, slot)
        cost_lines = (
            f"CHARGE: {_format_charge(current)}/{_format_charge(required)} successful hits.",
            "Full charge: no Blood Magic HP cost.",
            f"Current Blood Magic cost: {cost} HP. Must leave at least 1 HP.",
        )
        if extra:
            cost_lines += (f"Demon Form: +{extra} HP per attack, including this cast.",)
        if slot == "e" and has_pact(player, "shattered_seal"):
            cost_lines += (f"Shattered Seal: an additional {max(1, ceil(player.max_health * 0.05))} HP; this sacrifice can kill you.",)
        state = (
            "READY" if cost == 0 else "BLOOD CAST"
        ) if can_pay_skill(player, slot, extra) else "INSUFFICIENT HP"
        return TooltipContent(f"{slot_title} | {state}", (*description_lines, *cost_lines), _ABILITY_ACCENT)

    current_charge, required_charge = (
        _ability_charge(
            player,
            slot,
            ability,
        )
    )

    charge_line = (
        f"READY  |  {_format_charge(current_charge)}/{_format_charge(required_charge)}"
        if current_charge >= required_charge
        else (
            "CHARGE  |  "
            f"{_format_charge(current_charge)}"
            "/"
            f"{_format_charge(required_charge)}"
        )
    )
    if ability_active(player, slot):
        charge_line = f"ACTIVE  |  CHARGE {_format_charge(current_charge)}/{_format_charge(required_charge)}"

    return TooltipContent(
        title=slot_title,
        lines=(
            *description_lines,
            charge_line,
            ability_charge_hint(player, slot),
        ),
        accent=_ABILITY_ACCENT,
    )
