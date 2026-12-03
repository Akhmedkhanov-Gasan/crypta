import math

import pygame

from acts.act_three.presentation.view import _view_position
from presentation.layout import ACT_THREE_TILE_SIZE


_PALETTES = {
    "normal": ((83, 55, 119), (169, 149, 208), (235, 229, 248)),
    "carnage": ((100, 11, 35), (218, 48, 76), (255, 182, 157)),
    "executioner": ((90, 48, 24), (206, 147, 78), (255, 233, 187)),
}
_FEEDBACK_MS = 760


def _ribbon(layer, points, palette, alpha, width):
    shadow, edge, core = palette
    for thickness, color, opacity in (
        (width + 8, shadow, alpha // 5),
        (width + 3, edge, alpha // 3),
        (width, edge, alpha),
        (1, core, alpha),
    ):
        pygame.draw.aalines(layer, (*color, opacity), False, points)
        if thickness > 1:
            pygame.draw.lines(layer, (*color, opacity), False, points, thickness)


def draw_spree_cut(surface, position, progress, seed, style="normal"):
    if not 0 <= progress < 1:
        return
    size = 160
    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    center = pygame.Vector2(size / 2, size / 2)
    palette = _PALETTES[style]
    angle = -0.8 + seed % 4 * 0.52
    forward = pygame.Vector2(math.cos(angle), math.sin(angle))
    normal = pygame.Vector2(-forward.y, forward.x)
    fade = (1 - progress) ** 1.6
    reveal = min(1.0, 0.12 + progress * 5)
    curves = 3 if style == "carnage" else 2 if style == "executioner" else 1

    for curve in range(curves):
        points = []
        for index in range(37):
            t = index / 36 * reveal
            if style == "executioner":
                theta = -math.pi * 0.8 + t * math.pi * 1.6
                along = math.sin(theta) * (34 - progress * 8)
                bend = math.cos(theta) * (16 + progress * 4) * (1 if curve == 0 else -1)
            else:
                along = (t - 0.5) * (77 - curve * 7)
                bend = math.sin(t * math.pi) * (23 + curve * 3) - 13 + curve * 8
            point = center + forward * along + normal * bend
            points.append((round(point.x), round(point.y)))
        _ribbon(layer, points, palette, round(235 * fade), 3 if style == "executioner" else 2)

    for index in range(8 if style == "carnage" else 5):
        theta = seed + index * 2.399
        drift = pygame.Vector2(math.cos(theta), math.sin(theta) * 0.65)
        point = center + drift * (8 + progress * 36)
        pygame.draw.circle(layer, (*palette[0], round(65 * fade)), point, round(4 + progress * 6))
        if progress < 0.65:
            ember = center + drift * (12 + progress * (42 + index % 3 * 7))
            pygame.draw.circle(layer, (*palette[2], round(210 * fade)), ember, 1)
    surface.blit(layer, (round(position[0] + ACT_THREE_TILE_SIZE / 2 - size / 2),
                         round(position[1] + ACT_THREE_TILE_SIZE / 2 - size / 2)))


def draw_spree_feedback(surface, player, current_time, camera_x, camera_y, font):
    active = [
        hit for hit in player.ultimate_strike_feedback
        if 0 <= current_time - hit["started_at"] < _FEEDBACK_MS
    ]
    player.ultimate_strike_feedback[:] = active
    for hit in active:
        elapsed = current_time - hit["started_at"]
        progress = elapsed / _FEEDBACK_MS
        position = _view_position(*hit["position"], camera_x, camera_y)
        if hit["outcome"] == "hit":
            draw_spree_cut(surface, position, progress, hit["index"], hit["style"])
            text = str(hit["damage"]) + ("!" if hit["critical"] else "")
            color = (255, 196, 64) if hit["critical"] else (245, 235, 220)
        else:
            text = "Block" if hit["outcome"] == "block" else "Miss"
            color = (173, 187, 211)
        alpha = round(255 * min(1.0, (1 - progress) * 3))
        label = font.render(text, True, color)
        shadow = font.render(text, True, (18, 10, 12))
        label.set_alpha(alpha)
        shadow.set_alpha(alpha)
        rectangle = label.get_rect(center=(
            position[0] + ACT_THREE_TILE_SIZE // 2,
            position[1] - 7 - round(progress * 17),
        ))
        surface.blit(shadow, rectangle.move(1, 2))
        surface.blit(label, rectangle)
