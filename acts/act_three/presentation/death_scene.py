import math

import pygame

from acts.act_three.awakening.assets import old_man_frames
from acts.act_three.death import (
    APPEAR_FADE_MS, APPEAR_MS, DIALOGUE_MS, END_MS, FAREWELL_MS,
    FALLBACK_LINE, KNEEL_MS, LINES, PLAYER_DEATH_TIME_SCALE, WORLD_COLOR_FADE_MS,
)
from acts.act_three.presentation.dialogue_panel import draw_dialogue_panel
from acts.act_three.presentation.blood.renderer import draw_death_blood
from acts.act_three.presentation.world.player_sprite import _death_sprite
from game.dialogue import dialogue_visible_characters
from presentation.layout import ACT_THREE_TILE_SIZE, ACT_THREE_VIEW_HEIGHT, ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y


def _smooth(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def menu_button_rect(size):
    return pygame.Rect(size[0] // 2 - 170, size[1] // 2 + 76, 340, 48)


def draw_death_scene(screen, game_state, fonts, assets, current_time):
    scene = game_state.act_three.death_scene
    if scene is None or scene["background"] is None:
        return
    elapsed = scene["elapsed"]
    view = pygame.Rect(ACT_THREE_VIEW_X, ACT_THREE_VIEW_Y, ACT_THREE_VIEW_WIDTH, ACT_THREE_VIEW_HEIGHT)
    source = scene["background"]
    screen.blit(source, (0, 0))
    gray = scene["grayscale"].copy()
    gray.set_alpha(round(255 * _smooth(elapsed / WORLD_COLOR_FADE_MS)))
    screen.blit(gray, (0, 0))
    veil = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    darkness = _smooth(elapsed / 4400)
    veil.fill((3, 5, 9, round(90 * darkness)))
    for index in range(24):
        inset = index * 7
        rectangle = view.inflate(-inset * 2, -inset * 2)
        if rectangle.width <= 0 or rectangle.height <= 0:
            break
        pygame.draw.rect(veil, (0, 0, 0, round((1 - index / 24) ** 2 * 125 * darkness)), rectangle, width=7)
    screen.blit(veil, (0, 0))

    position = (view.x + scene["player_position"][0], view.y + scene["player_position"][1])
    identity = game_state.player.subclass or game_state.player.player_class
    sprite_time = game_state.player.death_animation_started_at + elapsed // PLAYER_DEATH_TIME_SCALE
    sprite = _death_sprite(identity, game_state.player, assets, sprite_time).copy()
    corpse_gray = pygame.transform.grayscale(sprite)
    corpse_gray.set_alpha(round(255 * _smooth(elapsed / WORLD_COLOR_FADE_MS)))
    sprite.blit(corpse_gray, (0, 0))
    old_clip = screen.get_clip()
    screen.set_clip(view)
    draw_death_blood(screen, game_state, scene, elapsed)
    screen.blit(sprite, position)
    draw_death_blood(screen, game_state, scene, elapsed, foreground=True)
    center = (position[0] + ACT_THREE_TILE_SIZE // 2, position[1] + ACT_THREE_TILE_SIZE * 3 // 4)
    _draw_last_breath(screen, center, elapsed)
    _draw_old_man(screen, position, elapsed, view, scene)
    screen.set_clip(old_clip)

    if DIALOGUE_MS <= elapsed < FAREWELL_MS:
        text = LINES.get(game_state.player.subclass, FALLBACK_LINE)
        visible = dialogue_visible_characters(game_state.dialogue, max(0, (elapsed - DIALOGUE_MS) // 34))
        draw_dialogue_panel(
            screen, fonts, "old_man", "OLD MAN", text,
            visible_characters=visible, opacity=_smooth((elapsed - DIALOGUE_MS) / 650),
        )
    fade = _smooth((elapsed - FAREWELL_MS) / (END_MS - FAREWELL_MS))
    if fade > 0:
        black = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        black.fill((0, 0, 0, round(255 * fade)))
        screen.blit(black, (0, 0))
    if elapsed >= END_MS:
        opacity = round(255 * _smooth((elapsed - END_MS) / 1000))
        for text, font, y, color in (
            ("THE TOWER REMAINS", fonts["title"], screen.get_height() // 2 - 38, (190, 184, 173)),
            ("Your journey ends here.", fonts["text"], screen.get_height() // 2 + 14, (119, 118, 116)),
            ("RETURN TO MENU  [ENTER]", fonts["text"], menu_button_rect(screen.get_size()).centery, (167, 163, 154)),
        ):
            label = font.render(text, True, color)
            label.set_alpha(opacity)
            screen.blit(label, label.get_rect(center=(screen.get_width() // 2, y)))
    else:
        hint = fonts["text"].render("SPACE / CLICK  CONTINUE     ESC  RETURN TO MENU", True, (174, 169, 160))
        screen.blit(hint, hint.get_rect(midbottom=(screen.get_width() // 2, screen.get_height() - 14)))


def _draw_last_breath(screen, center, elapsed):
    layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    progress = min(1, elapsed / 2800)
    if progress < 1:
        radius = round(12 + 155 * (1 - (1 - progress) ** 3))
        pygame.draw.ellipse(layer, (210, 218, 220, round(120 * (1 - progress) ** 2)), (center[0] - radius, center[1] - radius // 2, radius * 2, radius), width=2)
    for index in range(24):
        progress = (elapsed - index * 55) / 4000
        if not 0 < progress < 1:
            continue
        angle = index * 2.399
        distance = 7 + progress * (20 + index % 5 * 8)
        point = (round(center[0] + math.cos(angle) * distance), round(center[1] - progress * 74 + math.sin(angle) * 9))
        pygame.draw.circle(layer, (209, 214, 210, round(155 * math.sin(math.pi * progress) * (1 - progress))), point, 1 if index % 4 else 2)
    screen.blit(layer, (0, 0))


def _draw_old_man(screen, player_position, elapsed, view, scene):
    if elapsed < APPEAR_MS:
        return
    tile = ACT_THREE_TILE_SIZE
    side = -1 if player_position[0] + tile * 2 > view.right else 1
    position = (player_position[0] + side * tile * 0.9, player_position[1])
    if scene["old_man_position"] is not None:
        x, y = scene["old_man_position"]
        position = (view.x + x * tile - scene["camera"][0], view.y + y * tile - scene["camera"][1])
        side = -1 if position[0] < player_position[0] else 1
    position = (max(view.left, min(view.right - tile, round(position[0]))), max(view.top, min(view.bottom - tile, round(position[1]))))
    appearance = _smooth((elapsed - APPEAR_MS) / APPEAR_FADE_MS)
    kneel = _smooth((elapsed - KNEEL_MS) / 1500)
    frame = ((elapsed - APPEAR_MS) // 180) % 8
    layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    for index in range(12):
        progress = ((elapsed - APPEAR_MS) / 3600 + index * 0.173) % 1
        drift = math.sin((elapsed - APPEAR_MS) / 1500 + index)
        x = round(position[0] + tile / 2 + math.sin(index * 2.4) * 18 + drift * 2)
        y = round(position[1] + tile * 0.65 + math.cos(index * 1.7) * tile * 0.24 + drift * 2)
        alpha = round(65 * math.sin(math.pi * progress) * appearance * (1 - kneel * 0.8))
        pygame.draw.circle(layer, (185, 190, 182, alpha), (x, y), 1)
    screen.blit(layer, (0, 0))
    for animation, weight in (("idle_left", 1 - kneel), ("kneeling_left", kneel)):
        if weight <= 0:
            continue
        sprite = old_man_frames(animation)[frame].copy()
        if side < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        sprite.set_alpha(round(255 * appearance * weight))
        screen.blit(sprite, position)
