import pygame

from acts.act_three.hidden_passages.map_geometry import (
    back_rectangle, list_geometry, point_rectangles, row_layout, scrollbar, scroll_limit,
)
from acts.act_three.hidden_passages.map_layout import get_layout, row_templates
from acts.act_three.hidden_passages.map_motion import reveal_focus
from acts.act_three.hidden_passages.map_navigation import (
    TRANSITION_MS, activate, can_travel, entries, floor_points, go_back, initialize, select_point,
)
from presentation.figma_ui import figma_rect


def _control(game_state, layout, position):
    if position is None:
        return None
    state = game_state.act_three
    nav = state.passage_navigation
    if figma_rect(layout["close_button"]["hitbox"]).collidepoint(position):
        return "close"
    if figma_rect(layout["travel_button"]["hitbox"]).collidepoint(position):
        return "travel"
    if nav.get("act") is not None and (
        back_rectangle(layout).collidepoint(position)
        or figma_rect(layout["location_rows"]["info"]["rect"]).collidepoint(position)
    ):
        return "back"
    items = entries(game_state)
    track, _ = scrollbar(layout, len(items), nav.get("scroll", 0))
    if track is not None and track.inflate(8, 0).collidepoint(position):
        return "scrollbar"
    _, bounds, _ = list_geometry(layout)
    if bounds.collidepoint(position):
        for index, item in enumerate(items):
            template = row_layout(layout, index, nav.get("scroll", 0))
            lift = nav.get("motion", {}).get(item["id"], 0)
            if figma_rect(template["hitbox"]).move(0, -round(lift)).collidepoint(position):
                return item["id"]
    viewport = figma_rect(layout["map"]["viewport"])
    if viewport.collidepoint(position):
        points = sorted(point_rectangles(game_state, layout),
                        key=lambda pair: (pair[1].centerx - position[0]) ** 2 + (pair[1].centery - position[1]) ** 2)
        for item, rectangle in points:
            if rectangle.inflate(6, 6).collidepoint(position):
                return "point:" + item["id"]
    return None


def _scroll_drag(game_state, layout, position):
    nav = game_state.act_three.passage_navigation
    if nav.get("drag") is None or position is None:
        return
    count = len(entries(game_state))
    track, thumb = scrollbar(layout, count, nav.get("scroll", 0))
    if track is None:
        nav["drag"] = None
        return
    progress = (position[1] - nav["drag"] - track.top) / max(1, track.height - thumb.height)
    target = max(0, min(1, progress)) * scroll_limit(layout, count)
    nav.update(scroll=target, scroll_target=target)


def _focus(game_state, index, now):
    nav = game_state.act_three.passage_navigation
    items = entries(game_state)
    if not items:
        return
    item = items[max(0, min(len(items) - 1, index))]
    if item["kind"] == "floor":
        activate(game_state, item, now)
    else:
        nav["focus"] = item["id"]
    reveal_focus(game_state)


def handle_event(event, game_state, position, now):
    from acts.act_three.hidden_passages.travel import start_travel

    state = game_state.act_three
    if not state.passage_navigation:
        initialize(game_state, now)
    nav = state.passage_navigation
    layout = get_layout()
    if now < nav.get("updated_at", now):
        nav.update(updated_at=now, previous=None, changed_at=-1, drag=None)
        state.passage_pressed = None
    captured = (pygame.KEYDOWN, pygame.KEYUP, pygame.TEXTINPUT, pygame.MOUSEMOTION,
                pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL)
    if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
        return False
    if event.type == pygame.WINDOWFOCUSLOST:
        state.passage_hover = None
        state.passage_pressed = None
        nav["drag"] = None
    if state.map_closing_at >= 0:
        return event.type in captured
    if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_m, pygame.K_BACKSPACE):
        if not getattr(event, "repeat", False):
            if event.key == pygame.K_m or not go_back(game_state, now):
                state.map_closing_at = now
            state.passage_pressed = None
        return True
    transitioning = nav.get("previous") is not None and now - nav["changed_at"] < TRANSITION_MS
    if transitioning and not (event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
                              and event.button == 1 and position is not None
                              and figma_rect(layout["close_button"]["hitbox"]).collidepoint(position)):
        return event.type in captured
    if event.type == pygame.KEYDOWN:
        state.passage_hover = None
        state.passage_pressed = None
        items = entries(game_state)
        current = next((index for index, item in enumerate(items) if item["id"] == nav.get("focus")), 0)
        if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            step = -1 if event.key in (pygame.K_UP, pygame.K_w) else 1
            _focus(game_state, current + step, now)
        elif event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END):
            page = len(row_templates(layout))
            index = 0 if event.key == pygame.K_HOME else len(items) - 1 if event.key == pygame.K_END else current + (-page if event.key == pygame.K_PAGEUP else page)
            _focus(game_state, index, now)
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            points = floor_points(game_state)
            if points:
                index = next((index for index, item in enumerate(points) if item["id"] == state.passage_selection), 0)
                index = (index + (-1 if event.key == pygame.K_LEFT else 1)) % len(points)
                select_point(game_state, points[index]["id"], now)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and not getattr(event, "repeat", False):
            if nav.get("act") is None and items:
                activate(game_state, items[current], now)
                reveal_focus(game_state)
            elif can_travel(game_state, state.passage_selection):
                start_travel(game_state, state.passage_selection, now)
    elif event.type == pygame.MOUSEWHEEL:
        _, bounds, step = list_geometry(layout)
        if position is not None and bounds.collidepoint(position):
            nav["scroll_target"] = max(0, min(scroll_limit(layout, len(entries(game_state))),
                                               nav.get("scroll_target", 0) - event.y * step * .6))
            state.passage_hover = None
            state.passage_pressed = None
    elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        _scroll_drag(game_state, layout, position)
        control = _control(game_state, layout, position)
        state.passage_hover = control
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            state.passage_pressed = control
            if control == "scrollbar" and position is not None:
                _, thumb = scrollbar(layout, len(entries(game_state)), nav.get("scroll", 0))
                nav["drag"] = position[1] - thumb.y if thumb.collidepoint(position) else thumb.height / 2
                _scroll_drag(game_state, layout, position)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pressed = state.passage_pressed
            state.passage_pressed = None
            nav["drag"] = None
            if pressed is not None and pressed == control:
                if control == "close":
                    state.map_closing_at = now
                elif control == "back":
                    go_back(game_state, now)
                elif control == "travel":
                    start_travel(game_state, state.passage_selection, now)
                elif control.startswith("point:"):
                    select_point(game_state, control[6:], now)
                else:
                    item = next((item for item in entries(game_state) if item["id"] == control), None)
                    if item is not None:
                        activate(game_state, item, now)
                        reveal_focus(game_state)
    return event.type in captured
