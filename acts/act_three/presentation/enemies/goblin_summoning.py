from functools import lru_cache
import math

import pygame

from game.state import EnemyBehaviorState


GOBLIN_EMERGENCE_MS = 800
GOBLIN_RELEASE_MS = 650
_ASH = (91, 76, 68)
_EMBER = (172, 117, 94)


@lru_cache(maxsize=3)
def _smoke_sprite(color):
    sprite = pygame.Surface((64, 64), pygame.SRCALPHA)
    for radius in range(31, 0, -1):
        opacity = round(100 * (1 - radius / 32) ** 1.8)
        pygame.draw.circle(sprite, (*color, opacity), (32, 32), radius)
    return sprite


def _smoke(surface, center, radius, opacity, color):
    diameter = max(2, round(radius * 2))
    puff = pygame.transform.smoothscale(_smoke_sprite(color), (diameter, diameter))
    puff.set_alpha(max(0, min(255, round(opacity))))
    surface.blit(puff, puff.get_rect(center=(round(center[0]), round(center[1]))))


def emerging_goblin_sprite(sprite, enemy, current_time):
    elapsed = current_time - enemy.summon_spawn_animation_started_at
    if enemy.health <= 0 or enemy.summon_spawn_animation_started_at < 0 or not 0 <= elapsed < GOBLIN_EMERGENCE_MS:
        return sprite
    progress = elapsed / GOBLIN_EMERGENCE_MS
    eased = 1 - (1 - progress) ** 3
    width, height = sprite.get_size()
    revealed = pygame.transform.smoothscale(sprite, (
        max(1, round(width * (0.88 + eased * 0.12))),
        max(1, round(height * (0.65 + eased * 0.35))),
    ))
    revealed.set_alpha(round(60 + eased * 195))
    result = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
    result.blit(revealed, revealed.get_rect(midbottom=(width // 2, height)))
    return result


def draw_goblin_summoning(surface, enemy, position, current_time, tile_size, font, *, foreground=False):
    if enemy.type != "goblin" or enemy.health <= 0:
        return
    casting = (
        enemy.behavior_state is EnemyBehaviorState.PREPARING_SUMMON
        and enemy.stun_turns <= 0 and not enemy.possessed_by_summoner
        and enemy.summon_animation_started_at >= 0
    )
    spawn_elapsed = current_time - enemy.summon_spawn_animation_started_at
    emerging = enemy.summon_spawn_animation_started_at >= 0 and 0 <= spawn_elapsed < GOBLIN_EMERGENCE_MS
    release_elapsed = current_time - enemy.summon_animation_started_at
    releasing = (
        not casting and enemy.summon_windup_turns_remaining == 0
        and enemy.summon_animation_started_at >= 0 and 0 <= release_elapsed < GOBLIN_RELEASE_MS
    )
    if not (casting or emerging or releasing):
        return
    size = tile_size * 3
    overlay = pygame.Surface((size, size), pygame.SRCALPHA)
    center = pygame.Vector2(size / 2, size / 2 + tile_size * 0.26)
    elapsed = current_time - enemy.summon_animation_started_at if casting else spawn_elapsed if emerging else release_elapsed
    seconds = max(0, elapsed) / 1000
    fade = min(1, max(0, elapsed) / 180) if casting else (1 - max(0, elapsed) / (GOBLIN_EMERGENCE_MS if emerging else GOBLIN_RELEASE_MS)) ** 1.2
    radius = tile_size * (0.41 if casting else 0.26 + min(1, seconds) * 0.43)
    if not foreground:
        _smoke(overlay, center, radius * 1.3, 190 * fade, (14, 12, 16))
        ring = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        bounds = pygame.Rect(0, 0, round(radius * 4), round(radius * 1.7))
        bounds.center = (round(center.x * 2), round(center.y * 2))
        completed = 4 - min(4, enemy.summon_windup_turns_remaining)
        for index in range(4):
            angle = index * math.pi / 2 + seconds * 0.16
            opacity = (170 if index < completed else 60) * fade
            pygame.draw.arc(ring, (*_EMBER, round(opacity)), bounds, angle, angle + 1.08, 3)
        overlay.blit(pygame.transform.smoothscale(ring, (size, size)), (0, 0))

    seed = sum((index + 1) * ord(character) for index, character in enumerate(enemy.name))
    for index in range(12):
        angle = seed * 0.13 + index * 2.399 + seconds * (0.7 if casting else 0.35)
        front = math.sin(angle) > 0
        if front != foreground:
            continue
        phase = (seconds * 0.55 + index * 0.137) % 1
        distance = radius * (0.65 + phase * 0.4)
        point = center + pygame.Vector2(math.cos(angle) * distance, math.sin(angle) * distance * 0.34)
        point.y -= phase * tile_size * (0.55 if casting else 0.33)
        strength = math.sin(phase * math.pi) * fade
        _smoke(overlay, point, tile_size * (0.1 + phase * 0.11), 155 * strength, _ASH)
        if index % 3 == 0:
            pygame.draw.circle(overlay, (*_EMBER, round(150 * strength)), (round(point.x), round(point.y)), 1)
    surface.blit(overlay, (
        round(position[0] + tile_size / 2 - size / 2),
        round(position[1] + tile_size / 2 - size / 2),
    ))
    if foreground and casting:
        label = font.render(f"Summoning {enemy.summon_windup_turns_remaining}", True, (190, 170, 143))
        bounds = label.get_rect(midbottom=(round(position[0] + tile_size / 2), round(position[1] - 3)))
        backing = pygame.Surface(bounds.inflate(10, 5).size, pygame.SRCALPHA)
        pygame.draw.rect(backing, (9, 9, 12, 220), backing.get_rect(), border_radius=4)
        surface.blit(backing, (bounds.x - 5, bounds.y - 2))
        surface.blit(label, bounds)
