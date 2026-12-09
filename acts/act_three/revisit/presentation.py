import math
from functools import lru_cache

import pygame
import resource_store as resources

from acts.act_three.revisit.pedestal import pedestal_at
from presentation.layout import ACT_THREE_TILE_SIZE, ASSET_ROOT


def load_revisit_assets():
    root = ASSET_ROOT / "act_3" / "npcs" / "rune_master" / "act_02"
    def load(path, maximum):
        image = resources.load_image(path).convert_alpha()
        return pygame.transform.smoothscale(image, image.get_rect().fit(pygame.Rect(0, 0, *maximum)).size)
    return {"revisit_pedestal_idle": load(root / "rune_pedestal/inactive.png", (72, 108)),
            "revisit_pedestal_active": tuple(load(root / f"rune_pedestal/idle_active_{index:02d}.png", (72, 108)) for index in range(1, 9)),
            "revisit_wall_runes": tuple(load(root / f"rune_{name}.png", (48, 58)) for name in ("trident", "eye", "spiral"))}


@lru_cache(maxsize=1)
def _glow():
    image = pygame.Surface((96, 96), pygame.SRCALPHA)
    for radius in range(47, 0, -1):
        pygame.draw.circle(image, (103, 49, 145, round(90 * (1 - radius / 48) ** 2)), (48, 48), radius)
    return image


def _point(context, cell):
    size = ACT_THREE_TILE_SIZE
    return cell[0] * size - context.camera_x + size / 2, cell[1] * size - context.camera_y + size / 2


def _visible(context, cell):
    return cell in context.floor.visible_cells or (cell[0], cell[1] + 1) in context.floor.visible_cells


def draw_world(context, assets, now):
    pedestal = pedestal_at(context.floor)
    if pedestal is None:
        return
    for index, cell in enumerate(pedestal["runes"]):
        if not _visible(context, cell):
            continue
        image = assets["revisit_wall_runes"][index].copy()
        if index in pedestal["activated"]:
            elapsed = now - pedestal["activation_times"].get(index, -10000)
            fade = max(0, min(1, elapsed / 650))
            tint = tuple(round(255 + (channel - 255) * fade) for channel in (65, 58, 70))
            image.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
        x, y = _point(context, cell)
        context.view_surface.blit(image, image.get_rect(center=(round(x), round(y))))
    cell = pedestal["position"]
    if not _visible(context, cell):
        return
    active = len(pedestal["activated"]) == 3 and not pedestal["claimed"]
    sprite = assets["revisit_pedestal_active"][(now // 150) % 8] if active else assets["revisit_pedestal_idle"]
    x, y = _point(context, cell)
    context.view_surface.blit(sprite, sprite.get_rect(midbottom=(round(x), round(y + ACT_THREE_TILE_SIZE / 2))))


def draw_effects(context, now):
    from acts.act_three.revisit.treasury_effects import draw_seal

    draw_seal(context, now)
    pedestal = pedestal_at(context.floor)
    if pedestal is None or pedestal["claimed"]:
        return
    for index, cell in enumerate(pedestal["runes"]):
        if not _visible(context, cell):
            continue
        x, y = _point(context, cell)
        activated = index in pedestal["activated"]
        burst = now - pedestal["activation_times"].get(index, -10000)
        pulse = max(0, 1 - burst / 650) if activated else .45 + .15 * math.sin(now / 650 + index)
        glow = _glow().copy()
        glow.set_alpha(round(255 * pulse))
        context.view_surface.blit(glow, (round(x - 48), round(y - 48)))
        if activated and 0 <= burst < 1100:
            layer = pygame.Surface((144, 144), pygame.SRCALPHA)
            phase = burst / 1100
            for mote in range(18):
                angle = mote * 2.399
                radius = 12 + phase * (20 + mote % 4 * 5)
                point = (round(72 + math.cos(angle) * radius), round(72 + math.sin(angle) * radius * .6 - phase * 12))
                pygame.draw.circle(layer, (173, 119, 204, round(190 * (1 - phase))), point, 1 + mote % 2)
            context.view_surface.blit(layer, (round(x - 72), round(y - 72)))
    if not _visible(context, pedestal["position"]):
        return
    x, y = _point(context, pedestal["position"])
    strength = len(pedestal["activated"]) / 3
    if strength == 0:
        return
    glow = pygame.transform.smoothscale(_glow(), (108, 42))
    glow.set_alpha(round(150 * strength))
    context.view_surface.blit(glow, (round(x - 54), round(y + 12)))
    layer = pygame.Surface((120, 144), pygame.SRCALPHA)
    for mote in range(14):
        phase = (now / 2100 + mote / 14) % 1
        mx = 60 + math.sin(mote * 2.4 + phase * 3) * (10 + mote % 4 * 4)
        my = 120 - phase * 78
        alpha = round(155 * strength * math.sin(phase * math.pi))
        pygame.draw.circle(layer, (150, 99, 182, alpha), (round(mx), round(my)), 1)
    context.view_surface.blit(layer, (round(x - 60), round(y - 90)))
