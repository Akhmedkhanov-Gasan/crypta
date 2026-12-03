import math
import pygame
import resource_store as resources

from acts.act_three.presentation.enemies.directional import world_position
from acts.act_three.presentation.enemies.combat_visibility import register_enemy_overlay
from presentation.layout import ACT_THREE_TILE_SIZE


def load_assets(assets, directory, size):
    root = directory / "bosses" / "the_penitent_blade"
    for action in ("idle", "walk", "attack", "combo_attack", "blink", "death"):
        for direction in ("down", "left", "right", "up"):
            folder = root / action
            if action != "death":
                suffix = "_idle" if action == "combo_attack" else ""
                folder /= f"{action}_{direction}{suffix}"
            files = resources.glob_resources(folder, "*.png")
            if not files:
                continue
            frames = []
            for path in files:
                source = resources.load_image(path).convert_alpha()
                frames.append(pygame.transform.scale(source, (round(source.get_width() * size / 64), round(source.get_height() * size / 64))))
            assets[f"penitent_{action}_{direction}"] = tuple(frames)


def _sequence(assets, action, direction):
    return assets.get(f"penitent_{action}_{direction}", assets.get(f"penitent_{action}_down", ()))


def camera_shake(floor, now):
    strength = 0.0
    for enemy in floor.enemies:
        if enemy.type != "the_penitent_blade" or not enemy.second_phase_announced or enemy.health <= 0:
            continue
        if (enemy.column, enemy.row) not in floor.visible_cells:
            continue
        elapsed = now - enemy.attack_animation_started_at - 400
        if enemy.attack_effect_mode in ("penitent_combo", "penitent_verdict") and 0 <= elapsed < 180:
            strength = max(strength, 3 * (1 - elapsed / 180))
    return round(math.sin(now * .095) * strength), round(math.cos(now * .12) * strength * .65)


def draw_penitent(context, assets, enemy, now):
    size = ACT_THREE_TILE_SIZE
    direction = enemy.penitent_direction
    action, frame = "idle", now // 150
    elapsed = now - enemy.attack_animation_started_at
    moving = enemy.movement_origin is not None and 0 <= now - enemy.movement_animation_started_at < 320
    if enemy.health <= 0:
        action, direction = "death", "down"
        frame = max(0, now - enemy.death_animation_started_at) // 110 if enemy.death_animation_started_at >= 0 else 15
    elif 0 <= now - enemy.penitent_blink_started_at < 480:
        action = "blink"
        direction = "left" if direction == "left" else "right"
        frame = (now - enemy.penitent_blink_started_at) // 30
    elif enemy.attack_animation_started_at > 0 and 0 <= elapsed < 1120:
        action = "combo_attack" if enemy.attack_effect_mode in ("penitent_combo", "penitent_verdict") else "attack"
        frames = _sequence(assets, action, direction)
        frame = elapsed * len(frames) // 1120
    elif moving:
        action, frame = "walk", (now - enemy.movement_animation_started_at) // 40
    frames = _sequence(assets, action, direction)
    if not frames:
        frames = _sequence(assets, "idle", direction)
    if not frames:
        return
    index = frame % len(frames) if action in ("idle", "walk") else min(len(frames) - 1, frame)
    sprite = frames[index]
    x, y = world_position(enemy, now, 320, size)
    x, y = x - context.camera_x, y - context.camera_y
    offset_x = size - sprite.get_width() if direction == "left" else 0
    offset_y = size - sprite.get_height()
    context.view_surface.blit(sprite, (x + offset_x, y + offset_y))
    if enemy.health <= 0:
        return
    if enemy.attack_animation_started_at > 0 and 360 <= elapsed < 760:
        progress = (elapsed - 360) / 400
        effect = pygame.Surface(context.view_surface.get_size(), pygame.SRCALPHA)
        alpha = round(145 * (1 - progress))
        for column, row in enemy.attack_effect_positions:
            cx = round((column + .5) * size - context.camera_x)
            cy = round((row + .5) * size - context.camera_y)
            radius = round(size * (.18 + progress * .24))
            pygame.draw.arc(effect, (205, 201, 175, alpha), (cx - radius, cy - radius // 2, radius * 2, radius), .2, 2.8, 2)
            pygame.draw.line(effect, (240, 230, 202, alpha), (cx - radius // 2, cy + radius // 3), (cx + radius // 2, cy - radius // 3), 1)
        context.view_surface.blit(effect, (0, 0))
    transition = now - enemy.phase_transition_started_at
    if enemy.second_phase_announced and 0 <= transition < 1000:
        aura = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
        radius = round(size * (.3 + transition / 1400))
        pygame.draw.ellipse(aura, (185, 175, 143, round(110 * (1 - transition / 1000))), (size * 1.5 - radius, size * 2 - radius / 3, radius * 2, radius * 2 / 3), 1)
        context.view_surface.blit(aura, (x - size, y - size))
    width = size * 2
    rect = pygame.Rect(x - size // 2, y - 8, width, 4)
    register_enemy_overlay(
        context, enemy, sprite, (x + offset_x, y + offset_y),
        health_rectangle=rect,
        health_color=(163, 138, 91) if enemy.second_phase_announced else (129, 112, 94),
    )
