def hidden_room_bounds(floor):
    gate = floor.penitent_gate
    if gate is not None and not gate["open"]:
        yield gate["bounds"]
    yield from (
        wall["bounds"] for wall in floor.secret_walls
        if wall["started_at"] < 0 and "bounds" in wall
    )


def hide_unopened_rooms(floor, visible):
    for left, top, right, bottom in hidden_room_bounds(floor):
        cells = {(x, y) for y in range(top, bottom) for x in range(left, right)}
        visible.difference_update(cells)
        floor.explored_cells.difference_update(cells)
