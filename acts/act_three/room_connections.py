import random

from acts.act_three.room_generation import (
    DIRECTION_STEP,
    OPPOSITE_DIRECTION,
    _bounds,
    _bounds_overlap,
    _placement_offset,
    _structural_connectors,
    _translated,
)


def _frontier_is_clear(bounds, frontier):
    for opening in frontier:
        dx, dy = DIRECTION_STEP[opening["direction"]]
        x = opening["position"][0] + dx
        y = opening["position"][1] + dy
        if any(left <= x < right and top <= y < bottom for left, top, right, bottom in bounds):
            return False
    return True


def extend_layout(placements, frontier, connections, option):
    index, template, connector, offset = option
    opening = frontier[index]
    remaining = frontier[:index] + frontier[index + 1:]
    added_connections = [(opening["position"], _translated(connector["position"], offset))]
    new_openings = []
    for item in _structural_connectors(template):
        if item is connector:
            continue
        position = _translated(item["position"], offset)
        dx, dy = DIRECTION_STEP[item["direction"]]
        neighbor = position[0] + dx, position[1] + dy
        matching_index = next(
            (
                other_index
                for other_index, other in enumerate(remaining)
                if other["position"] == neighbor
                and other["direction"] == OPPOSITE_DIRECTION[item["direction"]]
                and other["width"] == item["width"]
            ),
            None,
        )
        if matching_index is None:
            new_openings.append({**item, "position": position, "room_origin": offset})
        else:
            other = remaining.pop(matching_index)
            added_connections.append((other["position"], position))
    return (
        placements + [(template, offset)],
        remaining + new_openings,
        connections + added_connections,
    )


def layout_fits(placements, maximum_size):
    if maximum_size is None:
        return True
    boxes = [_bounds(template, offset) for template, offset in placements]
    width = max(box[2] for box in boxes) - min(box[0] for box in boxes)
    height = max(box[3] for box in boxes) - min(box[1] for box in boxes)
    return width <= maximum_size[0] and height <= maximum_size[1]


def placement_candidates(placements, frontier, templates, opening_index=None, *, maximum_size=None):
    candidates = []
    seen_placements = set()
    bounds = [_bounds(template, offset) for template, offset in placements]
    connectors_by_direction = {}
    for template in templates:
        for connector in _structural_connectors(template):
            if connector["width"] == 1:
                connectors_by_direction.setdefault(connector["direction"], []).append((template, connector))
    for frontier_index, opening in enumerate(frontier):
        if opening_index is not None and frontier_index != opening_index:
            continue
        if opening["width"] != 1:
            continue
        direction = OPPOSITE_DIRECTION[opening["direction"]]
        for template, connector in connectors_by_direction.get(direction, ()):
            offset = _placement_offset(opening, connector)
            placement_key = template["source_path"], offset
            if placement_key in seen_placements:
                continue
            candidate_bounds = _bounds(template, offset)
            if maximum_size is not None and not layout_fits([*placements, (template, offset)], maximum_size):
                continue
            if any(_bounds_overlap(candidate_bounds, placed_bounds) for placed_bounds in bounds):
                continue
            option = frontier_index, template, connector, offset
            next_placements, next_frontier, added_connections = extend_layout(placements, frontier, [], option)
            if not _frontier_is_clear([*bounds, candidate_bounds], next_frontier):
                continue
            seen_placements.add(placement_key)
            candidates.append((option, (next_placements, next_frontier, added_connections)))
    random.shuffle(candidates)
    return candidates


def placement_options(placements, frontier, templates, opening_index=None, *, maximum_size=None):
    return [
        option
        for option, _ in placement_candidates(
            placements, frontier, templates, opening_index, maximum_size=maximum_size,
        )
    ]
