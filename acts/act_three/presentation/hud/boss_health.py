import pygame

from acts.act_three.enemies.catalog import ACT_THREE_ENEMY_TYPES
from acts.act_three.presentation.hud.boss_health_effects import draw_animated_boss_fill
from acts.act_three.presentation.hud.layout import get_layout_rect
from presentation.figma_ui import draw_figma_text, get_figma_font


_PENITENT_HEALTH_PHASES = frozenset({
    "first", "kneel", "vow", "rise", "draw", "second", "throw", "farewell", "dying",
})


def _active_confessor(floor):
    encounter = floor.confessor_encounter
    if encounter is None:
        return None
    if encounter["phase"] in ("torment", "warned", "complete") or encounter["scene"] in ("warning", "death"):
        return None
    return encounter


def active_lantern_warden(floor):
    encounter = floor.lantern_encounter
    if encounter is not None and encounter["phase"] == "combat":
        enemy = encounter["enemy"]
        if enemy.health > 0:
            return enemy
    return None


def _active_boss(floor, confessor):
    if confessor is not None:
        return confessor["enemy"]
    penitent = floor.penitent_gate
    if penitent is not None and penitent["phase"] in _PENITENT_HEALTH_PHASES:
        return next((enemy for enemy in floor.enemies if enemy.type == "the_penitent_blade"), None)
    return active_lantern_warden(floor)


def _draw_capture_progress(screen, rectangle, encounter, scale):
    remaining = encounter["capture_turns"]
    message = (
        f"BREAK ITS HOLD: {encounter['capture_damage']}/{encounter['capture_required']} DAMAGE"
        f"  |  {remaining} TURNS"
    )
    font = get_figma_font({
        "font": {"family": "Asul", "style": "Regular", "size": max(1, round(13 * scale))},
    })
    label = font.render(message, True, (233, 174, 174))
    text_rect = label.get_rect(midtop=(rectangle.centerx, rectangle.bottom + round(4 * scale)))
    screen.blit(label, text_rect)
    track = pygame.Rect(
        rectangle.x, text_rect.bottom + round(4 * scale),
        rectangle.width, max(1, round(4 * scale)),
    )
    pygame.draw.rect(screen, (42, 25, 44), track)
    fraction = max(0.0, min(1.0, remaining / max(1, encounter["capture_total"])))
    pygame.draw.rect(screen, (178, 106, 125), (track.x, track.y, round(track.width * fraction), track.height))


def draw_boss_health(screen, game_state, assets, layout, current_time):
    confessor = _active_confessor(game_state.floor)
    boss = _active_boss(game_state.floor, confessor)
    if boss is None:
        assets.pop("hud_boss_health_trail", None)
        return

    fill = get_layout_rect(layout, "boss_hp", "fill")
    frame = get_layout_rect(layout, "boss_hp", "frame")
    maximum = max(1, boss.max_health)
    health = max(0, min(boss.health, maximum))
    pygame.draw.rect(screen, (20, 13, 14), fill)
    if confessor is not None:
        previous_boss, previous_health, updated = assets.get(
            "hud_boss_health_trail", (None, health, current_time),
        )
        if previous_boss is not boss or current_time < updated:
            previous_health, updated = health, current_time
        elapsed = min(100, current_time - updated)
        trail = max(health, previous_health - maximum * elapsed / 1400)
        assets["hud_boss_health_trail"] = (boss, trail, current_time)
        trail_width = round(fill.width * trail / maximum)
        pygame.draw.rect(screen, (119, 81, 99), (fill.x, fill.y, trail_width, fill.height))
    filled_width = round(fill.width * health / maximum)
    if filled_width:
        draw_animated_boss_fill(screen, assets, boss.type, fill, filled_width, current_time)
    screen.blit(assets["hud_boss_hp_frame"], frame)
    boss_name = ACT_THREE_ENEMY_TYPES[boss.type]["display_name"]
    draw_figma_text(screen, layout["boss_hp"]["name"], text_override=boss_name, wrap=True)
    if confessor is not None and confessor["phase"] == "capture":
        _draw_capture_progress(screen, frame, confessor, assets.get("hud_render_scale", 1.0))
