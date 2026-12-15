from pathlib import Path
import os
import random
import sys
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from acts.act_three.bloody_altar.input import handle_key
from acts.act_three.bloody_altar.runtime import confirm_pact, menu_altar, advance_altar, choose_pact
from acts.act_three.abilities.catalog import SUBCLASS_DEFINITIONS
from acts.act_three.passages import passage_destination
from acts.act_three.room_generation import attach_act_three_passages
from acts.act_three.world_geometry import reachable_cells
from application.transitions import advance_floor_transition, FLOOR_TRANSITION_CLOSE_END_MS
from game.dev_commands import execute_console_command
from game.factories import create_floor_state
from game.floor_identity import floor_location_act, tower_floor_number
from game.state import GameState, PlayerState
from levels import FLOOR_CONFIGS
from systems.player_actions import _resolve_floor_exit, try_move_player
import pygame


START = next(index for index, config in enumerate(FLOOR_CONFIGS) if config["act"] == 3)


def state_at(index):
    hero = PlayerState(40, 20, 10, 10, player_class="rogue", subclass="archer")
    return GameState(index, create_floor_state(START), hero, [])


class NavigationChecks(unittest.TestCase):
    def test_quest_states_never_block_available_internal_transitions(self):
        for phase in (None, "carrying", "broken", "delivered", "rewarded"):
            for origin, target in ((START, START + 1), (START + 1, START),
                                   (START + 1, START + 2), (START + 2, START + 1)):
                with self.subTest(phase=phase, origin=origin, target=target):
                    state = state_at(origin)
                    state.player.act_three.trader_quest["phase"] = phase
                    state.player.act_three.inventory_unlocked = False
                    _resolve_floor_exit(state, 3, 100, target)
                    self.assertEqual(state.floor_transition_target_index, target)
                    self.assertEqual(state.floor_transition_started_at, 100)

    def test_generated_passages_link_both_directions_and_keep_unfinished_boundaries_closed(self):
        for index in range(START, len(FLOOR_CONFIGS)):
            floor = {"connectors": [{"name": "exit_up", "position": (1, 1)},
                                    {"name": "exit_down", "position": (2, 1)}]}
            attach_act_three_passages(floor, index, len(FLOOR_CONFIGS))
            up, down = floor["passages"]
            self.assertEqual(up["target_floor_index"], index - 1 if index > START else None)
            self.assertEqual(up["target_passage_id"], "exit_down" if index > START else None)
            self.assertEqual(down["target_floor_index"], index + 1 if index + 1 < len(FLOOR_CONFIGS) else None)
        for index, passage in ((START, "exit_up"), (len(FLOOR_CONFIGS) - 1, "exit_down")):
            self.assertEqual(passage_destination(index, passage), (None, None))
            state = state_at(index)
            _resolve_floor_exit(state, 3, 100, None)
            self.assertEqual(state.floor_transition_started_at, -1)

    def test_saved_sealed_passage_is_repaired_when_used(self):
        state = state_at(START + 1)
        passage = next(p for p in state.floor.passages if p.passage_id == "exit_up")
        passage.target_floor_index = None
        passage.target_passage_id = None
        state.floor.player_column, state.floor.player_row = passage.trigger_position
        try_move_player(state, *passage.wall_position, 3, 100)
        self.assertEqual(state.floor_transition_target_index, START)
        self.assertEqual(state.floor_transition_target_passage_id, "exit_down")
        self.assertEqual(passage.target_floor_index, START)

    def test_return_uses_cached_room_and_preserves_departed_floor(self):
        state = state_at(START + 1)
        departed = state.floor
        destination = create_floor_state(START)
        state.visited_floors[START] = destination
        _resolve_floor_exit(state, 3, 100, START, "exit_down")
        with patch("game.factories.create_floor_state", side_effect=AssertionError("Visited room regenerated")):
            advance_floor_transition(state, 100 + FLOOR_TRANSITION_CLOSE_END_MS)
        self.assertIs(state.floor, destination)
        self.assertEqual(state.floor_index, START)
        self.assertEqual(state.floor.presentation_act, 3)
        self.assertEqual(floor_location_act(START), 2)
        self.assertIs(state.visited_floors[START + 1], departed)
        passage = next(p for p in destination.passages if p.passage_id == "exit_down")
        self.assertEqual((state.floor.player_column, state.floor.player_row), passage.trigger_position)

    def test_ordinary_act_three_exit_cannot_skip_to_act_two(self):
        state = state_at(START)
        _resolve_floor_exit(state, 3, 100, START - 1)
        self.assertIsNone(state.floor_transition_target_index)
        self.assertEqual(state.floor_transition_started_at, -1)

    def test_generated_tower_floors_have_reachable_passages_and_trial_approach(self):
        seed_count = int(os.environ.get("CRYPTA_GENERATION_SEEDS", "3"))
        self.assertGreater(seed_count, 0)
        self.addCleanup(random.setstate, random.getstate())
        for index, config in enumerate(FLOOR_CONFIGS):
            if config["act"] != 3 or not config.get("exit_map_path"):
                continue
            subclasses = SUBCLASS_DEFINITIONS if config.get("trial_room") else (None,)
            for subclass in subclasses:
                for seed in range(seed_count):
                    with self.subTest(floor=tower_floor_number(index), subclass=subclass, seed=seed):
                        random.seed(seed)
                        floor = create_floor_state(index, trial_subclass=subclass)
                        start = floor.player_column, floor.player_row
                        reachable = reachable_cells(floor.map, start, floor.barriers)
                        self.assertEqual(floor.presentation_act, 3)
                        for passage in ("exit_up", "exit_down"):
                            connection = next((p for p in floor.passages if p.passage_id == passage), None)
                            self.assertIsNotNone(connection, passage)
                            self.assertIn(connection.trigger_position, reachable, passage)
                            self.assertIsNotNone(connection.target_floor_index, passage)
                            self.assertEqual(FLOOR_CONFIGS[connection.target_floor_index]["act"], 3)
                        if config.get("trial_room"):
                            self.assertIsNotNone(floor.trial_entrance)
                            column, row = floor.trial_entrance
                            self.assertIn((column, row + 1), reachable, "subclass trial approach")

    def test_altar_command_routes_to_current_act(self):
        for act in (2, 3):
            state = state_at(START)
            state.floor.presentation_act = act
            if act == 2:
                state.player.subclass = None
            close = Mock()
            result = execute_console_command(state, "altar", close, Mock())
            close.assert_called_once()
            self.assertEqual(state.bloody_altar_open, act == 2)
            self.assertEqual(state.act_three.altar_menu_open, act == 3)
            self.assertIn("altar opened", result.lower())

    def test_console_altar_accepts_pact_without_world_fixture(self):
        state = state_at(START)
        self.assertIsNone(state.floor.act_three_bloody_altar)
        execute_console_command(state, "altar", Mock(), Mock())
        self.assertEqual(len(menu_altar(state)["offers"]), 3)
        identifier = menu_altar(state)["offers"][0]
        opened = state.act_three.altar_motion.opened_at
        advance_altar(state, opened + 480)
        self.assertTrue(choose_pact(state, 0, opened + 480))
        self.assertTrue(confirm_pact(state, opened + 480))
        advance_altar(state, opened + 1540)
        self.assertEqual(state.player.act_three.altar_pact_id, identifier)
        self.assertIsNone(state.floor.act_three_bloody_altar)
        self.assertIsNone(state.act_three.altar_console)

    def test_baltar_teleports_to_cached_altar_and_avoids_blocked_approaches(self):
        state = state_at(START)
        origin = state.floor
        target_index = next(index for index, config in enumerate(FLOOR_CONFIGS) if config.get("random_bloody_altar"))
        floor = create_floor_state(START)
        floor.map = ["#########"] + ["#.......#"] * 7 + ["#########"]
        floor.map[4] = "#...#...#"
        floor.act_three_bloody_altar = {"position": (4, 4), "offers": ["final_word"], "claimed": False}
        floor.chests = [SimpleNamespace(column=4, row=5, is_open=False)]
        floor.barriers = {tuple(sorted(((4, 4), (5, 4))))}
        state.visited_floors[target_index] = floor
        close = Mock()
        with patch("game.factories.create_floor_state", side_effect=AssertionError("Cached floor regenerated")):
            result = execute_console_command(state, "baltar", close, Mock())
        self.assertEqual(result, "Teleported to the bloody altar.")
        close.assert_called_once()
        self.assertEqual(state.floor_index, target_index)
        self.assertIs(state.floor, floor)
        self.assertIs(state.visited_floors[START], origin)
        self.assertEqual((floor.player_column, floor.player_row), (3, 4))
        self.assertEqual(floor.act_three_bloody_altar["offers"], ["final_word"])
        self.assertFalse(state.act_three.altar_menu_open)

    def test_baltar_is_act_three_only_and_validates_arguments(self):
        state = state_at(START)
        state.floor.presentation_act = 2
        close = Mock()
        self.assertEqual(execute_console_command(state, "baltar", close, Mock()),
                         "This command is only available in Act III.")
        self.assertEqual(execute_console_command(state, "baltar extra", close, Mock()), "Usage: baltar")
        close.assert_not_called()


if __name__ == "__main__":
    unittest.main()
