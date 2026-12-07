import pygame

from acts.act_three.hidden_passages.map_layout import row_templates
from acts.act_three.hidden_passages.map_navigation import floor_points, selected_destination
from presentation.figma_ui import figma_rect


def list_geometry(layout):
    templates = row_templates(layout)
    first = figma_rect(templates[0]["rect"])
    bounds = first.unionall([figma_rect(item["rect"]) for item in templates[1:]])
    scale = layout["frame"]["width"] / 1280
    step = figma_rect(templates[1]["rect"]).y - first.y if len(templates) > 1 else first.height + round(20 * scale)
    return first, bounds.inflate(round(8 * scale), round(16 * scale)), max(first.height, step)


def scroll_limit(layout, count):
    first, _, step = list_geometry(layout)
    templates = row_templates(layout)
    last = figma_rect(templates[-1]["rect"])
    return max(0, first.y + max(0, count - 1) * step + first.height - last.bottom)


def row_layout(layout, index, scroll):
    templates = row_templates(layout)
    template = templates[index] if index < len(templates) else templates[0]
    first, _, step = list_geometry(layout)
    source = figma_rect(template["rect"])
    dx, dy = first.x - source.x, first.y + index * step - round(scroll) - source.y
    result = {}
    for key, value in template.items():
        if key in ("rect", "hitbox"):
            result[key] = {**value, "x": value["x"] + dx, "y": value["y"] + dy}
        elif isinstance(value, dict) and "rect" in value:
            rect = value["rect"]
            result[key] = {**value, "rect": {**rect, "x": rect["x"] + dx, "y": rect["y"] + dy}}
        else:
            result[key] = value
    return result


def back_rectangle(layout):
    first, _, _ = list_geometry(layout)
    scale = layout["frame"]["width"] / 1280
    return pygame.Rect(first.x, first.y - round(36 * scale), first.width, max(1, round(24 * scale)))


def scrollbar(layout, count, scroll):
    maximum = scroll_limit(layout, count)
    if maximum <= 0:
        return None, None
    _, bounds, _ = list_geometry(layout)
    scale = layout["frame"]["width"] / 1280
    track = pygame.Rect(bounds.right + max(1, round(3 * scale)), bounds.y, max(2, round(3 * scale)), bounds.height)
    height = max(round(24 * scale), round(track.height * track.height / (track.height + maximum)))
    top = round(track.top + (track.height - height) * max(0, min(1, scroll / maximum)))
    return track, pygame.Rect(track.x, top, track.width, height)


def plan_geometry(game_state, layout, selection=None):
    selected = selected_destination(game_state, selection)
    if selected is None or selected["route"] is None:
        return None
    index = selected["floor_index"]
    floor = game_state.floor if index == game_state.floor_index else game_state.visited_floors.get(index)
    if floor is None or not floor.explored_cells:
        return None
    viewport = figma_rect(layout["map"]["viewport"])
    cell = max(1, int(min(viewport.width / len(floor.map[0]), viewport.height / len(floor.map))))
    origin = viewport.centerx - len(floor.map[0]) * cell // 2, viewport.centery - len(floor.map) * cell // 2
    return floor, viewport, cell, origin


def point_rectangles(game_state, layout, selection=None):
    geometry = plan_geometry(game_state, layout, selection)
    if geometry is None:
        return []
    _, _, cell, origin = geometry
    scale = layout["frame"]["width"] / 1280
    size = max(round(18 * scale), round(cell * .8))
    result = []
    for item in floor_points(game_state, selection):
        if item["route"] is None:
            continue
        x, y = item["route"]["wall"]
        rectangle = pygame.Rect(0, 0, size, size)
        rectangle.center = round(origin[0] + (x + .5) * cell), round(origin[1] + (y + .6) * cell)
        result.append((item, rectangle))
    return result
