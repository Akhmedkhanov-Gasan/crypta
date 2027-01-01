import pygame

from acts.act_three.dialogue.runtime import queue_dialogue
from acts.act_three.enemies.penitent_blade.settings import CONFIG
from acts.act_three.world_geometry import reachable_cells
from game.combat_log import add_log_message
from game.state import EnemyBehaviorState
from logic import PENITENT_CORPSE_TILE, get_enemy_occupied_positions
from systems.grid_geometry import can_reach_adjacent_cell


TYPE = "the_penitent_blade"
TURN_MS = 760
KNEEL_MS = 520
RISE_MS = 520
DRAW_MS = 640
GRAB_FRAME_MS = 135
GRAB_RUSH_MS = 4 * GRAB_FRAME_MS
GRAB_HOLD_MS = 6 * GRAB_FRAME_MS
GRAB_RELEASE_MS = 9 * GRAB_FRAME_MS
GRAB_MS = 16 * GRAB_FRAME_MS
GET_UP_MS = 840
DEATH_MS = 880
CLONE_ATTACKS = frozenset(("penitent_feint", "penitent_onslaught"))
SCENES = frozenset(("turn", "intro", "kneel", "vow", "rise", "draw", "throw", "farewell", "dying"))
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
INTRO_REPLIES = {
    "assassin": "You knew I'd come for the key. How? I don't even know who put me in those chains.",
    "archer": "The trail led me right back to my chains. You've seen me make that walk before? I don't remember a step of it.",
    "berserker": "Old friend? Who the fuck are you? You talk like I've done this a hundred times. I don't remember doing it once.",
    "paladin": "If I gave you my word once, tell me what I swore. I don't remember the oath or the man who made it.",
    "warlock": "You knew about the key before I spoke. What did I promise you last time? I don't remember making a bargain.",
    "summoner": "Were you a friend to both of us? You sound so sure. I don't remember you at all.",
}


def inside(gate, cell):
    left, top, right, bottom = gate["bounds"]
    return left <= cell[0] < right and top <= cell[1] < bottom


def cinematic_active(floor):
    gate = getattr(floor, "penitent_gate", None)
    return bool(gate and (gate.get("phase") in SCENES or (
        gate.get("phase") == "second" and gate.get("onslaught_cycle", {}).get("stage") in ("kneeling", "rising")
    )))


def can_fight(floor, enemy):
    gate = floor.penitent_gate
    return enemy.type != TYPE or gate is None or gate.get("phase") in ("first", "second")


def _stage(gate, phase, now):
    gate.update(phase=phase, started_at=now)


def _elapsed(gate, now):
    if now < gate["started_at"]:
        gate["started_at"] = now
    return now - gate["started_at"]


def throw_elapsed(gate, now):
    elapsed = max(0, now - gate["started_at"])
    dialogue = gate["throw"].get("dialogue")
    if dialogue == "pending":
        return GRAB_HOLD_MS
    return elapsed if dialogue == "done" else min(elapsed, GRAB_HOLD_MS)


def _clear_attack(enemy):
    enemy.attack_targets = []
    enemy.prepared_attack_mode = None
    enemy.attack_windup_turns_remaining = 0
    enemy.attack_effect_positions = ()
    enemy.attack_animation_started_at = -1
    enemy.behavior_state = EnemyBehaviorState.IDLE


def intercept_defeat(game_state, enemy, now=None):
    floor = game_state.floor
    gate = floor.penitent_gate
    if enemy.type != TYPE or gate is None or enemy.health > 0:
        return False
    phase = gate.get("phase")
    if phase in ("second", "throw"):
        if phase == "throw":
            floor.player_column, floor.player_row = gate.pop("throw")["destination"]
        _clear_attack(enemy)
        enemy.penitent_blink_started_at = -1
        enemy.movement_origin = None
        gate.pop("strike_trails", None)
        _stage(gate, "farewell", pygame.time.get_ticks() if now is None else now)
        queue_dialogue(game_state, TYPE, "And again, you'll try to leave this place. And again, you won't make it.")
        return True
    if phase in ("farewell", "dying", "complete"):
        return True
    enemy.health = 1
    if phase == "first":
        _stage(gate, "kneel", pygame.time.get_ticks() if now is None else now)
        enemy.penitent_direction = "down"
        enemy.penitent_blink_started_at = -1
        enemy.bleed_turns = enemy.bleed_damage = 0
        _clear_attack(enemy)
        gate.pop("strike_trails", None)
    return True


def _exit_edge(gate):
    x, y = gate["position"]
    return (x - 1, y), (x, y)


def _queue_clear(game_state):
    return not game_state.act_three.dialogue_queue and not game_state.dialogue.active


def occupied_arena_cells(game_state):
    floor = game_state.floor
    occupied = {cell for other in floor.enemies if other.health > 0 for cell in get_enemy_occupied_positions(other)}
    occupied.update((crate.column, crate.row) for crate in floor.breakable_crates if not crate.is_broken)
    occupied.update((chest.column, chest.row) for chest in floor.chests if not chest.is_open)
    player = game_state.player
    if player.summoner_familiar_active and player.summoner_familiar_position is not None:
        occupied.add(player.summoner_familiar_position)
    spirit = player.act_three.summoner_manifestation
    if spirit is not None and spirit["health"] > 0 and spirit["floor"] == game_state.floor_index:
        occupied.add(tuple(spirit["position"]))
    return occupied


def start_throw(game_state, enemy, now, *, rush_origin=None):
    floor = game_state.floor
    gate = floor.penitent_gate
    start = floor.player_column, floor.player_row
    direction = 1 if start[0] > enemy.column else -1
    occupied = occupied_arena_cells(game_state)
    destination = start
    for _ in range(3):
        target = destination[0] + direction, destination[1]
        if (target in occupied or not inside(gate, target)
                or not can_reach_adjacent_cell(floor.map, destination, target, floor.barriers)):
            break
        destination = target
    gate["throw"] = {
        "start": start, "destination": destination, "direction": "right" if direction > 0 else "left",
        "subclass": game_state.player.subclass or "assassin",
        "rush_origin": rush_origin,
    }
    gate["grab_used"] = True
    _stage(gate, "throw", now)
    game_state.player.movement_origin = None
    game_state.player.act_three.facing_direction = (-direction, 0)


def _open_second_phase_with_throw(game_state, enemy, now):
    floor = game_state.floor
    gate = floor.penitent_gate
    hero = floor.player_column, floor.player_row
    origin = enemy.column, enemy.row
    blocked = occupied_arena_cells(game_state) - {hero, origin}
    reachable = reachable_cells(floor.map, hero, floor.barriers, blocked=blocked)
    options = []
    for contact in reachable:
        if not inside(gate, contact):
            continue
        for dx in (-1, 1):
            stance = contact[0] - dx, contact[1]
            landing = contact[0] + dx, contact[1]
            if stance in reachable and inside(gate, stance) and can_reach_adjacent_cell(floor.map, contact, stance, floor.barriers):
                can_throw = (landing in reachable and inside(gate, landing)
                             and can_reach_adjacent_cell(floor.map, contact, landing, floor.barriers))
                options.append((contact, stance, can_throw))
    if not options:
        _stage(gate, "second", now)
        return
    contact, stance, _ = min(options, key=lambda option: (
        abs(option[0][0] - hero[0]) + abs(option[0][1] - hero[1]), not option[2],
        abs(option[1][0] - origin[0]) + abs(option[1][1] - origin[1]), option[1],
    ))
    floor.player_column, floor.player_row = contact
    enemy.column, enemy.row = stance
    enemy.penitent_direction = "right" if contact[0] > stance[0] else "left"
    enemy.movement_origin = None
    enemy.penitent_blink_started_at = -1
    rush_origin = None
    if origin[1] == stance[1] and origin != stance and abs(origin[0] - stance[0]) <= 4:
        step = 1 if stance[0] > origin[0] else -1
        path = range(origin[0], stance[0], step)
        if all((x + step, origin[1]) in reachable and (x + step, origin[1]) != contact
               and can_reach_adjacent_cell(floor.map, (x, origin[1]), (x + step, origin[1]), floor.barriers) for x in path):
            rush_origin = origin
    start_throw(game_state, enemy, now, rush_origin=rush_origin)


def _block_body_and_find_key_cell(game_state, enemy):
    floor = game_state.floor
    body = enemy.column, enemy.row
    hero = floor.player_column, floor.player_row
    x, y = body
    row = floor.map[y]
    floor.map[y] = row[:x] + PENITENT_CORPSE_TILE + row[x + 1:]
    reachable = reachable_cells(floor.map, hero, floor.barriers, blocked=occupied_arena_cells(game_state) - {hero})
    neighbors = [(x + dx, y + dy) for dx, dy in SIDES if (x + dx, y + dy) in reachable]
    return min(neighbors, key=lambda cell: (abs(cell[0] - hero[0]) + abs(cell[1] - hero[1]), cell), default=hero)


def _register_exit(game_state, enemy, now):
    from acts.act_three.hidden_passages.world import register_location, remove_wall_tiles
    from acts.act_three.items.drops import place_ground_drop
    from acts.act_three.items.special import PENITENT_KEY

    floor = game_state.floor
    gate = floor.penitent_gate
    floor.barriers.discard(_exit_edge(gate))
    entrance = gate["position"][0] - 1, gate["position"][1]
    key_cell = _block_body_and_find_key_cell(game_state, enemy)
    if not game_state.player.act_three.penitent_key_found:
        place_ground_drop(floor, PENITENT_KEY, key_cell, now, animate=True, origin=(enemy.column, enemy.row))
    from acts.act_three.enemies.penitent_blade.rewards import drop_heart

    drop_heart(game_state, enemy, key_cell, now)
    enemy.defeat_rewards_claimed = True
    kills = game_state.run_stats.kills_by_type
    kills[TYPE] = kills.get(TYPE, 0) + 1
    game_state.player.enemies_defeated += 1
    reachable = reachable_cells(floor.map, (floor.player_column, floor.player_row), floor.barriers)
    options = []
    for x, y in reachable:
        approach = x, y
        if not inside(gate, approach):
            continue
        for wall in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1)):
            if (inside(gate, wall) and floor.map[wall[1]][wall[0]] == "#"
                    and tuple(sorted((wall, approach))) not in floor.barriers):
                options.append((wall, approach))
    if options:
        marker, approach = min(options, key=lambda pair: (
            pair[0][1] != pair[1][1] - 1,
            abs(pair[1][0] - entrance[0]) + abs(pair[1][1] - entrance[1]), pair,
        ))
        passage = {
            "location": "penitent", "wall": marker, "approach": approach, "revealed": True,
            "opened": True, "opening_at": -1, "name": "The Penitent Blade",
            "description": "The passage beside the Penitent Blade's arena.",
        }
        floor.act_three_hidden_passages.append(passage)
        remove_wall_tiles(floor, passage)
        register_location(game_state, passage)
    if not game_state.player.act_three.penitent_key_found:
        add_log_message(game_state.combat_log, "The Penitent Blade lets go of the seal to the last door.", category="quest")


def advance(game_state, now):
    floor = game_state.floor
    gate = floor.penitent_gate
    if gate is None:
        return
    enemy = next((item for item in floor.enemies if item.type == TYPE), None)
    if enemy is None and "phase" not in gate:
        from acts.act_three.penitent_gate import arena_template
        from game.state import EnemyState

        room, _ = arena_template()
        marker = next((item["position"] for item in room["enemies"] if item["type"] == TYPE), None)
        if marker is not None:
            left, top, right, bottom = gate["bounds"]
            enemy = EnemyState.from_config(enemy_type=TYPE, column=left + marker[0], row=top + marker[1],
                                           name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
            enemy.movement_bounds = left, top, right - 1, bottom - 1
            floor.enemies.append(enemy)
            gate["phase"] = "waiting"
    if enemy is None:
        return
    phase = gate.get("phase", "waiting")
    if enemy.max_health == 420 and enemy.health > 0:
        if phase not in ("kneel", "vow", "rise", "farewell", "dying", "complete"):
            enemy.health = enemy.health * CONFIG["max_health"] // enemy.max_health
        enemy.max_health = CONFIG["max_health"]
    if CONFIG["damage_by_mode"].keys() - enemy.damage_by_mode.keys():
        enemy.damage_by_mode = {**CONFIG["damage_by_mode"], **enemy.damage_by_mode}
    hero = floor.player_column, floor.player_row
    if phase == "waiting":
        enemy.penitent_direction = "left"
        if gate["open"] and inside(gate, hero) and abs(hero[0] - enemy.column) + abs(hero[1] - enemy.row) <= 3:
            floor.barriers.add(_exit_edge(gate))
            game_state.player.act_three.facing_direction = (-1, 0)
            _stage(gate, "turn", now)
        return
    if phase in ("second", "throw") and enemy.health <= 0:
        intercept_defeat(game_state, enemy, now)
        return
    if phase == "second":
        from acts.act_three.enemies.penitent_blade.behavior import advance_pressure_animation

        advance_pressure_animation(gate, enemy, now)
    if phase == "complete":
        from acts.act_three.enemies.penitent_blade.rewards import recover_heart_drop

        recover_heart_drop(game_state, enemy, now)
        if hero != (enemy.column, enemy.row) and floor.map[enemy.row][enemy.column] != PENITENT_CORPSE_TILE:
            from acts.act_three.items.special import PENITENT_KEY

            key_cell = _block_body_and_find_key_cell(game_state, enemy)
            for drop in floor.dropped_consumables:
                if drop.kind == PENITENT_KEY and drop.destination == (enemy.column, enemy.row):
                    drop.origin = drop.destination = key_cell
        return
    if phase not in SCENES:
        return
    elapsed = _elapsed(gate, now)
    speaker = game_state.player.subclass or "assassin"
    if phase == "turn" and elapsed >= TURN_MS:
        _stage(gate, "intro", now)
        enemy.penitent_direction = "right"
        queue_dialogue(game_state, TYPE, "Here you are again, old friend. Come for the key? Aren't you tired of this yet?")
        queue_dialogue(game_state, speaker, INTRO_REPLIES.get(speaker, INTRO_REPLIES["assassin"]))
        queue_dialogue(game_state, TYPE, "No. You don't.")
    elif phase == "intro" and _queue_clear(game_state):
        _stage(gate, "first", now)
    elif phase == "kneel" and elapsed >= KNEEL_MS:
        _stage(gate, "vow", now)
        queue_dialogue(game_state, TYPE, "You're as strong as ever. And as ever, I will try to stop you.")
    elif phase == "vow" and _queue_clear(game_state):
        _stage(gate, "rise", now)
    elif phase == "rise" and elapsed >= RISE_MS:
        _stage(gate, "draw", now)
        enemy.health = enemy.max_health
    elif phase == "draw" and elapsed >= DRAW_MS:
        enemy.second_phase_announced = True
        enemy.phase_transition_started_at = now
        enemy.penitent_actions = 0
        gate["next_feint_at"] = 0
        _open_second_phase_with_throw(game_state, enemy, now)
    elif phase == "throw":
        throw = gate["throw"]
        dialogue = throw.get("dialogue")
        if dialogue == "pending":
            if _queue_clear(game_state):
                throw["dialogue"] = "done"
                gate["started_at"] = now - GRAB_HOLD_MS
            return
        if dialogue is None and elapsed >= GRAB_HOLD_MS:
            throw["dialogue"] = "pending"
            queue_dialogue(game_state, TYPE, "Aren't you tired of dying? Start remembering already!")
            return
        if elapsed >= GRAB_RELEASE_MS:
            floor.player_column, floor.player_row = throw["destination"]
        if elapsed >= GRAB_MS + GET_UP_MS:
            gate.pop("throw", None)
            _stage(gate, "second", now)
    elif phase == "farewell" and _queue_clear(game_state):
        _stage(gate, "dying", now)
        enemy.death_animation_started_at = now
    elif phase == "dying" and elapsed >= DEATH_MS:
        _stage(gate, "complete", now)
        enemy.behavior_state = EnemyBehaviorState.DEAD
        _register_exit(game_state, enemy, now)
