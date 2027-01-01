from acts.act_three.crate_generation import populate_act_three_crates
from acts.act_three.enemies.generation import (
    populate_act_three_enemies,
)
from acts.act_three.room_generation import (
    attach_act_three_passages,
    generate_tmx_room_floor,
    generate_tmx_sequence_floor,
)
from acts.act_three.tmx_loader import load_tmx_floor
from acts.act_three.layout_generation import generate_room_layout
from acts.act_three.mining.generation import populate_act_three_ores
from acts.act_three.npc_generation import place_random_npc, place_random_trader
from acts.act_three.bloody_altar.generation import place_random_altar


def build_act_three_floor(
    config,
    floor_index,
    floor_count,
):
    if config.get("exit_map_path"):
        from acts.act_three.trials.catalog import trial_map_path

        for _ in range(12 if any(config.get(key) for key in ("random_trader", "random_rune_master", "random_bloody_altar")) else 1):
            floor = generate_room_layout(
                config,
                trial_map_path(config.get("trial_subclass")) if config.get("trial_room") else None,
            )
            try:
                if config.get("random_trader"):
                    place_random_trader(floor)
                if config.get("random_rune_master"):
                    place_random_npc(floor, "rune_master")
                if config.get("random_bloody_altar"):
                    place_random_altar(floor)
            except ValueError:
                continue
            break
        else:
            raise ValueError("Cannot place the required Act Three NPCs and altar after 12 layouts.")
    elif config.get("tmx_room_sequence"):
        from acts.act_three.trials.catalog import TRIAL_MAPS, trial_map_path

        sequence = tuple(
            trial_map_path(config.get("trial_subclass"))
            if path == TRIAL_MAPS["assassin"] else path
            for path in config["tmx_room_sequence"]
        )
        floor = generate_tmx_sequence_floor(
            sequence
        )
    elif config.get("room_template_directory"):
        floor = generate_tmx_room_floor(
            config["map_path"],
            config["room_template_directory"],
            config.get("generated_piece_count", 2),
        )
    elif config.get("map_path"):
        floor = load_tmx_floor(
            config["map_path"]
        )
    else:
        raise ValueError(
            "Act Three floor requires a TMX source"
        )

    if config.get("confessor_arena"):
        from acts.act_three.enemies.confessor.generation import prepare_arena

        return prepare_arena(floor, floor_index, floor_count)

    if config.get("hidden_passage_room"):
        from acts.act_three.hidden_passages.world import prepare_refuge

        return prepare_refuge(floor)

    from acts.act_three.secrets.generation import attach_secret_rooms

    floor = attach_secret_rooms(floor)
    attach_act_three_passages(
        floor,
        floor_index,
        floor_count,
    )
    floor["presentation_act"] = config.get("presentation_act", config["act"])

    if config.get("random_trader") and not any(npc["type"] == "trader" for npc in floor.get("npcs", [])):
        place_random_trader(floor)
    if config.get("random_rune_master") and not any(npc["type"] == "rune_master" for npc in floor.get("npcs", [])):
        place_random_npc(floor, "rune_master")
    if config.get("random_bloody_altar"):
        place_random_altar(floor)
    populate_act_three_enemies(floor, config["act_floor"])
    from acts.act_three.chest_generation import populate_act_three_chests

    populate_act_three_chests(floor, config["act_floor"], mimic_count=config.get("mimic_count", 0))
    populate_act_three_crates(floor)
    populate_act_three_ores(floor, config["act_floor"])
    if any(item["name"] == "secret_passage" or item["name"].startswith("secret_passage_") for item in floor.get("connectors", ())):
        from acts.act_three.hidden_passages.world import prepare_passage

        prepare_passage(floor, f"floor:{floor_index}")
    return floor
