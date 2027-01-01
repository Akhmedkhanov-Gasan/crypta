from math import pi, sin

import pygame


def _confessor_mist(layer, time):
    width, height = layer.get_size()
    step = max(4, height // 2)
    for ribbon in range(3):
        phase = time * (0.85 + 0.18 * ribbon) + 2.1 * ribbon
        points = [
            (
                x,
                round(height * (0.3 + 0.18 * ribbon + 0.13 * sin(x / (height * 3) - phase))),
            )
            for x in range(0, width + step, step)
        ]
        pulse = 0.5 + 0.5 * sin(phase)
        pygame.draw.lines(layer, (138, 80, 196, round(24 + 26 * pulse)), False, points, max(1, height // 4))
        pygame.draw.aalines(layer, (201, 154, 243, round(28 + 32 * pulse)), False, points)


def _warden_embers(layer, time):
    width, height = layer.get_size()
    for index in range(24):
        progress = (time * (0.38 + 0.06 * (index % 4)) + index * 0.618) % 1.0
        x = round(((index * 0.381966 + time * 0.025) % 1.0) * (width - 1))
        y = round((height - 1) * (0.88 - 0.72 * progress))
        strength = sin(pi * progress)
        radius = max(1, height // (6 if index % 4 == 0 else 12))
        pygame.draw.circle(layer, (242, 103, 26, round(48 * strength)), (x, y), radius * 2)
        pygame.draw.circle(layer, (255, 198, 93, round(175 * strength)), (x, y), radius)


def _penitent_glints(layer, time):
    width, height = layer.get_size()
    stride = height * 9
    for index, origin in enumerate(range(-stride, width, stride)):
        phase = (time * 0.75 + index * 0.23) % 1.0
        x = origin + round(phase * stride)
        strength = sin(pi * phase) ** 3
        lean = height * 2
        band = max(1, height // 2)
        pygame.draw.polygon(layer, (168, 125, 131, round(65 * strength)), (
            (x, height - 1), (x + band, height - 1), (x + lean + band, 0), (x + lean, 0),
        ))
        pygame.draw.aaline(layer, (223, 192, 191, round(125 * strength)), (x + band, height - 1), (x + lean + band, 0))


_STYLES = {
    "confessor": ((144, 70, 225), (29, 9, 44), _confessor_mist),
    "lantern_warden": ((255, 151, 56), (46, 17, 5), _warden_embers),
    "the_penitent_blade": ((211, 67, 83), (33, 7, 13), _penitent_glints),
}


def draw_animated_boss_fill(screen, assets, boss_type, rectangle, filled_width, current_time):
    source = assets["hud_boss_hp_fill"]
    visible_area = pygame.Rect(0, 0, filled_width, rectangle.height)
    style = _STYLES.get(boss_type)
    if style is None:
        screen.blit(source, rectangle.topleft, visible_area)
        return

    tint, shadows, animate = style
    key = (source, boss_type)
    cached = assets.get("hud_boss_fill_effect")
    if cached is None or cached[0] != key:
        base = pygame.transform.grayscale(source)
        base.fill(tint, special_flags=pygame.BLEND_RGB_MULT)
        base.fill(shadows, special_flags=pygame.BLEND_RGB_ADD)
        mask = source.copy()
        mask.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_MAX)
        layer = pygame.Surface(source.get_size(), pygame.SRCALPHA)
        cached = (key, base, mask, layer)
        assets["hud_boss_fill_effect"] = cached

    _, base, mask, layer = cached
    layer.fill((0, 0, 0, 0))
    animate(layer, current_time / 1000)
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(base, rectangle.topleft, visible_area)
    screen.blit(layer, rectangle.topleft, visible_area)
