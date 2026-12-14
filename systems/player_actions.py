from acts.act_one.warden_intro import begin_warden_intro
from acts.act_two.enemies.oracle.gate import oracle_gate_allows_entry
from acts.ground_items import (
    collect_act_one_potions,
    collect_ground_gold,
)
from game.combat_log import add_log_message
from game.events import GameEvent, GameEventType
from game.healing import heal_player, healing_is_blocked
from systems.mimic import awaken_mimic
from acts.act_two.bloody_altar import (
    adjusted_consumable_healing,
    healing_consumables_are_blocked,
)
from acts.act_two.consumables import (
    FIRE_BOMB,
    HEALING_SCROLL,
    KEY,
    POTION,
    SCROLLS,
    SCROLL_OF_ARCANE_IMPULSE,
    SCROLL_OF_BINDING,
    SCROLL_OF_STONEFLESH,
    consume_act_two_potion,
    consume_act_two_key,
    get_act_two_consumable_slots,
)
from game.state import (
    ChestState,
    EnemyBehaviorState,
    GameState,
    RoomState,
)
from acts.act_one.settings import ACT_ONE_FLOOR_UPGRADE_REWARD
from levels import FLOOR_CONFIGS
from logic import can_player_move_between
from settings import POTION_HEALING


def try_use_potion(
    game_state: GameState,
    slot_index: int | None = None,
    *,
    healing_amount: int = POTION_HEALING,
) -> bool:
    player = game_state.player
    act_number = game_state.floor.presentation_act
    if act_number in (2, 3):
        slots = get_act_two_consumable_slots(player)
        potion_is_available = (
            any(item == POTION for item in slots)
            if slot_index is None
            else (
                0 <= slot_index < len(slots)
                and slots[slot_index] == POTION
            )
        )
    else:
        potion_is_available = player.potion_count > 0

    if not potion_is_available:
        return False

    if healing_is_blocked(player):
        from acts.act_three.bloody_altar.catalog import has_pact

        message = ("Endless Hunger permits healing only through life steal."
                   if has_pact(player, "endless_hunger") else "Last Rage prevents healing until it ends.")
        add_log_message(game_state.combat_log, message, category="warning")
        return False

    if healing_consumables_are_blocked(player):
        add_log_message(
            game_state.combat_log,
            "Blood Hunger prevents you from using healing consumables.",
            category="warning",
        )
        return False

    if player.health >= player.max_health:
        return False

    previous_health = player.health
    heal_player(
        player,
        adjusted_consumable_healing(player, healing_amount),
    )
    if act_number in (2, 3):
        consume_act_two_potion(player, slot_index)
    else:
        player.potion_count -= 1
    healed_health = player.health - previous_health
    game_state.run_stats.consumables_used += 1
    game_state.emit(
        GameEvent(
            type=GameEventType.HEAL,
            actor="hero",
            target="hero",
            amount=healed_health,
            data={"kind": "potion"},
        )
    )
    add_log_message(
        game_state.combat_log,
        f"Hero heals {healed_health} HP.",
        category="healing",
    )
    return True


def open_chest(
    game_state: GameState,
    chest: ChestState,
    effect_started_at: int = 0,
) -> bool:
    player = game_state.player
    act_number = game_state.floor.presentation_act

    if chest.is_open:
        return False
    from acts.act_three.items.keys import has_chest_key, consume_chest_key

    if act_number == 3:
        has_required_key = has_chest_key(player)
    elif act_number == 2:
        has_required_key = KEY in get_act_two_consumable_slots(player)
    else:
        has_required_key = player.key_count > 0
    if chest.requires_key and not has_required_key:
        if act_number == 3:
            game_state.emit(GameEvent(
                type=GameEventType.ENVIRONMENT,
                actor="hero",
                destination=(chest.column, chest.row),
                data={"kind": "chest_locked"},
            ))
        add_log_message(
            game_state.combat_log,
            "The chest is locked.",
            category="warning",
        )
        return True

    if not chest["is_open"]:
        game_state.run_stats.chests_opened += 1

    chest["is_open"] = True
    chest.open_animation_started_at = effect_started_at
    game_state.emit(
        GameEvent(
            type=GameEventType.CHEST_OPEN,
            actor="hero",
            destination=(chest.column, chest.row),
            data={"contains": chest.contains},
        )
    )
    if chest.requires_key:
        if act_number == 3:
            consume_chest_key(player)
        elif act_number == 2:
            consume_act_two_key(player)
        else:
            player.key_count -= 1

    if awaken_mimic(game_state, chest):
        return True

    if act_number == 3:
        from acts.act_three.items.drops import drop_from_chest

        drop_from_chest(game_state.floor, chest, effect_started_at)
        add_log_message(game_state.combat_log, "The chest opens and reveals its contents.", category="loot")
        return True

    if chest["contains"] in ("gold", POTION, FIRE_BOMB, *SCROLLS):
        chest["loot_available"] = True
        if (
            chest["contains"] == "gold"
            and chest.requires_key
            and act_number == 2
        ):
            loot_name = "a pile of gold"
        else:
            loot_name = {
                POTION: "a healing potion",
                FIRE_BOMB: "a fire bomb",
                SCROLL_OF_STONEFLESH: "a Scroll of Stoneflesh",
                SCROLL_OF_BINDING: "a Scroll of Binding",
                HEALING_SCROLL: "a Healing Scroll",
                SCROLL_OF_ARCANE_IMPULSE: (
                    "a Scroll of Arcane Impulse"
                ),
                "gold": "gold",
            }[chest["contains"]]
        add_log_message(
            game_state.combat_log,
            f"Chest opened: {loot_name} found.",
            category="loot",
        )

    return True


def break_secret_passage(
    game_state: GameState,
    column: int,
    row: int,
) -> bool:
    floor = game_state.floor
    if not (
        0 <= row < len(floor.map)
        and 0 <= column < len(floor.map[row])
        and floor.map[row][column] == "S"
    ):
        return False

    passage_row = floor.map[row]
    floor.map[row] = (
        passage_row[:column]
        + "s"
        + passage_row[column + 1:]
    )
    game_state.emit(
        GameEvent(
            type=GameEventType.ATTACK,
            actor="hero",
            origin=(floor.player_column, floor.player_row),
            positions=((column, row),),
            data={"kind": "secret_wall"},
        )
    )
    add_log_message(
        game_state.combat_log,
        "Hero shatters a weakened wall.",
        category="environment",
    )
    return True


def _position_is_inside_room(
    column: int,
    row: int,
    room: RoomState | None,
) -> bool:
    return (
        room is not None
        and room["x"] <= column < room["x"] + room["width"]
        and room["y"] <= row < room["y"] + room["height"]
    )


def _activate_boss_fight(
    game_state: GameState,
    current_time: int,
) -> None:
    floor = game_state.floor

    if begin_warden_intro(
        game_state,
        current_time,
    ):
        return

    floor.boss_fight_started = True

    for enemy in floor.enemies:
        if enemy.boss_group:
            enemy.is_active = True
            enemy.is_aggro = True
            enemy.behavior_state = EnemyBehaviorState.CHASING

    awakened_boss = next(
        (
            enemy
            for enemy in floor.enemies
            if enemy.boss_group
        ),
        None,
    )
    add_log_message(
        game_state.combat_log,
        "The boss chamber opens!",
    )

    if awakened_boss is None:
        boss_entry_message = "The boss awakens."
    elif awakened_boss.type == "oracle":
        boss_entry_message = (
            "Oracle's dormant shell begins to move."
        )
    else:
        boss_entry_message = (
            f"{awakened_boss.name} awakens."
        )

    add_log_message(
        game_state.combat_log,
        boss_entry_message,
    )

    if floor.seal_boss_door_during_fight:
        add_log_message(
            game_state.combat_log,
            "The chamber seals behind the hero.",
        )


def _resolve_floor_exit(
    game_state: GameState,
    first_act_final_floor: int,
    transition_started_at: int,
    target_floor_index: int | None,
    target_passage_id: str | None = None,
) -> bool:
    current_floor_config = FLOOR_CONFIGS[
        game_state.floor_index
    ]
    target_act = (
        FLOOR_CONFIGS[target_floor_index]["act"]
        if target_floor_index is not None
        else None
    )
    reached_end_of_act_two = (
        game_state.floor.presentation_act == 2
        and target_floor_index is not None
        and target_act == 3
    )

    if reached_end_of_act_two:
        from acts.act_two.oracle_completion import can_leave_oracle_arena

        if not can_leave_oracle_arena(game_state, target_floor_index):
            add_log_message(
                game_state.combat_log,
                "Defeat the Oracle before leaving the second act.",
                category="warning",
            )
            return False
        if (
            game_state.player.player_class
            in ("warrior", "rogue", "mage")
            and game_state.player.subclass is None
        ):
            game_state.act_three_transition_open = True
            game_state.act_three_visual_started_at = 0
            game_state.player_attack_targets = []
            add_log_message(
                game_state.combat_log,
                "The second veil begins to fall.",
                category="quest",
            )
            return False

    revisiting_act_one = (
        current_floor_config["act"] == 1
        and game_state.player.player_class is not None
    )
    moving_backward = (
        target_floor_index is not None
        and target_floor_index < game_state.floor_index
    )
    from acts.act_three.revisit.travel import allows_transition

    if current_floor_config["act"] == 3 and target_act not in (None, 3) and not allows_transition(game_state, target_floor_index):
        add_log_message(game_state.combat_log, "The way back is sealed for now.", category="warning")
        return False
    bypasses_descent_altar = (
        current_floor_config["act"] in (2, 3)
        or revisiting_act_one
        or moving_backward
    )

    if (
        target_floor_index is not None
        and bypasses_descent_altar
    ):
        game_state.floor_transition_started_at = transition_started_at
        game_state.floor_transition_target_index = target_floor_index
        game_state.floor_transition_target_passage_id = target_passage_id
        game_state.floor_transition_swapped = False
        game_state.upgrade_screen_open = False
        game_state.upgrade_message = ""
        game_state.player_attack_targets = []
        return False

    if target_floor_index is None:
        message = "This passage is sealed for now."
        if not game_state.combat_log or game_state.combat_log[-1] != message:
            add_log_message(game_state.combat_log, message, category="warning")
        return False

    if (
        game_state.floor_index == first_act_final_floor
        and game_state.player.player_class is None
    ):
        game_state.class_selection_open = True
        game_state.player_attack_targets = []
        add_log_message(
            game_state.combat_log,
            "The first veil falls.",
            category="progress",
        )
        return False

    game_state.act_one_upgrades_remaining = (
        ACT_ONE_FLOOR_UPGRADE_REWARD
    )
    game_state.upgrade_screen_open = True
    game_state.upgrade_message = ""
    game_state.player_attack_targets = []

    return False


def try_move_player(
    game_state: GameState,
    new_column: int,
    new_row: int,
    first_act_final_floor: int,
    transition_started_at: int,
) -> bool:
    floor = game_state.floor
    living_enemies = [
        enemy
        for enemy in floor.enemies
        if enemy.health > 0
    ]
    target_position = (new_column, new_row)
    if floor.presentation_act == 3:
        from acts.act_three.abilities.summoner_targeting import totem_blocks_cell
        from acts.act_three.rune_master.trial import permits_destination

        if totem_blocks_cell(game_state.player, target_position) or not permits_destination(floor, target_position):
            return False
    player_position = (
        floor.player_column,
        floor.player_row,
    )
    activated_passage = next(
        (
            passage
            for passage in floor.passages
            if (
                passage.wall_position == target_position
                and passage.trigger_position == player_position
            )
        ),
        None,
    )

    if activated_passage is not None:
        if (
            floor.has_oracle_gate
            and activated_passage.passage_id == "exit"
            and any(
                enemy.type == "oracle"
                for enemy in living_enemies
            )
        ):
            return False

        passage_is_locked = (
            activated_passage.requires_clear
            and (game_state.player.player_class is None or floor.confessor_encounter is not None)
            and bool(living_enemies)
        )
        if passage_is_locked:
            if floor.presentation_act == 1:
                message = (
                    "The door opens after every enemy is defeated."
                )
                if (
                    not game_state.combat_log
                    or game_state.combat_log[-1] != message
                ):
                    add_log_message(
                        game_state.combat_log,
                        message,
                        category="warning",
                    )
            return False

        target_index = activated_passage.target_floor_index
        target_passage_id = activated_passage.target_passage_id
        if floor.presentation_act == 3 and floor.act_three_revisit is None and not FLOOR_CONFIGS[game_state.floor_index].get("hidden_passage_room") and activated_passage.passage_id in (
            "exit_up", "exit_back", "exit_down", "exit_next_floor",
        ):
            from acts.act_three.passages import passage_destination

            target_index, target_passage_id = passage_destination(game_state.floor_index, activated_passage.passage_id)
            activated_passage.target_floor_index = target_index
            activated_passage.target_passage_id = target_passage_id
        player_acted = _resolve_floor_exit(
            game_state,
            first_act_final_floor,
            transition_started_at,
            target_index,
            target_passage_id,
        )

        if game_state.class_selection_open:
            game_state.class_transition_started_at = (
                transition_started_at
            )

        if game_state.act_three_transition_open:
            game_state.act_three_transition_started_at = (
                transition_started_at
            )

        return player_acted

    if any(
        not crate.is_broken
        and (crate.column, crate.row) == target_position
        for crate in floor.breakable_crates
    ):
        return False
    target_is_boss_door = (
        floor.boss_door is not None
        and target_position == floor.boss_door
    )
    living_boss_group = [
        enemy
        for enemy in living_enemies
        if enemy.boss_group
    ]
    living_boss_guards = [
        enemy
        for enemy in living_enemies
        if not enemy.boss_group
    ]
    boss_door_is_guarded = (
        target_is_boss_door
        and not floor.boss_fight_started
        and bool(living_boss_guards)
    )
    boss_door_is_sealed = (
        floor.seal_boss_door_during_fight
        and floor.boss_fight_started
        and bool(living_boss_group)
    )

    if boss_door_is_guarded:
        add_log_message(
            game_state.combat_log,
            "Defeat the guards before entering the boss chamber.",
        )
        return False

    if target_is_boss_door and boss_door_is_sealed:
        add_log_message(
            game_state.combat_log,
            "The boss chamber is sealed.",
        )
        return False

    if not can_player_move_between(
            floor.map,
            floor.player_column,
            floor.player_row,
            new_column,
            new_row,
            floor.barriers,
    ):
        return False

    if (
        target_is_boss_door
        and not oracle_gate_allows_entry(
            game_state,
            transition_started_at,
        )
    ):
        return False

    previous_position = (
        floor.player_column,
        floor.player_row,
    )
    floor.player_column = new_column
    floor.player_row = new_row
    game_state.player.movement_animation_started_at = (
        transition_started_at
    )
    game_state.emit(
        GameEvent(
            type=GameEventType.MOVE,
            actor="hero",
            origin=previous_position,
            destination=(new_column, new_row),
        )
    )
    target_is_inside_boss_room = _position_is_inside_room(
        new_column,
        new_row,
        floor.boss_room,
    )

    if floor.has_oracle_gate and floor.boss_door is not None:
        target_is_inside_boss_room = (
            target_is_inside_boss_room
            and new_row < floor.boss_door[1] - 2
        )

    entered_boss_room = (
        (
            (
                target_is_boss_door
                and not floor.seal_boss_door_during_fight
            )
            or (
                target_is_inside_boss_room
                and not target_is_boss_door
            )
        )
        and not floor.boss_fight_started
    )

    if entered_boss_room:
        _activate_boss_fight(
            game_state,
            transition_started_at,
        )

    collect_ground_gold(game_state, transition_started_at)
    collect_act_one_potions(game_state, transition_started_at)

    reached_legacy_exit = (
        not floor.passages
        and (floor.player_column, floor.player_row)
        == (floor.stairs_column, floor.stairs_row)
    )

    if reached_legacy_exit:
        next_floor_index = game_state.floor_index + 1
        target_floor_index = (
            next_floor_index
            if next_floor_index < len(FLOOR_CONFIGS)
            else None
        )
        player_acted = _resolve_floor_exit(
            game_state,
            first_act_final_floor,
            transition_started_at,
            target_floor_index,
        )
    else:
        player_acted = True

    if game_state.class_selection_open:
        game_state.class_transition_started_at = (
            transition_started_at
        )

    if game_state.act_three_transition_open:
        game_state.act_three_transition_started_at = (
            transition_started_at
        )

    return player_acted
