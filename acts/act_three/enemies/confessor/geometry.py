from collections import deque


def cells(encounter):
    return {(x, y) for y, row in enumerate(encounter["base_map"])
            for x, value in enumerate(row) if value != "#"}


def neighbors(cell):
    x, y = cell
    return ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))


def distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def route(allowed, start, goals, barriers=()):
    queue = deque([start])
    previous = {start: None}
    while queue:
        current = queue.popleft()
        if current in goals:
            result = []
            while current is not None:
                result.append(current)
                current = previous[current]
            return result[::-1]
        for cell in neighbors(current):
            if cell in allowed and cell not in previous and tuple(sorted((current, cell))) not in barriers:
                previous[cell] = current
                queue.append(cell)
    return []


def connected_cells(allowed, start, barriers=()):
    reached = {start}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        for cell in neighbors(current):
            if cell in allowed and cell not in reached and tuple(sorted((current, cell))) not in barriers:
                reached.add(cell)
                queue.append(cell)
    return reached


def apply_map(floor):
    encounter = floor.confessor_encounter
    blocked = set(encounter["fractures"])
    if (not encounter.get("prisoner_released") and encounter["phase"] not in ("capture", "torment")
            and encounter["scene"] not in ("resist", "recapture")):
        blocked.add(encounter["home"])
    floor.map = ["".join("#" if (x, y) in blocked else value for x, value in enumerate(row))
                 for y, row in enumerate(encounter["base_map"])]


def retreat_hazards(floor):
    encounter = floor.confessor_encounter
    encounter["fractures"] = set(sorted(encounter["fractures"])[::3])
    encounter["darkness"] = set(sorted(encounter["darkness"])[::5])
    encounter["severity"] = 0
    encounter["storm"] = 0.12
    apply_map(floor)
