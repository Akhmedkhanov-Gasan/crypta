from acts.act_three.enemies.confessor.settings import CONFIG
from acts.act_three.room_generation import attach_act_three_passages


def prepare_arena(floor, floor_index, floor_count):
    home = floor.pop("confessor_position", None)
    if home is None:
        raise ValueError("Confessor arena requires a prisoner+confessor marker")
    entrance = next(item for item in floor["connectors"] if item["name"] == "exit_south")
    entrance.update(name="exit_up", direction="south")
    x, y = entrance["position"]
    floor["player_start"] = (x, y - 1)
    floor["stairs"] = (-100, -100)
    floor["presentation_act"] = 3
    from acts.act_three.hidden_passages.world import prepare_passage

    prepare_passage(floor, "confessor")
    floor["enemies"] = [{"type": "confessor", "position": home, "boss_group": False, "config": CONFIG}]
    floor["confessor_encounter"] = {
        "home": home, "base_map": tuple(floor["map"]), "barriers": set(floor["barriers"]), "phase": "torment",
        "scene": None, "elapsed": 0, "updated_at": -1, "completed": set(),
        "pending": None, "fractures": set(), "darkness": set(),
        "hazard_pending": None, "prisoner": "prisoner_idle", "prisoner_at": -1,
        "severity": 0, "turn": 0, "attack_count": 0, "recovery": 0,
        "direction": "down", "capture_round": 0, "capture_damage": 0,
        "capture_required": 0, "capture_turns": 0, "capture_total": 0,
        "release_success": False, "death_pending": False, "storm": 0.0,
        "impact": None, "enemy": None,
    }
    attach_act_three_passages(floor, floor_index, floor_count)
    for passage in floor["passages"]:
        passage["requires_clear"] = True
    return floor


def initialize(floor):
    encounter = floor.confessor_encounter
    enemy = next(enemy for enemy in floor.enemies if enemy.type == "confessor")
    encounter["enemy"] = enemy
    enemy.confessor = encounter
    enemy.is_active = False
    enemy.row = encounter["home"][1] - 1
    enemy.footprint_height = 2
