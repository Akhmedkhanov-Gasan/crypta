import random

from acts.act_three.dialogue.runtime import queue_dialogue
from acts.act_three.enemies.armored.balance import armored_config
from acts.act_three.enemies.difficulty import combat_depth
from acts.act_three.enemies.generation import enemy_spawn_cells
from acts.act_three.items.drops import place_ground_drop
from acts.act_three.world_geometry import reachable_cells
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState, EnemyState
from systems.grid_geometry import can_reach_adjacent_cell


GUARDIANS = ("archer", "archer", "brute", "brute")
REWARD_GOLD = 40


def _encounter_depth(game_state):
    return max(5, combat_depth(game_state),
               *(floor.combat_depth for floor in game_state.visited_floors.values()))


def trial_at(floor):
    return (floor.act_three_revisit or {}).get("treasury")


def active(floor):
    trial = trial_at(floor)
    return trial is not None and trial["phase"] == "active"


def permits_destination(floor, destination):
    trial = trial_at(floor)
    return trial is None or trial["phase"] != "active" or destination in trial["cells"]


def prepare_trial(floor):
    trial = floor["revisit_treasury"]
    if len(trial["gates"]) != 1:
        raise ValueError("The treasury needs exactly one structural entrance")
    trial.update(phase="dormant", seal_started_at=-1, seal_released_at=-1, gate_tiles={})
    floor["act_three_revisit"]["treasury"] = trial
    floor["trial_safe_cells"] = set(floor.get("trial_safe_cells", ())) | trial["cells"]


def _set_tile(floor, position, tile):
    x, y = position
    floor.map[y] = floor.map[y][:x] + tile + floor.map[y][x + 1:]


def _spawn_positions(game_state, trial):
    from acts.act_three.rune_master.trial import _blocked_cells

    floor = game_state.floor
    origin = floor.player_column, floor.player_row
    occupied = _blocked_cells(game_state) | set(trial["gates"])
    reachable = reachable_cells(floor.map, origin, floor.barriers, blocked=set(trial["gates"]))
    candidates = sorted(trial["cells"] & reachable)
    random.shuffle(candidates)
    candidates.sort(key=lambda cell: abs(cell[0] - origin[0]) + abs(cell[1] - origin[1]) < 3)
    result = []
    for enemy_type in GUARDIANS:
        position = next((cell for cell in candidates if enemy_spawn_cells(enemy_type, cell) <= reachable & trial["cells"]
                         and not enemy_spawn_cells(enemy_type, cell) & occupied), None)
        if position is None:
            return None
        occupied.update(enemy_spawn_cells(enemy_type, position))
        result.append((enemy_type, position))
    return result


def interact(game_state, target, now):
    floor = game_state.floor
    trial = trial_at(floor)
    if trial is None or target != trial["chest"]:
        return None
    origin = floor.player_column, floor.player_row
    if origin not in trial["cells"] or not can_reach_adjacent_cell(floor.map, origin, target, floor.barriers):
        return False
    if trial["phase"] == "active":
        add_log_message(game_state.combat_log, "The seal holds while the guardians live.", category="warning")
        return False
    if trial["phase"] == "claimed":
        return None
    if trial["phase"] == "reward":
        chest = next(chest for chest in floor.chests if (chest.column, chest.row) == target)
        chest.is_open = True
        chest.open_animation_started_at = now
        trial["phase"] = "claimed"
        reward = REWARD_GOLD
        place_ground_drop(floor, "gold", target, now, animate=True, amount=reward)
        chest.loot_available = False
        game_state.run_stats.chests_opened += 1
        game_state.emit(GameEvent(type=GameEventType.CHEST_OPEN, actor="hero", destination=target, data={"contains": "gold"}))
        add_log_message(game_state.combat_log, f"The chest spills a pile of {reward} gold coins.", category="loot")
        return True
    positions = _spawn_positions(game_state, trial)
    if positions is None:
        add_log_message(game_state.combat_log, "Something obstructs the guardians. Clear the room first.", category="warning")
        return False
    guardians = []
    depth = _encounter_depth(game_state)
    trial["combat_depth"] = depth
    left, top, right, bottom = trial["bounds"]
    for enemy_type, position in positions:
        config = armored_config(enemy_type, depth)
        count = sum(enemy.type == enemy_type for enemy in floor.enemies) + sum(enemy.type == enemy_type for enemy in guardians)
        enemy = EnemyState.from_config(enemy_type=enemy_type, column=position[0], row=position[1],
                                       name=f"Ironbound {config['display_name']} {count + 1}", config=config, belongs_to_boss_group=False)
        enemy.treasury_trial_enemy = True
        enemy.is_aggro = True
        enemy.behavior_state = EnemyBehaviorState.CHASING
        enemy.movement_bounds = left, top, right - 1, bottom - 1
        guardians.append(enemy)
    for gate in trial["gates"]:
        trial["gate_tiles"][gate] = floor.map[gate[1]][gate[0]]
        _set_tile(floor, gate, "#")
    trial["phase"] = "active"
    floor.trial_safe_cells.difference_update(trial["cells"])
    trial["seal_started_at"] = now
    floor.enemies.extend(guardians)
    seen = game_state.player.act_three.treasury_trap_seen
    game_state.player.act_three.treasury_trap_seen = True
    queue_dialogue(game_state, game_state.player.subclass or "hero", "Oh. Right. Of course." if seen else "Shit. The chest was a trap.")
    add_log_message(game_state.combat_log, "A dark seal closes the treasury. Four ironbound guardians awaken.", category="warning")
    return True


def advance(game_state, now):
    trial = trial_at(game_state.floor)
    if trial is None or trial["phase"] != "active" or game_state.player.health <= 0:
        return
    if game_state.floor.trial_safe_cells & trial["cells"]:
        game_state.floor.trial_safe_cells.difference_update(trial["cells"])
        for enemy in game_state.floor.enemies:
            if enemy.treasury_trial_enemy and enemy.health > 0 and not enemy.possessed_by_summoner:
                enemy.is_aggro = True
                enemy.behavior_state = EnemyBehaviorState.CHASING
    if any(enemy.treasury_trial_enemy and enemy.health > 0 and not enemy.possessed_by_summoner for enemy in game_state.floor.enemies):
        return
    for gate, tile in trial["gate_tiles"].items():
        _set_tile(game_state.floor, gate, tile)
    trial["phase"] = "reward"
    trial["seal_released_at"] = now
    reward = REWARD_GOLD
    add_log_message(game_state.combat_log, f"The seal dissolves. The treasury chest holds {reward} coins.", category="loot")
