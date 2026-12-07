import math

import pygame

from acts.act_three.cartography.terrain import get_terrain
from acts.act_three.hidden_passages.map_art import draw_art, draw_shadow, draw_text, window_buffer
from acts.act_three.hidden_passages.map_geometry import back_rectangle, list_geometry, plan_geometry, point_rectangles, row_layout, scrollbar
from acts.act_three.hidden_passages.map_layout import get_layout, row_templates
from acts.act_three.hidden_passages.map_motion import advance, transition
from acts.act_three.hidden_passages.map_navigation import ROMAN, can_travel, current_location, entries, initialize, selected_destination
from acts.act_three.rune_master.effects import draw_card_mist
from presentation.figma_ui import figma_rect


def _empty_state(surface, layout, available):
    spec = layout["map"]
    markers = spec["markers"]
    if available:
        draw_art(surface, markers["passage_sigil"])
        title, message = "UNCHARTED", "You know the passage, but have not explored this place yet."
    else:
        title, message = "NO PASSAGES", "Open a marked passage to add it to your routes."
    draw_text(surface, spec["state_title"], title)
    draw_text(surface, spec["state_text"], message)


def _draw_plan(surface, game_state, layout, images, now, scale, selection):
    selected = selected_destination(game_state, selection)
    geometry = plan_geometry(game_state, layout, selection)
    if geometry is None:
        _empty_state(surface, layout, bool(selected and selected["available"]))
        return
    floor, viewport, cell, origin = geometry
    previous = surface.get_clip()
    surface.set_clip(previous.clip(viewport))
    try:
        terrain = get_terrain(floor, now)
        surface.blit(terrain.surface(floor, cell, images["floor"]), origin)
        for item, rectangle in point_rectangles(game_state, layout, selection):
            highlighted = item["id"] == selection or game_state.act_three.passage_hover == "point:" + item["id"]
            if highlighted:
                glow = pygame.Surface(rectangle.inflate(round(12 * scale), round(12 * scale)).size, pygame.SRCALPHA)
                pygame.draw.ellipse(glow, (181, 167, 131, 24), glow.get_rect())
                surface.blit(glow, glow.get_rect(center=rectangle.center))
            icon = "passage_sigil" if item["available"] else "locked_marker"
            draw_art(surface, layout["map"]["markers"][icon], rectangle,
                     opacity=.85 + .15 * math.sin(now / 680), highlight=.12 if highlighted else 0)
        if floor is game_state.floor:
            hero = (round(origin[0] + (floor.player_column + .5) * cell), round(origin[1] + (floor.player_row + .5) * cell))
            radius = max(2, round(3 * scale))
            pygame.draw.circle(surface, (49, 35, 26), hero, radius + max(1, round(scale)))
            pygame.draw.circle(surface, (227, 205, 151), hero, radius)
    finally:
        surface.set_clip(previous)


def _raised(spec, lift):
    return {**spec, "rect": {**spec["rect"], "y": spec["rect"]["y"] - lift}}


def _draw_rows(surface, game_state, layout, items, focus, scroll, scale, animated):
    state = game_state.act_three
    nav = state.passage_navigation
    styles = layout["location_rows"]["states"]
    _, bounds, _ = list_geometry(layout)
    previous = surface.get_clip()
    surface.set_clip(previous.clip(bounds))
    try:
        for index, item in enumerate(items):
            template = row_layout(layout, index, scroll * scale)
            if not figma_rect(template["rect"]).inflate(0, round(16 * scale)).colliderect(bounds):
                continue
            selected = item["id"] == focus
            lift = nav.get("motion", {}).get(item["id"], 0) if animated else 3 if selected else 0
            lift = round(lift * scale)
            style = "disabled" if not item["available"] else "selected" if selected else "normal"
            rectangle = figma_rect(template["background"]["rect"]).move(0, -lift)
            if lift > 0:
                draw_shadow(surface, styles[style], rectangle, max(1, round(3 * scale) + lift))
            highlighted = selected or state.passage_hover == item["id"]
            draw_art(surface, styles[style], rectangle, highlight=.11 if highlighted else 0)
            for name, value in (("act_number", item["eyebrow"]), ("name", item["name"]), ("status", item["status"])):
                spec = _raised(template[name], lift)
                if item.get("services"):
                    if name == "name":
                        spec = {**spec, "rect": {**spec["rect"], "height": 30 * scale},
                                "font": {**spec["font"], "size": 12 * scale},
                                "line_height": {"unit": "PIXELS", "value": 14 * scale}}
                        value = item["floor_name"] + "\n" + " / ".join(item["services"])
                    elif name == "status":
                        spec = _raised(spec, -14 * scale)
                draw_text(surface, spec, value)
    finally:
        surface.set_clip(previous)
    track, thumb = scrollbar(layout, len(items), scroll * scale)
    if track is not None:
        pygame.draw.rect(surface, (46, 39, 32), track, border_radius=max(1, track.width // 2))
        pygame.draw.rect(surface, (150, 131, 107), thumb, border_radius=max(1, thumb.width // 2))


def _draw_content(surface, game_state, layout, images, now, scale, items, focus, scroll, selection, animated):
    _draw_rows(surface, game_state, layout, items, focus, scroll, scale, animated)
    selected = selected_destination(game_state, selection)
    if selected is not None:
        title = selected["floor_name"] + " / " + selected["name"]
        draw_text(surface, layout["map"].get("title"), title)
        draw_text(surface, layout["map"]["info"], selected["description"])
    _draw_plan(surface, game_state, layout, images, now, scale, selection)


def _draw_navigation(surface, game_state, layout):
    nav = game_state.act_three.passage_navigation
    rectangle = back_rectangle(layout)
    source = row_templates(layout)[0]["act_number"]
    heading = {**source, "rect": {"x": rectangle.x, "y": rectangle.y, "width": rectangle.width, "height": rectangle.height}}
    act = nav.get("act")
    title = "CHOOSE AN ACT" if act is None else "< ACTS / ACT " + ROMAN.get(act, str(act))
    draw_text(surface, heading, title)
    draw_text(surface, layout["location_rows"]["info"], None if act is None else "< BACK TO ACTS")


def _draw_buttons(surface, game_state, layout, ready):
    state = game_state.act_three
    enabled = can_travel(game_state, state.passage_selection)
    if not enabled:
        variant = "disabled"
    elif state.passage_pressed == "travel" and state.passage_hover == "travel":
        variant = "pressed"
    elif state.passage_hover == "travel":
        variant = "hover"
    else:
        variant = "normal"
    button = layout["travel_button"]
    draw_art(surface, button["states"][variant], opacity=1 if ready else .85)
    label = "ENTER THE PASSAGE" if can_travel(game_state, state.passage_selection) else "CURRENT LOCATION" if state.passage_selection == current_location(game_state) else "UNAVAILABLE"
    draw_text(surface, button["text"], label)
    close = layout["close_button"]["states"]
    draw_art(surface, close["hover" if state.passage_hover == "close" else "normal"])


def draw_window(surface, game_state, images, now, opacity, scale):
    state = game_state.act_three
    if not state.passage_navigation:
        initialize(game_state, now)
    advance(game_state, now)
    nav = state.passage_navigation
    layout = get_layout(scale)
    layer = window_buffer(surface.get_size())
    layer.fill((0, 0, 0, 0))
    draw_art(layer, layout["backing"])
    draw_art(layer, layout["divider"])
    for ornament in layout["ornaments"]:
        draw_art(layer, ornament)
    draw_text(layer, layout.get("title"))
    amount = transition(game_state, now)
    old = nav.get("previous")
    current = window_buffer(surface.get_size(), "content")
    current.fill((0, 0, 0, 0))
    _draw_content(current, game_state, layout, images, now, scale, entries(game_state), nav.get("focus"),
                  nav.get("scroll", 0), state.passage_selection, True)
    if old is not None:
        fading = window_buffer(surface.get_size(), "previous")
        fading.fill((0, 0, 0, 0))
        _draw_content(fading, game_state, layout, images, now, scale, old["entries"], old["focus"],
                      old["scroll"], old["selection"], False)
        fading.set_alpha(round(255 * (1 - amount)))
        layer.blit(fading, (0, -round(3 * scale * amount)))
        fading.set_alpha(255)
    current.set_alpha(round(255 * amount))
    layer.blit(current, (0, round(3 * scale * (1 - amount))))
    current.set_alpha(255)
    _draw_navigation(layer, game_state, layout)
    _draw_buttons(layer, game_state, layout, amount >= 1)
    _, bounds, _ = list_geometry(layout)
    strength = math.sin(amount * math.pi) * .32
    if strength > .01:
        previous_clip = layer.get_clip()
        layer.set_clip(bounds)
        draw_card_mist(layer, bounds, strength, now, 7, color=(136, 128, 112))
        layer.set_clip(previous_clip)
        draw_card_mist(layer, figma_rect(layout["map"]["viewport"]), strength * .5, now, 11, color=(136, 128, 112))
    if opacity < 1:
        draw_card_mist(layer, figma_rect(layout["backing"]["rect"]), (1 - opacity) * .12, now, 19, color=(136, 128, 112))
    layer.set_alpha(round(255 * opacity))
    surface.blit(layer, (0, round((1 - opacity) * 8 * scale)))
    layer.set_alpha(255)
