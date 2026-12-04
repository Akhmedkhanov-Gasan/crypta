import math
from collections import OrderedDict, deque
from functools import lru_cache

import pygame

from presentation.layout import ACT_THREE_TILE_SIZE


_PROFILES = OrderedDict()
_LAYERS = {}
_TRAIL = deque(maxlen=5)
_OWNER = None
_LAST_SAMPLE = -1
PROFILE_LIMIT = 112
ANIMATION_MS = 50


def _profile(sprite, attached):
    key = id(sprite), attached
    if key in _PROFILES:
        _PROFILES.move_to_end(key)
        return _PROFILES[key]
    width = sprite.get_width()
    height = min(sprite.get_height(), round(ACT_THREE_TILE_SIZE * 1.16)) if attached else sprite.get_height()
    source = pygame.Surface((width, height), pygame.SRCALPHA)
    source.blit(sprite, (0, 0))
    mask = pygame.mask.from_surface(source, 28)
    body = pygame.Surface(source.get_size(), pygame.SRCALPHA)
    mask.to_surface(body, setcolor=(13, 6, 22, 180), unsetcolor=(0, 0, 0, 0))
    bounds = body.get_bounding_rect()
    contour = mask.connected_component().outline(2)
    anchors = [point for point in contour
               if bounds.top + bounds.height * .36 <= point[1] <= bounds.bottom - 2]
    anchors = anchors[::max(1, len(anchors) // 20)][:20]
    ember_anchor = None
    hottest = 55
    for py in range(bounds.top, min(height, round(bounds.top + bounds.height * .62))):
        for px in range(max(0, round(bounds.centerx - bounds.width * .18)),
                        min(width, round(bounds.centerx + bounds.width * .18))):
            red, green, blue, alpha = source.get_at((px, py))
            score = red - green * .9 - blue * .4
            if alpha > 150 and red > 100 and green < red * .55 and blue < red * .75 and score > hottest:
                hottest = score
                ember_anchor = px, py
    pad = round(ACT_THREE_TILE_SIZE * .38)
    outer = pygame.transform.smoothscale(body, (round(width * 1.24), round(height * 1.10)))
    inner = pygame.transform.smoothscale(body, (round(width * 1.11), round(height * 1.04)))
    outer.set_alpha(120)
    inner.set_alpha(185)
    projection = pygame.transform.smoothscale(body, (round(width * 1.24), max(2, round(height * .18))))
    projection.set_alpha(140)
    result = {
        "source": sprite, "body": body, "outer": outer, "inner": inner,
        "projection": projection, "bounds": bounds, "anchors": anchors, "pad": pad,
        "size": (width + pad * 2, height + pad * 2), "key": key,
        "ember_anchor": ember_anchor,
    }
    _PROFILES[key] = result
    if len(_PROFILES) > PROFILE_LIMIT:
        _PROFILES.popitem(last=False)
    return result


def _layer(profile, now, attached, enraged):
    key = attached, profile["size"]
    state = _LAYERS.get(key)
    if state is None:
        state = {"surface": pygame.Surface(profile["size"], pygame.SRCALPHA), "token": None}
        _LAYERS[key] = state
    token = profile["key"], now // ANIMATION_MS, enraged
    if state["token"] == token:
        return state["surface"]
    layer = state["surface"]
    layer.fill((0, 0, 0, 0))
    pad = profile["pad"]
    body = profile["body"]
    bounds = profile["bounds"]
    phase = now // ANIMATION_MS * ANIMATION_MS / 620
    x = pad + body.get_width() / 2
    y = pad + body.get_height() / 2
    for image, sway in ((profile["outer"], 1.8), (profile["inner"], .8)):
        center = (round(x + math.sin(phase) * sway), round(y + 1 + math.cos(phase * .7)))
        layer.blit(image, image.get_rect(center=center))
    if not attached:
        image = profile["projection"]
        layer.blit(image, image.get_rect(midtop=(round(pad + bounds.centerx), round(pad + bounds.bottom - 3))))
    for index, anchor in enumerate(profile["anchors"]):
        t = ((now // ANIMATION_MS) * ANIMATION_MS / (1500 + index * 37) + index * .618) % 1
        side = -1 if anchor[0] < bounds.centerx else 1
        rise = math.sin(t * math.pi)
        reach = (4 + (5 if enraged else 2) * rise) * side
        ax, ay = anchor[0] + pad, anchor[1] + pad
        tip_x = ax + reach + math.sin(phase + index) * 1.6
        tip_y = ay + 5 + t * 9
        alpha = round(95 + rise * 60)
        pygame.draw.polygon(layer, (22, 10, 32, alpha),
                            ((ax, ay - 2), (ax + side * 3, ay + 2),
                             (tip_x + side * 2, tip_y - 2), (tip_x, tip_y + 4),
                             (tip_x - side * 3, tip_y), (ax - side * 2, ay + 3)))
        if index % 4 == 0:
            ember_alpha = round(math.sin(t * math.pi) ** 3 * (155 if enraged else 100))
            color = (163, 58, 87, ember_alpha)
            pygame.draw.circle(layer, color, (round(tip_x), round(tip_y - 2)), 1)
    state["token"] = token
    return layer


def draw_aura(context, encounter, sprite, now, position, attached=False):
    global _OWNER, _LAST_SAMPLE
    profile = _profile(sprite, attached)
    world = position[0] + context.camera_x, position[1] + context.camera_y
    if _OWNER is not encounter or now < _LAST_SAMPLE or now - _LAST_SAMPLE > 300 or attached:
        _TRAIL.clear()
        _OWNER = encounter
        _LAST_SAMPLE = now
    if not attached and now - _LAST_SAMPLE >= 65:
        if _TRAIL and math.hypot(world[0] - _TRAIL[-1][1][0], world[1] - _TRAIL[-1][1][1]) > ACT_THREE_TILE_SIZE * 2:
            _TRAIL.clear()
        if not _TRAIL or math.hypot(world[0] - _TRAIL[-1][1][0], world[1] - _TRAIL[-1][1][1]) > 1:
            _TRAIL.append((now, world))
        _LAST_SAMPLE = now
    body = profile["body"]
    for stamped, origin in _TRAIL:
        age = now - stamped
        distance = math.hypot(world[0] - origin[0], world[1] - origin[1])
        if 0 <= age < 260 and distance > 2:
            body.set_alpha(round(90 * (1 - age / 260)))
            context.view_surface.blit(body, (round(origin[0] - context.camera_x), round(origin[1] - context.camera_y)))
    body.set_alpha(255)
    enraged = "resist" in encounter["completed"] or encounter["enemy"].prepared_attack_mode is not None
    image = _layer(profile, now, attached, enraged)
    context.view_surface.blit(image, (round(position[0] - profile["pad"]), round(position[1] - profile["pad"])))


@lru_cache(maxsize=8)
def _ember(level):
    image = pygame.Surface((18, 18), pygame.SRCALPHA)
    for radius in range(9, 0, -1):
        alpha = round((1 - radius / 9) ** 2 * (level + 1) * 13)
        pygame.draw.circle(image, (183, 36, 65, alpha), (9, 9), radius)
    return image


def draw_aura_front(context, encounter, sprite, now, position, attached=False):
    anchor = _profile(sprite, attached)["ember_anchor"]
    if anchor is None:
        return
    enraged = "resist" in encounter["completed"] or encounter["enemy"].prepared_attack_mode is not None
    pulse = .5 + .5 * math.sin((now // ANIMATION_MS) * ANIMATION_MS / (190 if enraged else 430))
    level = round(2 + pulse * 5) if enraged else round(pulse * 3)
    image = _ember(level)
    context.view_surface.blit(image, (round(position[0] + anchor[0] - 9), round(position[1] + anchor[1] - 9)))
