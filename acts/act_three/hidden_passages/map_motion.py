import math

from acts.act_three.hidden_passages.map_geometry import list_geometry, scroll_limit
from acts.act_three.hidden_passages.map_layout import get_layout
from acts.act_three.hidden_passages.map_navigation import TRANSITION_MS, entries


def reveal_focus(game_state):
    nav = game_state.act_three.passage_navigation
    items = entries(game_state)
    index = next((index for index, item in enumerate(items) if item["id"] == nav.get("focus")), 0)
    layout = get_layout()
    first, _, step = list_geometry(layout)
    target = nav.get("scroll_target", 0)
    visible = len(layout["location_rows"]["templates"])
    if index * step < target:
        target = index * step
    elif index * step + first.height > target + (visible - 1) * step + first.height:
        target = (index - visible + 1) * step
    nav["scroll_target"] = max(0, min(scroll_limit(layout, len(items)), target))


def advance(game_state, now):
    state = game_state.act_three
    nav = state.passage_navigation
    if now < nav.get("updated_at", now):
        nav.update(updated_at=now, previous=None, changed_at=-1, drag=None)
        state.passage_pressed = None
    dt = max(0, min(50, now - nav.get("updated_at", now)))
    nav["updated_at"] = now
    amount = 1 - math.exp(-dt / 80)
    items = entries(game_state)
    maximum = scroll_limit(get_layout(), len(items))
    nav["scroll_target"] = max(0, min(maximum, nav.get("scroll_target", 0)))
    nav["scroll"] = max(0, min(maximum, nav.get("scroll", 0) + (nav["scroll_target"] - nav.get("scroll", 0)) * amount))
    motion = nav.setdefault("motion", {})
    for item in items:
        target = 5 if state.passage_pressed == item["id"] else 3 if nav.get("focus") == item["id"] else 1.5 if state.passage_hover == item["id"] else 0
        motion[item["id"]] = motion.get(item["id"], 0) + (target - motion.get(item["id"], 0)) * amount
    if nav.get("changed_at", -1) >= 0 and now - nav["changed_at"] >= TRANSITION_MS:
        nav["previous"] = None


def transition(game_state, now):
    nav = game_state.act_three.passage_navigation
    if nav.get("previous") is None:
        return 1.0
    value = max(0, min(1, (now - nav["changed_at"]) / TRANSITION_MS))
    return value * value * (3 - 2 * value)
