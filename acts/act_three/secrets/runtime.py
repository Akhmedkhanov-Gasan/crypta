from systems.player_actions import break_secret_passage


def attack_secret_wall(game_state, target, started_at):
    if not break_secret_passage(game_state, *target):
        return False
    for wall in game_state.floor.secret_walls:
        if wall["position"] == target:
            wall["started_at"] = started_at
            column, row = target
            wall["decor"] = [
                (name, layer[row][column])
                for name, layer in game_state.floor.tile_layers.items()
                if (name == "DecorBack" or name.startswith("DecorBack_"))
                and layer[row][column]
            ]
            for name, _ in wall["decor"]:
                game_state.floor.tile_layers[name][row][column] = 0
            for column, row in wall.get("passage_cells", []):
                line = game_state.floor.map[row]
                game_state.floor.map[row] = line[:column] + "." + line[column + 1:]
                for name, layer in game_state.floor.tile_layers.items():
                    if name.split("_", 1)[0] in ("WallsBack", "DecorBack"):
                        layer[row][column] = 0
            for position in wall.get("torches", []):
                if position not in game_state.floor.torches:
                    game_state.floor.torches.append(position)
            break
    player = game_state.player
    floor = game_state.floor
    player.attack_animation_started_at = started_at
    player.act_three.environment_attack = (
        started_at, game_state.floor_index,
        (floor.player_column, floor.player_row), target,
    )
    game_state.player_attack_targets = [target]
    return True
