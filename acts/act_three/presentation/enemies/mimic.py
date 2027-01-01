import pygame

from acts.act_three.enemies.mimic.settings import (
    ATTACK_DURATION_MS,
    ATTACK_IMPACT_MS,
    ATTACK_ORDER,
    AWAKEN_DURATION_MS,
    DEATH_DURATION_MS,
    HEAVY_ATTACKS,
    MIMIC_TYPE,
    is_awakening,
)
from acts.act_three.presentation.enemies.directional import (
    DIRECTIONAL_FRAME_COUNT,
    action_frame,
    attack_direction,
    direction_to_position,
    facing_direction,
    hurt_direction,
    idle_frame,
    movement_elapsed,
    world_position,
)
from acts.act_three.presentation.enemies.telegraph_art import sigil_marker
from acts.act_three.presentation.view import _view_position
from game.state import EnemyBehaviorState
from presentation.layout import ACT_THREE_TILE_SIZE


_MOVE_MS = 260
_HURT_MS = 360
_IMPACT_MS = 240


def mimic_sprite(assets, enemy, current_time, visual_seed):
    direction = facing_direction(enemy)
    if enemy.health <= 0:
        elapsed = max(0, current_time - enemy.death_animation_started_at)
        frame = (DIRECTIONAL_FRAME_COUNT - 1 if enemy.death_animation_started_at < 0
                 else action_frame(elapsed, DEATH_DURATION_MS))
        return assets[f"enemy_mimic_death_{hurt_direction(enemy)}_{frame}"]

    if is_awakening(enemy, current_time):
        frame = action_frame(current_time - enemy.mimic_awaken_started_at, AWAKEN_DURATION_MS)
        return assets[f"enemy_mimic_transform_down_{frame}"]

    elapsed = current_time - enemy.hit_animation_started_at
    if enemy.hit_damage > 0 and not enemy.hit_dodged and 0 <= elapsed < _HURT_MS:
        return assets[f"enemy_mimic_hurt_{hurt_direction(enemy)}_{action_frame(elapsed, _HURT_MS)}"]

    elapsed = current_time - enemy.attack_animation_started_at
    if enemy.attack_effect_positions and 0 <= elapsed < ATTACK_DURATION_MS:
        return assets[f"enemy_mimic_attack_{attack_direction(enemy)}_{action_frame(elapsed, ATTACK_DURATION_MS)}"]

    elapsed = movement_elapsed(enemy, current_time, _MOVE_MS)
    if elapsed is not None:
        return assets[f"enemy_mimic_walk_{direction}_{action_frame(elapsed, _MOVE_MS)}"]

    if enemy.behavior_state is EnemyBehaviorState.PREPARING_ATTACK and enemy.attack_targets:
        direction = direction_to_position(enemy, enemy.attack_targets[0])
        frame = 2 if enemy.prepared_attack_mode in HEAVY_ATTACKS else 1
        return assets[f"enemy_mimic_attack_{direction}_{frame}"]

    return assets[f"enemy_mimic_idle_{direction}_{idle_frame(enemy, current_time, visual_seed, 200)}"]


def mimic_world_position(enemy, current_time, tile_size):
    return world_position(enemy, current_time, _MOVE_MS, tile_size)


def draw_mimic_world_effects(context, current_time):
    size = ACT_THREE_TILE_SIZE
    for enemy in context.floor.enemies:
        if enemy.type != MIMIC_TYPE or enemy.health <= 0:
            continue
        cell = enemy.column, enemy.row
        if cell in context.floor.visible_cells and is_awakening(enemy, current_time):
            elapsed = current_time - enemy.mimic_awaken_started_at
            progress = elapsed / AWAKEN_DURATION_MS
            layer = pygame.Surface((size, size), pygame.SRCALPHA)
            for index in range(7):
                drift = round((7 + index % 3 * 3) * progress)
                x = size // 2 + (index - 3) * 6 + (drift if index > 3 else -drift)
                y = round(size * 0.81 - (14 + index % 3 * 3) * progress)
                pygame.draw.circle(layer, (144, 106, 91, round(145 * (1 - progress))), (x, y), 1 + index % 2)
            context.view_surface.blit(layer, _view_position(*cell, context.camera_x, context.camera_y))

        elapsed = current_time - enemy.attack_animation_started_at - ATTACK_IMPACT_MS
        mode = enemy.attack_effect_mode
        if mode not in ATTACK_ORDER or not 0 <= elapsed < _IMPACT_MS:
            continue
        progress = elapsed / _IMPACT_MS
        for target in enemy.attack_effect_positions:
            if target not in context.floor.visible_cells:
                continue
            marker_size = round(size * (0.75 + progress * 0.35))
            marker = sigil_marker(marker_size, MIMIC_TYPE, mode, 8, 0).copy()
            marker.set_alpha(round(255 * (1 - progress)))
            x, y = _view_position(*target, context.camera_x, context.camera_y)
            context.view_surface.blit(marker, marker.get_rect(center=(x + size // 2, y + size // 2)))
