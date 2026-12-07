from acts.act_three.hidden_passages.catalog import LOCATIONS, SERVICE_NAMES
from game.floor_identity import tower_floor_number
from levels import FLOOR_CONFIGS


TRANSITION_MS = 300
ROMAN = {1: "I", 2: "II", 3: "III"}


def destinations(game_state):
    catalog = {item[0]: item for item in LOCATIONS}
    result = []
    for key, route in game_state.act_three.passage_routes.items():
        if not route.get("available", True):
            continue
        index = route["floor_index"]
        config = FLOOR_CONFIGS[index]
        original = catalog.get(key)
        revisit = config.get("hidden_passage_room", False)
        act = route.get("act", 2 if revisit else config["act"])
        original_index = next((i for i, item in enumerate(FLOOR_CONFIGS) if item.get("location_id") == "oracle_arena" and item["act"] == 2), index) if revisit else index
        number = route.get("floor_number", tower_floor_number(original_index))
        floor_name = route.get("floor_name", f"Floor {number} / Oracle's Approach" if revisit else f"Floor {number}")
        services = route.get("services", [key.split(":")[2]] if key.startswith("service:") else [])
        result.append({
            "id": key, "act": act, "floor": f"{act}:{index}", "floor_index": index,
            "floor_number": number, "floor_name": floor_name,
            "name": route.get("name", original[2] if original else f"Passage {route['wall'][0] + 1}:{route['wall'][1] + 1}"),
            "description": route.get("description", original[3] if original else "A passage you have discovered."),
            "available": route.get("available", True), "route": route,
            "services": [SERVICE_NAMES[kind] for kind in services if kind in SERVICE_NAMES],
        })
    return result


def selected_destination(game_state, selection=None):
    key = game_state.act_three.passage_selection if selection is None else selection
    return next((item for item in destinations(game_state) if item["id"] == key), None)


def current_location(game_state):
    state = game_state.act_three
    origin = state.passage_origin
    if origin is not None:
        return next((key for key, route in state.passage_routes.items()
                     if route["floor_index"] == origin[0] and route["wall"] == origin[1]), None)
    passage = game_state.floor.act_three_hidden_passage
    return passage["location"] if passage else None


def can_travel(game_state, destination):
    item = selected_destination(game_state, destination)
    return bool(item and item["available"] and item["route"] is not None and destination != current_location(game_state))


def entries(game_state):
    navigation = game_state.act_three.passage_navigation
    points = destinations(game_state)
    if navigation.get("act") is None:
        result = []
        for act in sorted({item["act"] for item in points}):
            group = [item for item in points if item["act"] == act]
            floors = {item["floor"] for item in group if item["available"]}
            result.append({"id": f"act:{act}", "act": act, "kind": "act", "eyebrow": "PASSAGE NETWORK",
                           "name": f"Act {ROMAN.get(act, str(act))}", "status": f"{len(floors)} KNOWN FLOORS",
                           "available": any(item["available"] for item in group)})
        return result
    grouped = {}
    for item in points:
        if item["act"] == navigation["act"]:
            grouped.setdefault(item["floor"], []).append(item)
    result = []
    for floor_id, group in sorted(grouped.items(), key=lambda pair: (pair[1][0]["floor_number"], pair[0])):
        known = [item for item in group if item["available"]]
        first = group[0]
        here = any(item["id"] == current_location(game_state) for item in group)
        status = "YOU ARE HERE" if here else f"{len(known)} KNOWN PASSAGES" if known else "NOT YET AVAILABLE"
        services = list(dict.fromkeys(name for item in known for name in item["services"]))
        result.append({"id": f"floor:{floor_id}", "floor": floor_id, "kind": "floor",
                       "eyebrow": f"ACT {ROMAN.get(first['act'], str(first['act']))}",
                       "name": first["floor_name"] + (" / " + " / ".join(services) if services else ""),
                       "floor_name": first["floor_name"], "services": services,
                       "status": status, "available": bool(known)})
    return result


def initialize(game_state, now, reveal_selected=False):
    state = game_state.act_three
    selected = selected_destination(game_state)
    state.passage_navigation = {
        "act": selected["act"] if selected and reveal_selected else None,
        "floor": selected["floor"] if selected else None,
        "focus": (f"floor:{selected['floor']}" if reveal_selected else f"act:{selected['act']}") if selected else None,
        "scroll": 0.0, "scroll_target": 0.0, "drag": None,
        "updated_at": now, "changed_at": -1, "previous": None, "motion": {},
    }


def remember_view(game_state, now):
    state = game_state.act_three
    nav = state.passage_navigation
    nav["previous"] = {"entries": entries(game_state), "focus": nav.get("focus"),
                       "scroll": nav.get("scroll", 0), "selection": state.passage_selection}
    nav["changed_at"] = now
    state.passage_hover = None
    state.passage_pressed = None


def activate(game_state, entry, now):
    state = game_state.act_three
    nav = state.passage_navigation
    if entry["kind"] == "floor" and nav.get("floor") == entry["floor"]:
        nav["focus"] = entry["id"]
        return
    remember_view(game_state, now)
    if entry["kind"] == "act":
        nav.update(act=entry["act"], scroll=0.0, scroll_target=0.0, drag=None)
        group = [item for item in destinations(game_state) if item["act"] == entry["act"]]
        selected = next((item for item in group if item["id"] == state.passage_selection), group[0])
        nav["floor"] = selected["floor"]
        nav["focus"] = f"floor:{selected['floor']}"
        state.passage_selection = selected["id"]
    else:
        nav["floor"] = entry["floor"]
        nav["focus"] = entry["id"]
        group = [item for item in destinations(game_state) if item["floor"] == entry["floor"]]
        state.passage_selection = next((item["id"] for item in group if item["id"] == state.passage_selection), group[0]["id"])


def go_back(game_state, now):
    nav = game_state.act_three.passage_navigation
    if nav.get("act") is None:
        return False
    act = nav["act"]
    remember_view(game_state, now)
    nav.update(act=None, focus=f"act:{act}", scroll=0.0, scroll_target=0.0, drag=None)
    return True


def select_point(game_state, key, now):
    state = game_state.act_three
    if key == state.passage_selection:
        return
    item = selected_destination(game_state, key)
    if item is None:
        return
    remember_view(game_state, now)
    state.passage_selection = key
    state.passage_navigation["floor"] = item["floor"]
    if state.passage_navigation.get("act") is not None:
        state.passage_navigation["focus"] = f"floor:{item['floor']}"


def floor_points(game_state, selection=None):
    selected = selected_destination(game_state, selection)
    return [item for item in destinations(game_state) if selected and item["floor"] == selected["floor"]]
