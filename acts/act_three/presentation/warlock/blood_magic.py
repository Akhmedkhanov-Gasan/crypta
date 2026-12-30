import math

import pygame

from game.events import GameEventType


_FEEDBACK_MS = 950


def record_blood_magic_feedback(game_state, started_at):
    amount = sum(
        event.amount or 0
        for event in game_state.events
        if event.type is GameEventType.ABILITY
        and event.target == "hero"
        and event.data.get("kind") in ("blood_magic", "warlock_demon_hp_cost")
    )
    if amount:
        game_state.act_three.blood_magic_feedback = {
            "started_at": started_at,
            "amount": amount,
            "floor_index": game_state.floor_index,
        }


def draw_blood_magic_feedback(surface, game_state, sprite, position, font, current_time):
    feedback = game_state.act_three.blood_magic_feedback
    if feedback is None or feedback["floor_index"] != game_state.floor_index:
        return
    elapsed = current_time - feedback["started_at"]
    if not 0 <= elapsed < _FEEDBACK_MS:
        game_state.act_three.blood_magic_feedback = None
        return

    progress = elapsed / _FEEDBACK_MS
    flash = max(0.0, 1 - elapsed / 340)
    if flash:
        silhouette = sprite.copy()
        silhouette.fill((184, 19, 43, 255), special_flags=pygame.BLEND_RGBA_MULT)
        silhouette.set_alpha(round(185 * flash))
        surface.blit(silhouette, position)

    center = (position[0] + sprite.get_width() // 2, position[1] + sprite.get_height() * 0.55)
    layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    for index in range(9):
        angle = index * math.tau / 9
        distance = 9 + progress * 23
        point = (
            round(center[0] + math.cos(angle) * distance),
            round(center[1] + math.sin(angle) * distance * 0.6 - progress * 16),
        )
        pygame.draw.circle(layer, (188, 31, 58, round(180 * (1 - progress))), point, 2)
    surface.blit(layer, (0, 0))

    text = f"-{feedback['amount']} HP"
    alpha = round(255 * min(1.0, (1 - progress) * 3))
    label = font.render(text, True, (255, 100, 117))
    outline = font.render(text, True, (31, 4, 13))
    label.set_alpha(alpha)
    outline.set_alpha(alpha)
    rectangle = label.get_rect(midbottom=(
        round(center[0]), round(position[1] - 7 - progress * 25),
    ))
    surface.blit(outline, rectangle.move(1, 2))
    surface.blit(label, rectangle)
