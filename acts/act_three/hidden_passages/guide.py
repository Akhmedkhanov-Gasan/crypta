def occupy_guide(floor):
    passage = floor.act_three_hidden_passage
    if passage is None or "guide" not in passage:
        return
    x, y = passage["guide"]
    if "guide_base_tile" not in passage:
        passage["guide_base_tile"] = floor.map[y][x]
    row = floor.map[y]
    if row[x] != "#":
        floor.map[y] = row[:x] + "#" + row[x + 1:]


def remove_guide(floor):
    passage = floor.act_three_hidden_passage
    if passage is None or "guide" not in passage:
        return
    x, y = passage.pop("guide")
    tile = passage.pop("guide_base_tile", ".")
    row = floor.map[y]
    floor.map[y] = row[:x] + tile + row[x + 1:]


def dismiss_guide(game_state):
    game_state.act_three.passage_prisoner_departed = True
    remove_guide(game_state.floor)
    for floor in game_state.visited_floors.values():
        remove_guide(floor)


def maintain_guide(game_state):
    if game_state.act_three.passage_prisoner_departed:
        remove_guide(game_state.floor)
    else:
        occupy_guide(game_state.floor)
