from dataclasses import dataclass

import pygame

from acts.act_three.presentation.primitives import _draw_health_bar_in_rect
from acts.act_three.secrets.visibility import hidden_room_bounds
from logic import get_enemy_occupied_positions
from presentation.layout import ACT_THREE_TILE_SIZE
from settings import HEALTH_BAR_COLOR


@dataclass(frozen=True, slots=True)
class EnemyOverlay:
    enemy: object
    sprite: pygame.Surface
    position: tuple[int, int]
    health_rectangle: pygame.Rect
    health_color: tuple[int, int, int]


def register_enemy_overlay(context, enemy, sprite, position, *, health_rectangle=None, health_color=HEALTH_BAR_COLOR):
    if enemy.health <= 0:
        return
    position = round(position[0]), round(position[1])
    if health_rectangle is None:
        health_rectangle = pygame.Rect(position[0] + 7, position[1] + 56, ACT_THREE_TILE_SIZE - 14, 5)
    context.enemy_overlays.append(EnemyOverlay(enemy, sprite, position, health_rectangle.copy(), health_color))


def _known_enemy(context, overlay, hidden_rooms):
    visible = get_enemy_occupied_positions(overlay.enemy) & context.floor.visible_cells
    return any(
        not any(left <= column < right and top <= row < bottom for left, top, right, bottom in hidden_rooms)
        for column, row in visible
    )


def draw_enemy_silhouettes(context, foreground, current_time):
    if foreground is None or not context.enemy_overlays:
        return
    occlusion = pygame.mask.from_surface(foreground, 96)
    hidden_rooms = tuple(hidden_room_bounds(context.floor))
    for overlay in context.enemy_overlays:
        enemy = overlay.enemy
        if enemy.possessed_by_summoner or not _known_enemy(context, overlay, hidden_rooms):
            continue
        recently_hit = enemy.hit_animation_started_at >= 0 and 0 <= current_time - enemy.hit_animation_started_at < 1600
        if not (enemy.is_aggro or enemy.attack_targets or recently_hit):
            continue
        rectangle = overlay.sprite.get_rect(topleft=overlay.position)
        if not rectangle.colliderect(context.view_surface.get_rect()):
            continue
        body = pygame.mask.from_surface(overlay.sprite, 64)
        covered = body.overlap_mask(occlusion, (-rectangle.x, -rectangle.y))
        if covered.count() < max(8, body.count() * 0.025):
            continue
        silhouette = pygame.Surface(overlay.sprite.get_size(), pygame.SRCALPHA)
        body.to_surface(silhouette, setcolor=(139, 125, 117, 94), unsetcolor=(0, 0, 0, 0))
        outline = body.outline()
        if len(outline) > 2:
            pygame.draw.lines(silhouette, (192, 172, 153, 155), True, outline, 1)
        coverage = pygame.Surface(silhouette.get_size(), pygame.SRCALPHA)
        covered.to_surface(coverage, setcolor=(255, 255, 255, 255), unsetcolor=(255, 255, 255, 0))
        silhouette.blit(coverage, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        context.view_surface.blit(silhouette, rectangle)


def draw_enemy_health_overlays(context):
    from acts.act_three.presentation.hud.boss_health import active_lantern_warden

    hidden_rooms = tuple(hidden_room_bounds(context.floor))
    lantern_warden = active_lantern_warden(context.floor)
    occupied = []
    view = context.view_surface.get_rect().inflate(-4, -4)
    for overlay in sorted(context.enemy_overlays, key=lambda item: item.health_rectangle.y):
        enemy = overlay.enemy
        if (
            enemy.health <= 0
            or enemy is lantern_warden
            or enemy.type in ("confessor", "the_penitent_blade")
            or not _known_enemy(context, overlay, hidden_rooms)
        ):
            continue
        rectangle = overlay.health_rectangle.copy()
        if enemy.armor > 0:
            rectangle.y -= 7
            rectangle.height += 7
        if not rectangle.colliderect(context.view_surface.get_rect()):
            continue
        rectangle.clamp_ip(view)
        candidates = [rectangle]
        for other in occupied:
            for top in (other.top - rectangle.height - 4, other.bottom + 4):
                candidate = rectangle.copy()
                candidate.top = top
                if view.contains(candidate):
                    candidates.append(candidate)
        available = [
            candidate for candidate in candidates
            if not any(candidate.inflate(4, 4).colliderect(other) for other in occupied)
        ]
        if available:
            rectangle = min(available, key=lambda candidate: abs(candidate.y - rectangle.y))
        occupied.append(rectangle)
        pygame.draw.rect(context.view_surface, (8, 9, 12), rectangle.inflate(4, 4), border_radius=2)
        health_rectangle = rectangle.copy()
        health_rectangle.height = overlay.health_rectangle.height
        health_rectangle.bottom = rectangle.bottom
        _draw_health_bar_in_rect(context.view_surface, health_rectangle, enemy.health, enemy.max_health, overlay.health_color)
        if enemy.armor > 0:
            from acts.act_three.presentation.enemies.armored import draw_armor_bar

            armor_rectangle = pygame.Rect(rectangle.x, rectangle.y, rectangle.width, 5)
            draw_armor_bar(context.view_surface, armor_rectangle, enemy)
