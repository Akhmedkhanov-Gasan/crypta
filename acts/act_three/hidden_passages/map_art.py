from functools import lru_cache

import pygame
import resource_store as resources

from presentation.figma_ui import draw_figma_text, figma_rect
from acts.act_three.rune_master.effects import illuminated_art


@lru_cache(maxsize=96)
def _image(path, size):
    return pygame.transform.smoothscale(resources.load_image(path).convert_alpha(), size)


def draw_art(surface, spec, rectangle=None, opacity=1.0, highlight=0):
    if spec is None:
        return
    rectangle = figma_rect(spec["rect"]) if rectangle is None else rectangle
    image = _image(spec["asset_path"], rectangle.size)
    if highlight > 0:
        image = illuminated_art(image, highlight)
    alpha = max(0.0, min(1.0, spec.get("opacity", 1) * opacity))
    if alpha < 1:
        image = image.copy()
        image.set_alpha(round(255 * alpha))
    surface.blit(image, rectangle)


@lru_cache(maxsize=48)
def _shadow(path, size):
    image = _image(path, size).copy()
    image.fill((0, 0, 0, 75), special_flags=pygame.BLEND_RGBA_MULT)
    return image


def draw_shadow(surface, spec, rectangle, offset):
    surface.blit(_shadow(spec["asset_path"], rectangle.size), rectangle.move(0, offset))


def draw_text(surface, spec, value=None):
    if spec is not None:
        draw_figma_text(surface, spec, text_override=value, wrap=True)


@lru_cache(maxsize=6)
def window_buffer(size, name="window"):
    return pygame.Surface(size, pygame.SRCALPHA)
