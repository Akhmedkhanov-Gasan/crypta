from collections import deque
import random

import pygame

from acts.act_three.enemies.penitent_blade.encounter import CLONE_ATTACKS, KNEEL_MS, RISE_MS, can_fight, inside, occupied_arena_cells
from acts.act_three.enemies.penitent_blade.settings import LONG_THRUST, SCATTER_CUT, SIDESTEP_CUT
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState
from logic import can_move_between
from systems.enemy_ai.common import move_toward_player, prepare_enemy_attack
from systems.player_abilities import resolve_archer_barrage_zone_entry


STEPS = {(1, 0): "right", (-1, 0): "left", (0, 1): "down", (0, -1): "up"}
FIRST_ATTACKS = ("penitent_cut", "penitent_lunge")
SECOND_ATTACKS = ("penitent_combo", "penitent_verdict")
ONSLAUGHT_WAVES = (1, 2)
EXPOSED_TURNS = 2
RECOVERY_TURNS = 2
ONSLAUGHT_COOLDOWN = 6


def _distance(start, end):
    return abs(start[0] - end[0]) + abs(start[1] - end[1])


def _heading(origin, target):
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    return (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy >= 0 else -1)


def _step_open(floor, start, target, blocked):
    gate = floor.penitent_gate
    return (target not in blocked and (gate is None or inside(gate, target))
            and can_move_between(floor.map, *start, *target, floor.barriers))


def _routes(floor, origin, blocked, limit):
    routes = {origin: 0}
    pending = deque([origin])
    while pending:
        cell = pending.popleft()
        distance = routes[cell] + 1
        if distance > limit:
            continue
        for dx, dy in STEPS:
            target = cell[0] + dx, cell[1] + dy
            if target not in routes and _step_open(floor, cell, target, blocked):
                routes[target] = distance
                pending.append(target)
    return routes


def _attack_cells(floor, origin, heading, mode, blocked):
    dx, dy = heading
    reach = {
        "penitent_cut": 2, "penitent_lunge": 3, LONG_THRUST: 3, SCATTER_CUT: 3,
        "penitent_combo": 3, "penitent_verdict": 4,
    }[mode]
    first_hit = 2 if mode == LONG_THRUST else 1
    side = {(1, 0): 1, (-1, 0): -1, (0, 1): -1, (0, -1): 1}[heading]
    flare = {
        "penitent_cut": {1: (side,)}, "penitent_combo": {1: (-side,), 2: (side,), 3: (side,)},
        SCATTER_CUT: {1: (-1, 1), 2: (-1, 1), 3: (-1, 1)},
    }.get(mode, {})
    cells = []
    previous = origin
    for index in range(1, reach + 1):
        cell = origin[0] + dx * index, origin[1] + dy * index
        if not _step_open(floor, previous, cell, blocked):
            break
        if index >= first_hit:
            cells.append(cell)
        for sign in flare.get(index, ()):
            flank = cell[0] - sign * dy, cell[1] + sign * dx
            if _step_open(floor, cell, flank, blocked):
                cells.append(flank)
        previous = cell
    return cells


def _reposition(game_state, enemy, destination, path_length):
    origin = enemy.column, enemy.row
    if destination == origin:
        return
    enemy.column, enemy.row = destination
    enemy.penitent_direction = STEPS[_heading(origin, destination)]
    blink = path_length > 1 or enemy.second_phase_announced
    enemy.penitent_blink_started_at = pygame.time.get_ticks() if blink else -1
    game_state.emit(GameEvent(type=GameEventType.MOVE, actor=enemy.name, origin=origin,
                              destination=destination, data={"kind": "penitent_blink"} if blink else {}))
    resolve_archer_barrage_zone_entry(game_state, enemy, origin)


def _prepare(game_state, enemy, mode, heading, targets):
    enemy.penitent_actions += 1
    enemy.last_attack_mode = mode
    enemy.penitent_direction = STEPS[heading]
    enemy.prepared_attack_target = "hero"
    enemy.attack_telegraph_visible_at = pygame.time.get_ticks()
    prepare_enemy_attack(game_state, enemy, targets, mode)


def _prepare_sidestep_cut(game_state, enemy, hero, blocked):
    floor = game_state.floor
    origin = enemy.column, enemy.row
    if not _step_open(floor, origin, hero, blocked):
        return False
    heading = hero[0] - origin[0], hero[1] - origin[1]
    dx, dy = heading
    options = []
    for sx, sy in ((-dy, dx), (dy, -dx)):
        destination = origin[0] + sx, origin[1] + sy
        flank = hero[0] + sx, hero[1] + sy
        if (_step_open(floor, origin, destination, blocked) and _step_open(floor, destination, flank, blocked)
                and _step_open(floor, flank, hero, blocked)):
            options.append((destination, flank))
    if not options:
        return False
    destination, flank = random.choice(options)
    _reposition(game_state, enemy, destination, 1)
    if enemy.health > 0 and can_fight(floor, enemy):
        _prepare(game_state, enemy, SIDESTEP_CUT, heading, [flank, hero])
        floor.penitent_gate["next_sidestep_cut_at"] = enemy.penitent_actions + random.randint(3, 5)
    return True


def _prepare_scatter_cut(game_state, enemy, hero, blocked):
    floor = game_state.floor
    origin = enemy.column, enemy.row
    heading = _heading(origin, hero)
    candidates = _attack_cells(floor, origin, heading, SCATTER_CUT, blocked)
    if hero not in candidates:
        return False
    exits = [cell for cell in _routes(floor, hero, blocked | {origin}, 1) if cell != hero]
    if not exits:
        return False
    safe = random.choice([cell for cell in exits if cell in candidates] or exits)
    options = [cell for cell in candidates if cell not in (hero, safe)]
    if len(options) < 2:
        return False
    count = min(len(options), random.randint(2, 5))
    targets = [hero, *random.sample(options, count)]
    _prepare(game_state, enemy, SCATTER_CUT, heading, targets)
    floor.penitent_gate["next_scatter_cut_at"] = enemy.penitent_actions + random.randint(4, 7)
    return True


def _prepare_feint(game_state, enemy, hero, blocked):
    floor = game_state.floor
    gate = floor.penitent_gate
    origin = enemy.column, enemy.row
    escape_routes = _routes(floor, hero, blocked - {hero}, 2)
    options = [cell for cell in escape_routes if cell != hero]
    if len(options) < 2:
        return False
    random.shuffle(options)
    options.sort(key=escape_routes.get)
    targets = [hero, *options[:2]]
    random.shuffle(targets)
    gate["feint"] = {"strikes": _clone_strikes(floor, targets, blocked - {origin}), "real": random.choice(targets)}
    _prepare(game_state, enemy, "penitent_feint", _heading(origin, hero), targets)
    gate["next_feint_at"] = enemy.penitent_actions + random.randint(4, 6)
    return True


def _clone_strikes(floor, targets, blocked):
    reserved = set(targets)
    strikes = []
    for index, target in enumerate(targets):
        candidates = []
        for dx, dy in STEPS:
            source = target[0] - dx, target[1] - dy
            if _step_open(floor, target, source, blocked):
                candidates.append((source, STEPS[(dx, dy)]))
        if candidates:
            random.shuffle(candidates)
            source, direction = min(candidates, key=lambda choice: choice[0] in reserved)
        else:
            dx, dy = tuple(STEPS)[index % len(STEPS)]
            source, direction = (target[0] - dx * .44, target[1] - dy * .44), STEPS[(dx, dy)]
        reserved.add(source)
        strikes.append((source, target, direction))
    return strikes


def real_attack_cells(floor, mode, cells):
    gate = floor.penitent_gate
    if gate is not None:
        if mode == "penitent_feint":
            plan = gate.get("feint")
            return (tuple(plan["real"]),) if plan else ()
        if mode == "penitent_onslaught":
            plan = gate.get("onslaught", {})
            if plan.get("exposed", plan.get("anchored")):
                return tuple(tuple(cell) for cell in plan["damage_cells"])
    return cells


def _prepare_blind_attack(game_state, enemy, blocked):
    floor = game_state.floor
    origin = enemy.column, enemy.row
    modes = SECOND_ATTACKS if enemy.second_phase_announced else FIRST_ATTACKS
    options = []
    for heading in STEPS:
        for mode in modes:
            targets = _attack_cells(floor, origin, heading, mode, blocked)
            if targets:
                options.append((heading, mode, targets))
    if options:
        other_directions = [option for option in options if STEPS[option[0]] != enemy.penitent_direction]
        heading, mode, targets = random.choice(other_directions or options)
        _prepare(game_state, enemy, mode, heading, targets)


def _prepare_onslaught(game_state, enemy, blocked, focus):
    floor = game_state.floor
    gate = floor.penitent_gate
    cycle = gate["onslaught_cycle"]
    exposed = cycle["stage"] == "exposed"
    origin = enemy.column, enemy.row
    available = set(_routes(floor, origin, blocked, 9)) - {origin}
    safe = None
    wave_size = random.randint(8, 14)
    if focus is not None and focus in available:
        local = set(_routes(floor, focus, blocked | {origin}, 2)) & available
        exits = [cell for cell in sorted(local) if _distance(cell, focus) == 1]
        if exits:
            safe = random.choice(exits)
            local.discard(safe)
            available.discard(safe)
        local.discard(focus)
        targets = [focus, *random.sample(sorted(local), min(len(local), random.randint(1, 6)))]
    else:
        targets = []
    rest = sorted(available - set(targets))
    targets.extend(random.sample(rest, min(len(rest), wave_size - len(targets))))
    random.shuffle(targets)
    if not targets and not exposed:
        return
    heading = _heading(origin, focus or (targets[0] if targets else origin))
    plan = {"strikes": _clone_strikes(floor, targets, blocked | {origin}), "exposed": exposed}
    if exposed:
        directions = (heading, *(direction for direction in STEPS if direction != heading))
        swings = [(direction, _attack_cells(floor, origin, direction, "penitent_combo", blocked)) for direction in directions]
        heading, damage_cells = next((swing for swing in swings if focus in swing[1]), (heading, swings[0][1]))
        if not damage_cells:
            heading, damage_cells = next((swing for swing in swings if swing[1]), (heading, []))
        others = [cell for cell in damage_cells if cell not in (focus, safe)]
        damage_cells = ([focus] if focus in damage_cells else []) + random.sample(others, min(len(others), 2))
        if "standing" not in cycle:
            anchors = {source: direction for source, _, direction in plan["strikes"]
                       if source[0] == int(source[0]) and source[1] == int(source[1]) and source not in (origin, focus)}
            candidates = list(anchors.items())
            cycle["standing"] = random.sample(candidates, min(len(candidates), random.choice((0, 1, 1, 2))))
        plan.update(damage_cells=damage_cells, standing=cycle["standing"])
        targets = list(dict.fromkeys([*targets, *damage_cells]))
    gate["onslaught"] = plan
    _prepare(game_state, enemy, "penitent_onslaught", heading, targets)


def _interrupt_onslaught(gate, enemy):
    gate["onslaught_cycle"] = {"stage": "kneeling", "remaining": RECOVERY_TURNS, "started_at": pygame.time.get_ticks()}
    gate.pop("onslaught", None)
    gate.pop("strike_trails", None)
    enemy.attack_targets = []
    enemy.prepared_attack_mode = None
    enemy.attack_windup_turns_remaining = 0
    enemy.attack_effect_positions = ()
    enemy.attack_animation_started_at = -1
    enemy.penitent_blink_started_at = -1
    enemy.movement_origin = None
    enemy.behavior_state = EnemyBehaviorState.IDLE


def advance_pressure_animation(gate, enemy, now):
    cycle = gate.get("onslaught_cycle", {})
    stage = cycle.get("stage")
    if stage == "recovery" and "started_at" not in cycle:
        cycle.update(stage="exposed", remaining=EXPOSED_TURNS, pause_at=random.randint(1, EXPOSED_TURNS))
        return
    if stage not in ("kneeling", "rising"):
        return
    if now < cycle["started_at"]:
        cycle["started_at"] = now
    elapsed = now - cycle["started_at"]
    if stage == "kneeling" and elapsed >= KNEEL_MS:
        cycle.update(stage="recovery")
    elif stage == "rising" and elapsed >= RISE_MS:
        cycle.update(stage="cooldown", remaining=ONSLAUGHT_COOLDOWN)
        gate["next_feint_at"] = enemy.penitent_actions + 2


def advance_pressure_turn(game_state, enemy):
    gate = game_state.floor.penitent_gate
    cycle = gate.get("onslaught_cycle") if gate else None
    if cycle is None:
        return False
    stage = cycle["stage"]
    if stage in ("mobile", "exposed") and any(
        event.type is GameEventType.HIT and event.target == enemy.name and event.amount and event.amount > 0
        and event.actor in ("hero", "familiar", "phantom", "greater_manifestation") for event in game_state.events
    ):
        _interrupt_onslaught(gate, enemy)
        add_log_message(game_state.combat_log, "The Penitent Blade falters and his doubles disperse.", category="enemy_attack")
        return True
    if stage in ("kneeling", "rising"):
        return True
    if stage == "recovery":
        cycle["remaining"] -= 1
        if not cycle["remaining"]:
            cycle.update(stage="rising", started_at=pygame.time.get_ticks())
        return True
    if stage == "cooldown":
        if cycle["remaining"]:
            cycle["remaining"] -= 1
        else:
            gate.pop("onslaught_cycle", None)
    return False


def continue_pressure_attack(game_state, enemy, attack_mode, blocked):
    gate = game_state.floor.penitent_gate
    cycle = gate.get("onslaught_cycle") if gate else None
    if attack_mode == "penitent_onslaught" and cycle and cycle["stage"] in ("mobile", "exposed"):
        cycle["waves_completed"] = cycle.get("waves_completed", 0) + 1
        cycle["remaining"] -= 1
        if not cycle["remaining"]:
            if cycle["stage"] == "exposed":
                pause_at = 1 if cycle.get("paused_last_wave") else random.randint(1, EXPOSED_TURNS)
                cycle.update(remaining=EXPOSED_TURNS, pause_at=pause_at)
                cycle.pop("standing", None)
            else:
                cycle.update(stage="exposed", remaining=EXPOSED_TURNS)
                if "pause_at" not in cycle:
                    cycle["pause_at"] = random.randint(1, EXPOSED_TURNS)
    prepare_pressure_attack(game_state, enemy, blocked)


def prepare_pressure_attack(game_state, enemy, blocked):
    floor = game_state.floor
    gate = floor.penitent_gate
    hero = floor.player_column, floor.player_row
    if gate is None or not inside(gate, hero):
        return False
    enraged = enemy.second_phase_announced and (gate.get("enraged") or enemy.health * 2 <= enemy.max_health)
    hidden = game_state.player.invisibility_turns > 0
    if not enraged and not hidden:
        return False
    if enraged and not gate.get("enraged"):
        gate["enraged"] = True
        add_log_message(game_state.combat_log, "The Penitent Blade's afterimages break into a frenzy.", category="warning")
    cycle = gate.get("onslaught_cycle")
    if enraged and cycle is None:
        cycle = gate["onslaught_cycle"] = {
            "stage": "mobile", "remaining": random.choice(ONSLAUGHT_WAVES),
            "pause_at": random.randint(1, EXPOSED_TURNS),
        }
    exposed = cycle is not None and cycle["stage"] == "exposed"
    if exposed and cycle.get("pause_at") == cycle["remaining"]:
        cycle.pop("pause_at")
        cycle["paused_last_wave"] = True
        enemy.penitent_blink_started_at = -1
        enemy.movement_origin = None
        _prepare_onslaught(game_state, enemy, blocked, None if hidden else hero)
        return True
    if cycle and cycle["stage"] in ("kneeling", "recovery", "rising"):
        return True
    if cycle and cycle["stage"] == "cooldown":
        if not hidden:
            return False
        enraged = False
    origin = enemy.column, enemy.row
    occupied = (occupied_arena_cells(game_state) | blocked | {hero}) - {origin}
    limit = 4 if enraged else 3 if enemy.second_phase_announced else random.choice((1, 1, 2))
    routes = _routes(floor, origin, occupied, limit)
    choices = sorted(set(routes) - {origin})
    if choices:
        previous = tuple(gate.get("search_previous", origin))
        candidates = [cell for cell in choices if cell != previous]
        if limit > 1:
            candidates = [cell for cell in candidates if routes[cell] > 1] or candidates
        before_pause = enraged and cycle["remaining"] == 1 and cycle.get("pause_at") == EXPOSED_TURNS
        if (exposed or before_pause) and not hidden:
            within_reach = _routes(floor, hero, occupied - {hero}, 3)
            close = [cell for cell in choices if cell in within_reach]
            candidates = [cell for cell in close if within_reach[cell] <= 2] or close or candidates
            candidates = [cell for cell in candidates if cell != previous] or candidates
        destination = random.choice(candidates or choices)
        _reposition(game_state, enemy, destination, routes[destination])
        gate["search_previous"] = origin
    if enemy.health > 0 and can_fight(floor, enemy):
        if enraged:
            cycle["paused_last_wave"] = False
            _prepare_onslaught(game_state, enemy, blocked, None if hidden else hero)
        else:
            _prepare_blind_attack(game_state, enemy, blocked)
    return True


def take_penitent_turn(game_state, enemy, occupied_positions, attack_blocking_positions, hazard_costs):
    floor = game_state.floor
    gate = floor.penitent_gate
    hero = floor.player_column, floor.player_row
    if gate is not None and not inside(gate, hero):
        return
    enemy.is_aggro = True
    enemy.behavior_state = EnemyBehaviorState.CHASING
    second_phase = enemy.second_phase_announced
    origin = enemy.column, enemy.row
    blocked = set(attack_blocking_positions)
    if prepare_pressure_attack(game_state, enemy, blocked):
        return
    occupied = (set(occupied_positions) | blocked | {hero}) - {origin}
    late_first = not second_phase and gate is not None and enemy.health * 2 <= enemy.max_health
    distance = _distance(origin, hero)
    if late_first and distance == 1 and enemy.penitent_actions >= gate.get("next_sidestep_cut_at", 0):
        if _prepare_sidestep_cut(game_state, enemy, hero, occupied - {hero}):
            return
    if not second_phase and gate is not None and enemy.penitent_actions >= gate.get("next_scatter_cut_at", 2):
        if _prepare_scatter_cut(game_state, enemy, hero, occupied - {hero}):
            return
    blink_ready = second_phase or gate is not None and enemy.penitent_actions >= gate.get("next_first_blink_at", 2)
    routes = _routes(floor, origin, occupied, 3 if second_phase else 2 if blink_ready else 1)

    if second_phase and gate is not None and not gate.get("onslaught_cycle"):
        count = enemy.penitent_actions
        if count >= gate.get("next_feint_at", 0) and _distance(origin, hero) <= 5:
            if _prepare_feint(game_state, enemy, hero, occupied):
                return

    modes = SECOND_ATTACKS if second_phase else FIRST_ATTACKS
    thrust_ready = (late_first and distance > 1
                    and enemy.penitent_actions >= gate.get("next_long_thrust_at", 0))
    thrust_blocked = occupied - {hero}
    thrusts = []
    options = []
    for destination, steps in routes.items():
        if thrust_ready:
            heading = _heading(destination, hero)
            targets = _attack_cells(floor, destination, heading, LONG_THRUST, thrust_blocked)
            if hero in targets:
                thrusts.append((destination, steps, heading, LONG_THRUST, targets))
        for heading in STEPS:
            for mode in modes:
                targets = _attack_cells(floor, destination, heading, mode, blocked)
                if hero in targets:
                    options.append((destination, steps, heading, mode, targets))
    if thrusts or options:
        mobile = [option for option in options if option[1] > 0]
        if blink_ready and not second_phase:
            mobile = [option for option in mobile if option[1] == 2] or mobile
        if thrusts:
            destination, steps, heading, mode, targets = min(thrusts, key=lambda option: option[1])
        else:
            destination, steps, heading, mode, targets = max(mobile or options, key=lambda option: (
                2 * (option[3] != enemy.last_attack_mode) + 2 * (STEPS[option[2]] != enemy.penitent_direction)
                + option[1] * .5 + random.random() * 4
            ))
        _reposition(game_state, enemy, destination, steps)
        if gate is not None and not second_phase and steps > 1:
            gate["next_first_blink_at"] = enemy.penitent_actions + 3
        if enemy.health > 0 and can_fight(floor, enemy):
            _prepare(game_state, enemy, mode, heading, targets)
            if mode == LONG_THRUST:
                gate["next_long_thrust_at"] = enemy.penitent_actions + random.randint(4, 6)
        return

    closer = [cell for cell in routes if _distance(cell, hero) < distance]
    if closer:
        destination = min(closer, key=lambda cell: (_distance(cell, hero), random.random()))
        _reposition(game_state, enemy, destination, routes[destination])
        if gate is not None and not second_phase and routes[destination] > 1:
            gate["next_first_blink_at"] = enemy.penitent_actions + 3
    else:
        move_toward_player(game_state, enemy, occupied_positions, hazard_costs)
        destination = enemy.column, enemy.row
        if destination != origin:
            enemy.penitent_direction = STEPS[_heading(origin, destination)]


def record_strike(game_state, enemy, mode, targets):
    gate = game_state.floor.penitent_gate
    if gate is None:
        return
    now = pygame.time.get_ticks()
    trails = [trail for trail in gate.get("strike_trails", ()) if 0 <= now - trail["started_at"] < 1100]
    trails.append({
        "started_at": now, "origin": (enemy.column, enemy.row), "direction": enemy.penitent_direction,
        "mode": mode, "targets": tuple(targets), "second": enemy.second_phase_announced,
        "clone_plan": gate.get("feint" if mode == "penitent_feint" else "onslaught")
        if mode in CLONE_ATTACKS else None,
    })
    gate["strike_trails"] = trails[-2:]
