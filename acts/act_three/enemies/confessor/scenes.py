from acts.act_three.enemies.confessor.geometry import apply_map, cells, distance, neighbors, retreat_hazards, route
from acts.act_three.enemies.confessor.settings import LINES, PRISONER_RELEASE_MS, SCENE_DURATION
from game.combat_log import add_log_message
from game.dialogue import hold_dialogue
from game.events import GameEvent, GameEventType
from game.state import EnemyBehaviorState


def cinematic_active(floor):
    encounter = floor.confessor_encounter
    return encounter is not None and encounter["scene"] is not None


def begin(game_state, scene, now):
    encounter = game_state.floor.confessor_encounter
    enemy = encounter["enemy"]
    encounter.update(scene=scene, elapsed=0, updated_at=now, pending=None)
    enemy.attack_targets = []
    enemy.prepared_attack_mode = None
    if scene in ("chains", "obscure", "resist", "recapture"):
        encounter["cast_effect"] = {"at": now, "kind": scene}
    if scene in ("chains", "obscure", "resist", "recapture"):
        encounter["completed"].add(scene)
    if scene == "chains":
        encounter["prisoner"] = "prisoner_chain_prepare"
        from acts.act_three.enemies.confessor.hazards import schedule

        schedule(game_state, "fractures")
    elif scene == "chain_pull":
        encounter["prisoner"] = "prisoner_chain_pull"
    elif scene == "obscure":
        encounter["prisoner"] = "prisoner_obscure_enter"
        encounter["storm"] = 0.3
        from acts.act_three.enemies.confessor.hazards import schedule

        schedule(game_state, "darkness")
    elif scene in ("resist", "recapture"):
        encounter["prisoner"] = "prisoner_resist"
        encounter["rush_origin"] = (enemy.column, enemy.row)
        retreat_hazards(game_state.floor)
    encounter["prisoner_at"] = now
    if scene in LINES:
        add_log_message(game_state.combat_log, LINES[scene], category="warning")


def _detach(game_state, now):
    floor = game_state.floor
    encounter = floor.confessor_encounter
    enemy = encounter["enemy"]
    x, y = encounter["home"]
    destination = (x, y + 1)
    occupied = {(item.column, item.row) for item in floor.enemies if item is not enemy and item.health > 0}
    available = cells(encounter) - encounter["fractures"] - occupied - {encounter["home"]}
    hero = floor.player_column, floor.player_row
    if hero == destination:
        safe = available - {destination} - encounter["darkness"]
        path = route(available, hero, safe, encounter["barriers"])
        if not path:
            path = route(available, hero, available - {destination}, encounter["barriers"])
        landing = path[1] if len(path) > 1 else hero
        if landing == hero:
            landing = min(available - {destination}, key=lambda cell: (distance(cell, hero), cell))
        floor.player_column, floor.player_row = landing
        game_state.player.movement_origin = hero
        game_state.player.movement_animation_started_at = now
        game_state.emit(GameEvent(type=GameEventType.MOVE, actor="hero", origin=hero,
                                  destination=landing, data={"kind": "confessor_displace"}))
    if destination not in available:
        encounter["fractures"].discard(destination)
    enemy.column, enemy.row = destination
    enemy.footprint_height = 1
    enemy.movement_origin = None
    enemy.is_immobile = False
    enemy.is_active = True
    enemy.is_aggro = True
    enemy.behavior_state = EnemyBehaviorState.CHASING
    encounter["phase"] = "combat"
    apply_map(floor)


def _capture(game_state):
    floor = game_state.floor
    encounter = floor.confessor_encounter
    enemy = encounter["enemy"]
    enemy.column, enemy.row = encounter["home"][0], encounter["home"][1] - 1
    enemy.footprint_height = 2
    enemy.movement_origin = None
    enemy.is_immobile = True
    encounter["phase"] = "capture"
    encounter["capture_round"] += 1
    encounter["prisoner"] = "prisoner_idle"
    encounter["capture_damage"] = 0
    attacks = 3 if encounter["capture_round"] == 1 else 4
    average_damage = max(5, (game_state.player.damage_min + game_state.player.damage_max) / 2)
    health_floor = round(enemy.max_health * 0.20) if encounter["capture_round"] == 1 else 1
    encounter["capture_required"] = min(round(average_damage * attacks), max(1, enemy.health - health_floor))
    allowed = cells(encounter) - encounter["fractures"] - {encounter["home"]}
    hero = floor.player_column, floor.player_row
    path = route(allowed, hero, set(neighbors(encounter["home"])) & allowed, encounter["barriers"])
    budget = max(0, len(path) - 1) + attacks + 2
    encounter["capture_turns"] = budget
    encounter["capture_total"] = budget
    add_log_message(game_state.combat_log,
                    f"Break its concentration: deal {encounter['capture_required']} damage within {budget} turns!",
                    category="warning")
    apply_map(floor)


def finish(game_state, now):
    encounter = game_state.floor.confessor_encounter
    scene = encounter["scene"]
    encounter["scene"] = None
    game_state.dialogue.start = -1
    game_state.dialogue.end = -1
    if scene == "warning":
        encounter["phase"] = "warned"
    elif scene == "chain_pull":
        from acts.act_three.enemies.confessor.hazards import release_fractures

        release_fractures(game_state)
        encounter["prisoner"] = "prisoner_obscure_idle" if "obscure" in encounter["completed"] else "prisoner_idle"
    elif scene == "separate":
        _detach(game_state, now)
    elif scene in ("resist", "recapture"):
        _capture(game_state)
    elif scene == "release":
        _detach(game_state, now)
        success = encounter["release_success"]
        encounter["enemy"].stun_turns = 2 if success else 0
        encounter["recovery"] = 1
        encounter["prisoner"] = "prisoner_idle" if success else "prisoner_obscure_idle"
        if success:
            retreat_hazards(game_state.floor)
        else:
            encounter["severity"] = encounter["capture_round"]
            from acts.act_three.enemies.confessor.hazards import schedule

            schedule(game_state, "fractures")
            encounter["failed_darkness_pending"] = True
        if encounter["death_pending"]:
            enemy = encounter["enemy"]
            enemy.health = 0
            from systems.player_combat import resolve_enemy_defeat

            enemy.behavior_state = EnemyBehaviorState.DEAD
            game_state.emit(GameEvent(type=GameEventType.DEATH, actor=enemy.name,
                                      destination=(enemy.column, enemy.row), data={"enemy_type": "confessor"}))
            resolve_enemy_defeat(game_state, enemy)
    elif scene == "death":
        encounter["phase"] = "complete"
        encounter["prisoner"] = "prisoner_release"
        encounter["prisoner_at"] = now - PRISONER_RELEASE_MS
        encounter["prisoner_released"] = True
        encounter["fractures"] = set()
        encounter["darkness"] = set()
        encounter["storm"] = 0.0
        encounter.pop("fracture_release", None)
        apply_map(game_state.floor)
    elif scene == "obscure":
        encounter["prisoner"] = "prisoner_obscure_idle"


def advance(game_state, now):
    floor = game_state.floor
    encounter = floor.confessor_encounter
    if encounter is None:
        return
    enemy = encounter["enemy"]
    if enemy.health <= 0 and encounter["phase"] not in ("dying", "complete"):
        encounter.update(phase="dying", hazard_pending=None, storm=0.0,
                         prisoner="prisoner_idle", cast_effect=None)
        encounter.pop("fracture_release", None)
        begin(game_state, "death", now)
        enemy.death_animation_started_at = now
        apply_map(floor)
    if encounter["pending"] and not encounter["scene"]:
        begin(game_state, encounter["pending"], now)
    if encounter["phase"] == "combat" and not encounter["scene"]:
        from acts.act_three.enemies.confessor.settings import THRESHOLDS

        for fraction, next_scene in THRESHOLDS:
            if next_scene not in encounter["completed"]:
                if enemy.health <= round(enemy.max_health * fraction):
                    begin(game_state, next_scene, now)
                break
    hero = floor.player_column, floor.player_row
    proximity = distance(hero, encounter["home"])
    if not encounter["scene"]:
        if encounter["phase"] == "torment" and proximity <= 5:
            begin(game_state, "warning", now)
        elif encounter["phase"] == "warned" and proximity <= 3:
            begin(game_state, "separate", now)
        if encounter["prisoner"] == "prisoner_chain_pull" and now - encounter["prisoner_at"] > 950:
            encounter["prisoner"] = "prisoner_obscure_idle" if "obscure" in encounter["completed"] else "prisoner_idle"
        return
    scene = encounter["scene"]
    encounter["elapsed"] += max(0, min(50, now - encounter["updated_at"]))
    encounter["updated_at"] = now
    elapsed = encounter["elapsed"]
    if scene == "chain_pull" and elapsed >= 450:
        from acts.act_three.enemies.confessor.hazards import release_fractures

        release_fractures(game_state)
    if scene in LINES and scene != "recapture":
        encounter["elapsed"] = hold_dialogue(game_state, f"confessor:{scene}", elapsed,
                                            ((200, 201, LINES[scene]),))
    if encounter["elapsed"] >= SCENE_DURATION[scene]:
        finish(game_state, now)
