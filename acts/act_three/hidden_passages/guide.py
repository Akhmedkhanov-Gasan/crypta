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


def restore_refuge_guide(game_state, floor, approach):
    passage = floor.act_three_hidden_passage
    if passage is None or passage["location"] != "pre_oracle":
        return
    game_state.act_three.passage_prisoner_departed = False
    if "guide" not in passage:
        x, y = approach
        for column, row in ((x - 1, y), (x + 1, y), (x, y + 1)):
            if 0 <= row < len(floor.map) and 0 <= column < len(floor.map[row]) and floor.map[row][column] == ".":
                passage["guide"] = column, row
                break
    occupy_guide(floor)
