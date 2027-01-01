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
from acts.act_three.penitent_gate import revisit_floor_index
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
    def test_front_wall_in_passage_fades_when_it_overlaps_the_player(self):
        from acts.act_three.presentation.tile_layers import draw_fading_foreground_layers
        from presentation.layout import ACT_THREE_TILE_SIZE

        size = ACT_THREE_TILE_SIZE
        tile = pygame.Surface((size, size), pygame.SRCALPHA)
        tile.fill((90, 80, 75, 255))
        view = pygame.Surface((size * 6, size * 2), pygame.SRCALPHA)
        floor = SimpleNamespace(
            map=["......", "......"], barriers=set(),
            act_three_room_regions=[
                {"left": 0, "top": 0, "right": 3, "bottom": 2},
                {"left": 3, "top": 0, "right": 6, "bottom": 2},
            ],
            tile_layers={"WallsFront_01": [[0, 0, 0, 1, 0, 1], [0, 0, 0, 0, 0, 0]]},
        )
        assets = {"tmx_tiles": {1: tile}}
        layers = ("WallsFront_01",)
        passage_center = (3 * size + size // 2, size // 2)

        foreground = draw_fading_foreground_layers(view, floor, assets, layers, 0, 0, 6, 2, 0, 0, tile, (3 * size, 0))
        self.assertEqual(foreground.get_at(passage_center).a, 72)
        self.assertEqual(foreground.get_at((5 * size + size // 2, size // 2)).a, 255)

        foreground = draw_fading_foreground_layers(view, floor, assets, layers, 0, 0, 6, 2, 0, 0, tile, (3 * size, size))
        self.assertEqual(foreground.get_at(passage_center).a, 255)

    def test_penitent_room_entry_queues_the_draft_even_without_the_prisoner_hint(self):
        from acts.act_three.dialogue.runtime import queue_dialogue
        from acts.act_three.penitent_gate import advance_discovery

        state = state_at(START)
        floor = state.floor
        floor.penitent_gate = {"position": (6, 4), "approach": (7, 4), "open": False, "opening_at": None}
        floor.act_three_room_regions = [{"left": 6, "right": 13, "top": 2, "bottom": 8}]
        floor.player_column, floor.player_row = 13, 5
        advance_discovery(state)
        self.assertFalse(state.act_three.dialogue_queue)

        queue_dialogue(state, "archer", "Another line is already queued.")
        floor.player_column = 12
        advance_discovery(state)
        advance_discovery(state)

        self.assertFalse(state.act_three.passage_tutorial_complete)
        self.assertTrue(floor.penitent_gate["draft_noticed"])
        self.assertEqual(len(state.act_three.dialogue_queue), 2)
        self.assertIn("draft", state.act_three.dialogue_queue[-1]["message"])

    def test_penitent_memory_line_follows_the_prisoner_hint_outside_the_entrance_room(self):
        from acts.act_three.penitent_gate import advance_discovery

        state = state_at(START)
        floor = state.floor
        floor.penitent_gate = {"position": (6, 4), "approach": (7, 4), "open": False, "opening_at": None}
        floor.act_three_room_regions = [{"left": 6, "right": 13, "top": 2, "bottom": 8}]
        floor.player_column, floor.player_row = 13, 5
        advance_discovery(state)
        self.assertFalse(state.act_three.dialogue_queue)
        self.assertNotIn("draft_noticed", floor.penitent_gate)

        state.act_three.passage_tutorial_complete = True
        floor.player_column, floor.player_row = 13, 4
        advance_discovery(state)
        floor.player_column = 14
        advance_discovery(state)
        self.assertIn("What changed?", state.act_three.dialogue_queue.pop()["message"])
        advance_discovery(state)
        self.assertFalse(state.act_three.dialogue_queue)
        self.assertNotIn("draft_noticed", floor.penitent_gate)

        floor.player_column, floor.player_row = 12, 5
        advance_discovery(state)
        advance_discovery(state)
        self.assertTrue(floor.penitent_gate["draft_noticed"])
        self.assertEqual(len(state.act_three.dialogue_queue), 1)
        self.assertIn("draft", state.act_three.dialogue_queue[0]["message"])

    def test_penitent_draft_draws_at_the_closed_panel_without_a_dialogue_flag(self):
        from acts.act_three.presentation.penitent_gate import draw_draft
        from presentation.layout import ACT_THREE_TILE_SIZE

        size = ACT_THREE_TILE_SIZE
        surface = pygame.Surface((size * 3, size), pygame.SRCALPHA)
        gate = {"position": (0, 0), "approach": (1, 0), "open": False, "opening_at": None}
        floor = SimpleNamespace(
            penitent_gate=gate, player_column=2, player_row=0, visible_cells={(1, 0)},
            act_three_room_regions=[{"left": 0, "right": 3, "top": 0, "bottom": 1}],
        )
        context = SimpleNamespace(floor=floor, view_surface=surface, camera_x=0, camera_y=0)

        draw_draft(context, 1000)

        plume = surface.get_bounding_rect(min_alpha=24)
        self.assertGreater(plume.width, 0)
        self.assertTrue(pygame.Rect(size, 0, size, size).contains(plume))
        surface.fill((0, 0, 0, 0))
        gate["opening_at"] = 1000
        draw_draft(context, 1100)
        self.assertEqual(surface.get_bounding_rect().width, 0)

    def test_penitent_panel_lifts_and_overlay_preserves_the_wall_under_it(self):
        from acts.act_three.penitent_gate import SLIDE_MS
        from acts.act_three.presentation.penitent_gate import draw_overlay, draw_panel
        from presentation.layout import ACT_THREE_TILE_SIZE

        size = ACT_THREE_TILE_SIZE
        background = (35, 40, 45)
        brick = (84, 72, 65)
        trim = (140, 122, 97)
        view = pygame.Surface((size, size))
        panel = pygame.Surface((size, size))
        panel.fill(brick)
        beam = pygame.Surface((size, size), pygame.SRCALPHA)
        beam.fill(trim, (0, 0, size, size // 4))
        floor = SimpleNamespace(
            penitent_gate={"position": (0, 0), "opening_at": 100, "panel_tiles": [1]},
            tile_layers={},
        )
        context = SimpleNamespace(
            floor=floor, view_surface=view, tile_assets={"tmx_tiles": {1: panel, 2: beam}},
            first_column=0, first_row=0, last_column=1, last_row=1, camera_x=0, camera_y=0,
        )
        view.fill(background)
        draw_panel(context, 100)
        self.assertEqual(view.get_at((1, size - 1))[:3], brick)
        view.fill(background)
        draw_panel(context, 100 + SLIDE_MS // 2)
        self.assertEqual(view.get_at((1, 1))[:3], brick)
        self.assertEqual(view.get_at((1, size - 1))[:3], background)

        view.fill(brick)
        floor.tile_layers["secret_walls"] = [[2]]
        draw_overlay(context)
        self.assertEqual(view.get_at((1, 1))[:3], trim)
        self.assertEqual(view.get_at((1, size - 1))[:3], brick)

    def test_penitent_panel_opens_the_only_route_into_the_arena(self):
        from acts.act_three.penitent_gate import SLIDE_MS, advance_opening, begin_opening
        from acts.act_three.revisit.generation import build_floor

        index = revisit_floor_index()
        self.assertEqual((FLOOR_CONFIGS[index]["act"], FLOOR_CONFIGS[index]["act_floor"]), (1, 1))
        random_state = random.getstate()
        try:
            for seed in (23, 71):
                with self.subTest(floor=index, seed=seed):
                    random.seed(seed)
                    floor = create_floor_state(index, floor_data=build_floor(index), trial_subclass="archer")
                    self.assertEqual(floor.presentation_act, 3)
                    gate = floor.penitent_gate
                    self.assertIsNotNone(gate)
                    left, top, right, bottom = gate["bounds"]
                    self.assertEqual((right - left, bottom - top), (12, 9))
                    self.assertEqual(gate["position"], (right, top + 4))
                    inside = (right - 2, top + 4)
                    start = floor.player_column, floor.player_row
                    before = reachable_cells(floor.map, start, floor.barriers)
                    self.assertTrue(all(passage.trigger_position in before for passage in floor.passages))
                    self.assertIn(gate["approach"], before)
                    self.assertNotIn(inside, before)
                    self.assertEqual(sum(enemy.type == "the_penitent_blade" for enemy in floor.enemies), 1)
                    x, y = gate["position"]
                    self.assertEqual(floor.map[y + 1][x - 1:x + 2], "##.")
                    for adjacent_row in (y - 1, y + 1, y + 2):
                        self.assertIn((x + 1, adjacent_row), before)
                        self.assertEqual(floor.map[adjacent_row][x:x + 2], "#.")
                        self.assertTrue(floor.tile_layers["Ground"][adjacent_row][x + 1])
                    for step in (0, 1):
                        self.assertNotIn(((x + 1, y + step), (x + 1, y + step + 1)), floor.barriers)
                    lower_cells = {(x + 1, y + 1), (x + 1, y + 2)}
                    self.assertTrue(lower_cells.isdisjoint((chest.column, chest.row) for chest in floor.chests))
                    self.assertTrue(lower_cells.isdisjoint((crate.column, crate.row) for crate in floor.breakable_crates))
                    old_wall = {layer[y][x] for name, layer in floor.tile_layers.items()
                                if name.startswith(("WallsBack", "WallsFront")) and layer[y][x]}
                    self.assertTrue(old_wall)
                    overlay_tiles = gate["overlay_tiles"]
                    self.assertTrue(any(row < y for _, row, _ in overlay_tiles))
                    self.assertTrue(any(row > y for _, row, _ in overlay_tiles))
                    self.assertNotIn("secret_walls", floor.tile_layers)
                    ordinary_tiles = {
                        (name, column, row): layer[row][column]
                        for name, layer in floor.tile_layers.items()
                        if name.startswith(("WallsBack", "WallsFront"))
                        for column, row, _ in overlay_tiles
                    }

                    floor.player_column, floor.player_row = gate["approach"]
                    self.assertTrue(begin_opening(floor, gate["position"], 100))
                    self.assertTrue(old_wall <= set(gate["panel_tiles"]))
                    advance_opening(floor, 100 + SLIDE_MS - 1)
                    self.assertNotIn(gate["position"], reachable_cells(floor.map, start, floor.barriers))
                    advance_opening(floor, 100 + SLIDE_MS)
                    after = reachable_cells(floor.map, start, floor.barriers)
                    self.assertTrue(gate["open"])
                    for column, row, gid in overlay_tiles:
                        self.assertNotEqual(gid, 0)
                        self.assertEqual(floor.tile_layers["secret_walls"][row][column], gid)
                    for (name, column, row), gid in ordinary_tiles.items():
                        if (column, row) != gate["position"]:
                            self.assertEqual(floor.tile_layers[name][row][column], gid)
                    self.assertIn(inside, after)
                    self.assertTrue(before <= after)
        finally:
            random.setstate(random_state)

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

    def test_penitent_uses_the_cached_floor_without_generating_it_again(self):
        state = state_at(START)
        target_index = revisit_floor_index()
        floor = create_floor_state(START)
        floor.map = ["#####", "#...#", "#####"]
        floor.enemies = []
        floor.penitent_gate = {"approach": (2, 1)}
        floor.act_three_revisit = {"loop_version": 2, "armored_population_version": 1, "passage_routes_version": 1}
        state.visited_floors[target_index] = floor
        with patch("game.factories.create_floor_state", side_effect=AssertionError("Cached floor regenerated")):
            result = execute_console_command(state, "penitent", Mock(), Mock())
        self.assertEqual(result, "Teleported to the Penitent arena room entrance.")
        self.assertIs(state.floor, floor)
        self.assertEqual(state.floor_index, target_index)
        self.assertEqual((floor.player_column, floor.player_row), (2, 1))

    def test_penitent_intro_uses_a_distinct_reply_for_each_subclass(self):
        from acts.act_three.enemies.penitent_blade.encounter import TURN_MS, advance
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from game.state import EnemyState

        state = state_at(START)
        floor = state.floor
        floor.enemies = [EnemyState.from_config(enemy_type="the_penitent_blade", column=2, row=2,
                                                name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)]
        replies = set()
        for subclass in ("assassin", "archer", "berserker", "paladin", "warlock", "summoner"):
            with self.subTest(subclass=subclass):
                state.player.subclass = subclass
                floor.penitent_gate = {"phase": "turn", "started_at": 100}
                state.act_three.dialogue_queue.clear()

                advance(state, 100 + TURN_MS)

                opening, reply, closing = state.act_three.dialogue_queue
                self.assertEqual((opening["speaker"], reply["speaker"], closing["speaker"]),
                                 ("the_penitent_blade", subclass, "the_penitent_blade"))
                self.assertNotIn(reply["message"], replies)
                replies.add(reply["message"])

    def test_penitent_scatter_warning_renders_inside_the_marked_cell(self):
        from acts.act_three.enemies.penitent_blade.settings import SCATTER_CUT
        from acts.act_three.presentation.enemies.penitent_effects import draw_telegraphs
        from presentation.layout import ACT_THREE_TILE_SIZE

        size = ACT_THREE_TILE_SIZE
        view = pygame.Surface((size * 2, size), pygame.SRCALPHA)
        enemy = SimpleNamespace(type="the_penitent_blade", health=100, attack_targets=[(0, 0)],
                                attack_telegraph_visible_at=100, prepared_attack_mode=SCATTER_CUT,
                                penitent_direction="right", second_phase_announced=False)
        floor = SimpleNamespace(penitent_gate={"phase": "first"}, enemies=[enemy], visible_cells={(0, 0)})
        context = SimpleNamespace(floor=floor, view_surface=view, camera_x=0, camera_y=0)

        draw_telegraphs(context, 300)

        bounds = view.get_bounding_rect()
        self.assertGreater(bounds.width, 0)
        self.assertLessEqual(bounds.right, size)

    def test_penitent_first_zero_starts_second_bar_and_only_final_defeat_opens_travel(self):
        from acts.act_three.enemies.penitent_blade.encounter import (
            DEATH_MS, DRAW_MS, GET_UP_MS, GRAB_FRAME_MS, GRAB_HOLD_MS, GRAB_MS, KNEEL_MS, RISE_MS, TURN_MS,
            advance, intercept_defeat, throw_elapsed,
        )
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from acts.act_three.items.special import PENITENT_KEY
        from game.state import EnemyState
        from logic import can_move_to
        from systems.player_combat import resolve_enemy_defeat

        state = state_at(START)
        floor = state.floor
        floor.map = ["########", "#.....##", "#.......", "#.....##", "########"]
        floor.barriers.clear()
        floor.chests.clear()
        floor.breakable_crates.clear()
        floor.dropped_consumables.clear()
        floor.player_column, floor.player_row = 5, 2
        floor.penitent_gate = {"bounds": (1, 0, 6, 5), "position": (6, 2), "approach": (7, 2),
                               "phase": "waiting", "open": True}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=3, row=2,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        floor.enemies = [boss]
        edge = ((5, 2), (6, 2))
        advance(state, 100)
        self.assertIn(edge, floor.barriers)
        self.assertEqual(floor.penitent_gate["phase"], "turn")
        advance(state, 100 + TURN_MS)
        self.assertEqual([line["speaker"] for line in state.act_three.dialogue_queue],
                         ["the_penitent_blade", "archer", "the_penitent_blade"])
        state.act_three.dialogue_queue.clear()
        advance(state, 1000)
        boss.health = 0
        self.assertTrue(intercept_defeat(state, boss, now=1100))
        self.assertEqual(boss.health, 1)
        self.assertFalse(boss.defeat_rewards_claimed)
        self.assertNotIn("penitent", state.act_three.passage_routes)
        advance(state, 1100 + KNEEL_MS)
        state.act_three.dialogue_queue.clear()
        advance(state, 2000)
        advance(state, 2000 + RISE_MS)
        advance(state, 2000 + RISE_MS + DRAW_MS)
        self.assertEqual(boss.health, boss.max_health)
        self.assertTrue(boss.second_phase_announced)
        self.assertEqual(floor.penitent_gate["phase"], "throw")
        self.assertEqual(floor.penitent_gate["throw"]["subclass"], "archer")
        self.assertEqual(floor.player_row, boss.row)
        self.assertEqual(abs(floor.player_column - boss.column), 1)
        throw_started = floor.penitent_gate["started_at"]
        advance(state, throw_started + GRAB_HOLD_MS - 1)
        self.assertFalse(state.act_three.dialogue_queue)
        hold_until = throw_started + GRAB_HOLD_MS + 4000
        advance(state, throw_started + GRAB_HOLD_MS)
        advance(state, hold_until)
        self.assertEqual(throw_elapsed(floor.penitent_gate, hold_until) // GRAB_FRAME_MS, 6)
        self.assertEqual(len(state.act_three.dialogue_queue), 1)
        self.assertEqual((floor.player_column, floor.player_row), floor.penitent_gate["throw"]["start"])
        self.assertEqual(state.act_three.dialogue_queue[0]["message"], "Aren't you tired of dying? Start remembering already!")
        state.act_three.dialogue_queue.clear()
        advance(state, hold_until)
        self.assertEqual(throw_elapsed(floor.penitent_gate, hold_until), GRAB_HOLD_MS)
        throw_finished = hold_until + GRAB_MS + GET_UP_MS - GRAB_HOLD_MS
        advance(state, throw_finished)
        self.assertEqual(floor.penitent_gate["phase"], "second")
        player_xp = state.player.experience
        boss.health = 0
        resolve_enemy_defeat(state, boss)
        self.assertEqual(floor.penitent_gate["phase"], "farewell")
        self.assertEqual(state.act_three.dialogue_queue[0]["speaker"], "the_penitent_blade")
        self.assertFalse(boss.defeat_rewards_claimed)
        self.assertNotIn("penitent", state.act_three.passage_routes)
        state.act_three.dialogue_queue.clear()
        advance(state, throw_finished + 100)
        self.assertEqual(floor.penitent_gate["phase"], "dying")
        advance(state, throw_finished + 100 + DEATH_MS)
        advance(state, throw_finished + 200 + DEATH_MS)
        self.assertNotIn(edge, floor.barriers)
        self.assertIn("penitent", state.act_three.passage_routes)
        self.assertEqual(state.player.experience, player_xp)
        self.assertFalse(can_move_to(floor.map, boss.column, boss.row))
        self.assertEqual([drop.kind for drop in floor.dropped_consumables], [PENITENT_KEY])
        self.assertTrue(can_move_to(floor.map, *floor.dropped_consumables[0].destination))

    def test_penitent_decoys_do_not_damage_their_marked_cells(self):
        from acts.act_three.enemies.penitent_blade.behavior import real_attack_cells

        targets = [(3, 3), (4, 3), (5, 3)]
        floor = SimpleNamespace(penitent_gate={"feint": {"targets": targets, "real": (4, 3)}})
        self.assertEqual(real_attack_cells(floor, "penitent_feint", targets), ((4, 3),))
        self.assertEqual(real_attack_cells(floor, "penitent_combo", targets), targets)

    def test_penitent_keeps_its_warning_and_repositions_before_the_next_blind_attack(self):
        from acts.act_three.ai.registry import ACT_THREE_ENEMY_TURN_HANDLERS
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from game.events import GameEventType
        from game.state import EnemyBehaviorState, EnemyState
        from systems.enemy_turn import resolve_enemy_turn

        state = state_at(START)
        floor = state.floor
        floor.map = ["########", "#......#", "#......#", "#......#", "########"]
        floor.barriers.clear()
        floor.chests.clear()
        floor.breakable_crates.clear()
        floor.player_column, floor.player_row = hero = (6, 3)
        floor.penitent_gate = {"phase": "first", "bounds": (1, 1, 7, 4)}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=3, row=2,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        boss.behavior_state = EnemyBehaviorState.PREPARING_ATTACK
        boss.penitent_direction = "left"
        boss.prepared_attack_mode = "penitent_lunge"
        boss.attack_targets = [(2, 2), (1, 2)]
        floor.enemies = [boss]
        state.player.invisibility_turns = 3

        for _ in range(2):
            previous_cell = boss.column, boss.row
            previous_targets = tuple(boss.attack_targets)
            state.clear_events()
            with patch("acts.act_three.enemies.penitent_blade.behavior.random.choice", side_effect=lambda options: options[0]):
                resolve_enemy_turn(state, hero, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                                   run_prelude=False, run_postlude=False)
            strikes = [event.positions for event in state.events if event.type is GameEventType.ATTACK]
            self.assertEqual(strikes, [previous_targets])
            self.assertEqual(boss.behavior_state, EnemyBehaviorState.PREPARING_ATTACK)
            self.assertNotEqual((boss.column, boss.row), previous_cell)
            self.assertNotEqual((boss.column, boss.row), hero)
            self.assertNotIn(hero, boss.attack_targets)
        self.assertEqual(state.player.invisibility_turns, 3)

    def test_penitent_half_health_arms_successive_waves_of_damaging_clones(self):
        from acts.act_three.ai.registry import ACT_THREE_ENEMY_TURN_HANDLERS
        from acts.act_three.enemies.penitent_blade.behavior import (
            ONSLAUGHT_COOLDOWN, advance_pressure_animation, advance_pressure_turn, real_attack_cells, take_penitent_turn,
        )
        from acts.act_three.enemies.penitent_blade.encounter import KNEEL_MS, RISE_MS, cinematic_active
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from game.events import GameEvent, GameEventType
        from game.state import EnemyState
        from systems.enemy_turn import resolve_enemy_turn

        state = state_at(START)
        floor = state.floor
        floor.map = ["#########", "#.......#", "#...#...#", "#.......#", "#.......#", "#########"]
        floor.barriers.clear()
        floor.chests.clear()
        floor.breakable_crates.clear()
        floor.player_column, floor.player_row = hero = (5, 3)
        floor.penitent_gate = {"phase": "second", "bounds": (1, 1, 8, 5)}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=3, row=3,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        boss.second_phase_announced = True
        boss.health = boss.max_health // 2
        floor.enemies = [boss]

        with patch("acts.act_three.enemies.penitent_blade.behavior.ONSLAUGHT_WAVES", (2,)):
            take_penitent_turn(state, boss, {hero}, set(), {})
        self.assertTrue(floor.penitent_gate["enraged"])
        floor.penitent_gate["onslaught_cycle"]["pause_at"] = 2
        self.assertEqual(boss.prepared_attack_mode, "penitent_onslaught")
        targets = tuple(boss.attack_targets)
        self.assertGreaterEqual(len(set(targets)), 8)
        self.assertIn(hero, targets)
        self.assertNotIn((4, 2), targets)
        self.assertEqual({target for _, target, _ in floor.penitent_gate["onslaught"]["strikes"]}, set(targets))
        self.assertEqual(real_attack_cells(floor, boss.prepared_attack_mode, targets), targets)

        safe = next(cell for cell in ((4, 3), (5, 2), (5, 4), (6, 3)) if cell not in targets
                    and cell != (boss.column, boss.row))
        floor.player_column, floor.player_row = safe
        state.clear_events()
        resolve_enemy_turn(state, hero, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                           run_prelude=False, run_postlude=False)
        strikes = [event.positions for event in state.events if event.type is GameEventType.ATTACK]
        self.assertEqual(strikes, [targets])
        self.assertEqual(boss.prepared_attack_mode, "penitent_onslaught")
        self.assertIn(safe, boss.attack_targets)

        arena_cells = {(x, y) for y, row in enumerate(floor.map) for x, tile in enumerate(row) if tile == "."}
        anchor = boss.column, boss.row
        unmarked = min(arena_cells - set(boss.attack_targets) - {anchor})
        floor.player_column, floor.player_row = unmarked
        state.clear_events()
        resolve_enemy_turn(state, safe, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                           run_prelude=False, run_postlude=False)
        self.assertEqual((boss.column, boss.row), anchor)
        self.assertEqual(floor.penitent_gate["onslaught_cycle"]["stage"], "exposed")
        self.assertNotIn("pause_at", floor.penitent_gate["onslaught_cycle"])
        damaging = set(real_attack_cells(floor, boss.prepared_attack_mode, boss.attack_targets))
        self.assertTrue(damaging < set(boss.attack_targets))

        unmarked = min(arena_cells - damaging - {anchor})
        floor.player_column, floor.player_row = unmarked
        state.clear_events()
        state.emit(GameEvent(type=GameEventType.HIT, actor="hero", target="afterimage", amount=5))
        resolve_enemy_turn(state, unmarked, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                           run_prelude=False, run_postlude=False)
        self.assertNotEqual((boss.column, boss.row), anchor)
        self.assertEqual(floor.penitent_gate["onslaught_cycle"]["stage"], "exposed")

        damaging = set(real_attack_cells(floor, boss.prepared_attack_mode, boss.attack_targets))
        unmarked = min(arena_cells - damaging - {(boss.column, boss.row)})
        floor.player_column, floor.player_row = unmarked
        state.clear_events()
        resolve_enemy_turn(state, unmarked, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                           run_prelude=False, run_postlude=False)
        cycle = floor.penitent_gate["onslaught_cycle"]
        self.assertEqual(cycle["stage"], "exposed")
        self.assertEqual(cycle["waves_completed"], 4)
        self.assertEqual(boss.prepared_attack_mode, "penitent_onslaught")
        self.assertFalse(cinematic_active(floor))

        state.clear_events()
        hit_cell = boss.column, boss.row
        state.emit(GameEvent(type=GameEventType.HIT, actor="hero", target=boss.name, destination=hit_cell, amount=5))
        resolve_enemy_turn(state, unmarked, False, enemy_turn_handlers=ACT_THREE_ENEMY_TURN_HANDLERS,
                           run_prelude=False, run_postlude=False)
        self.assertFalse(any(event.type is GameEventType.ATTACK for event in state.events))
        cycle = floor.penitent_gate["onslaught_cycle"]
        self.assertEqual(cycle["stage"], "kneeling")
        self.assertTrue(cinematic_active(floor))
        self.assertFalse(boss.attack_targets)
        self.assertNotIn("strike_trails", floor.penitent_gate)
        advance_pressure_animation(floor.penitent_gate, boss, cycle["started_at"] + KNEEL_MS - 1)
        self.assertEqual(cycle["stage"], "kneeling")
        advance_pressure_animation(floor.penitent_gate, boss, cycle["started_at"] + KNEEL_MS)
        self.assertEqual(cycle["stage"], "recovery")
        self.assertFalse(cinematic_active(floor))

        state.clear_events()
        for _ in range(2):
            self.assertTrue(advance_pressure_turn(state, boss))
        self.assertEqual(cycle["stage"], "rising")
        self.assertTrue(cinematic_active(floor))
        advance_pressure_animation(floor.penitent_gate, boss, cycle["started_at"] + RISE_MS - 1)
        self.assertEqual(cycle["stage"], "rising")
        advance_pressure_animation(floor.penitent_gate, boss, cycle["started_at"] + RISE_MS)
        for _ in range(ONSLAUGHT_COOLDOWN):
            self.assertFalse(advance_pressure_turn(state, boss))
            self.assertEqual(floor.penitent_gate["onslaught_cycle"]["stage"], "cooldown")
        self.assertFalse(advance_pressure_turn(state, boss))
        self.assertNotIn("onslaught_cycle", floor.penitent_gate)

        take_penitent_turn(state, boss, {unmarked}, set(), {})
        self.assertEqual(floor.penitent_gate["onslaught_cycle"]["stage"], "mobile")
        state.emit(GameEvent(type=GameEventType.HIT, actor="hero", target=boss.name, amount=5))
        self.assertTrue(advance_pressure_turn(state, boss))
        self.assertEqual(floor.penitent_gate["onslaught_cycle"]["stage"], "kneeling")
        self.assertEqual(floor.penitent_gate["onslaught_cycle"]["remaining"], 2)

    def test_ground_details_01_draws_over_02_for_both_map_layer_orders(self):
        from acts.act_three.presentation.tile_layers import layer_names_by_prefix

        for suffixes in (("01", "02"), ("02", "01")):
            floor = SimpleNamespace(tile_layers=dict.fromkeys(
                ("Ground", *(f"GroundDetails_{number}" for number in suffixes),
                 *(f"secret_room_GroundDetails_{number}" for number in suffixes), "WallsFront")
            ))
            self.assertEqual(layer_names_by_prefix(floor, "Ground", "GroundDetails", "WallsFront"),
                             ("Ground", "GroundDetails_02", "GroundDetails_01", "WallsFront"))
            self.assertEqual(layer_names_by_prefix(floor, "secret_room_GroundDetails"),
                             ("secret_room_GroundDetails_02", "secret_room_GroundDetails_01"))

    def test_penitent_moves_before_telegraphing_even_when_already_in_range(self):
        from acts.act_three.enemies.penitent_blade.behavior import take_penitent_turn
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from game.state import EnemyState

        state = state_at(START)
        floor = state.floor
        floor.map = ["#######", "#.....#", "#.....#", "#.....#", "#######"]
        floor.barriers = {((2, 2), (2, 3))}
        floor.player_column, floor.player_row = 3, 2
        floor.penitent_gate = {"phase": "first", "bounds": (1, 1, 6, 4)}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=2, row=2,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        floor.enemies = [boss]

        take_penitent_turn(state, boss, {(3, 2), (2, 3)}, set(), {})

        self.assertNotIn((boss.column, boss.row), {(2, 2), (2, 3), (3, 2)})
        self.assertEqual(abs(boss.column - 2) + abs(boss.row - 2), 1)
        self.assertEqual(boss.penitent_blink_started_at, -1)
        self.assertIn((3, 2), boss.attack_targets)
        self.assertIn(boss.prepared_attack_mode, ("penitent_cut", "penitent_lunge"))

    def test_penitent_long_thrust_targets_only_distant_cells_in_late_first_phase(self):
        from acts.act_three.enemies.penitent_blade.behavior import take_penitent_turn
        from acts.act_three.enemies.penitent_blade.settings import CONFIG, LONG_THRUST
        from game.state import EnemyState

        for distance, half_health, second_phase, barrier, occupied_gap, cooldown, expected in (
            (2, True, False, False, False, False, True),
            (3, True, False, False, False, False, True),
            (1, True, False, False, False, False, False),
            (2, False, False, False, False, False, False),
            (2, True, True, False, False, False, False),
            (2, True, False, True, False, False, False),
            (2, True, False, False, True, False, False),
            (2, True, False, False, False, True, False),
        ):
            with self.subTest(distance=distance, half_health=half_health, second_phase=second_phase,
                              barrier=barrier, occupied_gap=occupied_gap, cooldown=cooldown):
                state = state_at(START)
                floor = state.floor
                floor.map = ["#######", "#.....#", "#.....#", "#.....#", "#######"]
                floor.barriers = {((2, 2), (3, 2))} if barrier else set()
                hero = floor.player_column, floor.player_row = 2 + distance, 2
                floor.penitent_gate = {"phase": "second" if second_phase else "first", "bounds": (1, 1, 6, 4)}
                if cooldown:
                    floor.penitent_gate["next_long_thrust_at"] = 1
                boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=2, row=2,
                                              name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
                boss.second_phase_announced = second_phase
                boss.health = boss.max_health // 2 + (not half_health)
                floor.enemies = [boss]
                occupied = {hero, (3, 2)} if occupied_gap else {hero}

                take_penitent_turn(state, boss, occupied, set(), {})

                self.assertEqual(boss.prepared_attack_mode == LONG_THRUST, expected)
                if expected:
                    self.assertEqual((boss.column, boss.row), (2, 2))
                    self.assertEqual(boss.attack_targets, [(4, 2), (5, 2)])
                    delay = floor.penitent_gate["next_long_thrust_at"] - boss.penitent_actions
                    self.assertIn(delay, (4, 5, 6))

    def test_penitent_sidestep_cut_leaves_the_old_cell_open_for_a_melee_counter(self):
        from acts.act_three.enemies.penitent_blade.behavior import real_attack_cells, take_penitent_turn
        from acts.act_three.enemies.penitent_blade.settings import CONFIG, SIDESTEP_CUT
        from game.state import EnemyState
        from logic import can_move_between

        for both_sides_blocked in (False, True):
            with self.subTest(both_sides_blocked=both_sides_blocked):
                state = state_at(START)
                floor = state.floor
                floor.map = ["#######", "#.....#", "#.....#", "#.....#", "#######"]
                floor.barriers = {((2, 1), (2, 2))}
                floor.penitent_gate = {"phase": "first", "bounds": (1, 1, 6, 4)}
                hero = floor.player_column, floor.player_row = 3, 2
                origin = (2, 2)
                boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=origin[0], row=origin[1],
                                              name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
                boss.health = boss.max_health // 2
                floor.enemies = [boss]
                occupied = {hero, (2, 3)} if both_sides_blocked else {hero}

                take_penitent_turn(state, boss, occupied, set(), {})

                if both_sides_blocked:
                    self.assertNotEqual(boss.prepared_attack_mode, SIDESTEP_CUT)
                else:
                    self.assertEqual((boss.column, boss.row), (2, 3))
                    self.assertEqual(boss.penitent_blink_started_at, -1)
                    self.assertEqual(boss.prepared_attack_mode, SIDESTEP_CUT)
                    self.assertEqual(boss.penitent_direction, "right")
                    self.assertEqual(real_attack_cells(floor, SIDESTEP_CUT, boss.attack_targets), [(3, 3), hero])
                    self.assertTrue(can_move_between(floor.map, *hero, *origin, floor.barriers))
                    self.assertNotIn(origin, boss.attack_targets)
                    delay = floor.penitent_gate["next_sidestep_cut_at"] - boss.penitent_actions
                    self.assertIn(delay, (3, 4, 5))

    def test_penitent_scatter_cut_varies_in_size_and_keeps_a_dodge_open(self):
        from acts.act_three.enemies.penitent_blade.behavior import real_attack_cells, take_penitent_turn
        from acts.act_three.enemies.penitent_blade.settings import CONFIG, SCATTER_CUT
        from game.state import EnemyState
        from logic import can_move_between

        for use_high_roll, expected_count in ((False, 3), (True, 6)):
            with self.subTest(expected_count=expected_count):
                state = state_at(START)
                floor = state.floor
                floor.map = ["#######", "#.....#", "#.....#", "#.....#", "#.....#", "#.....#", "#######"]
                floor.barriers = {((4, 2), (4, 3))}
                floor.penitent_gate = {"phase": "first", "bounds": (1, 1, 6, 6)}
                hero = floor.player_column, floor.player_row = 4, 3
                boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=2, row=3,
                                              name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
                boss.penitent_actions = 2
                floor.enemies = [boss]
                occupied = {hero, (5, 4)}

                with (patch("acts.act_three.enemies.penitent_blade.behavior.random.choice", side_effect=lambda cells: cells[0]),
                      patch("acts.act_three.enemies.penitent_blade.behavior.random.randint",
                            side_effect=lambda low, high: high if use_high_roll else low)):
                    take_penitent_turn(state, boss, occupied, set(), {})

                targets = set(boss.attack_targets)
                self.assertEqual(boss.prepared_attack_mode, SCATTER_CUT)
                self.assertEqual(len(targets), expected_count)
                self.assertIn(hero, targets)
                self.assertEqual(set(real_attack_cells(floor, SCATTER_CUT, boss.attack_targets)), targets)
                self.assertTrue(all(3 <= col <= 5 and 2 <= row <= 4 for col, row in targets))
                self.assertTrue(targets.isdisjoint({(4, 2), (5, 3), (5, 4)}))
                self.assertTrue(can_move_between(floor.map, *hero, 5, 3, floor.barriers))
                delay = floor.penitent_gate["next_scatter_cut_at"] - boss.penitent_actions
                self.assertEqual(delay, 7 if use_high_roll else 4)

    def test_penitent_legacy_health_scales_once_without_resetting_the_current_bar(self):
        from acts.act_three.enemies.penitent_blade.encounter import advance
        from acts.act_three.enemies.penitent_blade.settings import CONFIG, LONG_THRUST, SCATTER_CUT, SIDESTEP_CUT
        from game.state import EnemyState

        state = state_at(START)
        floor = state.floor
        floor.penitent_gate = {"phase": "first"}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=2, row=2,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        boss.max_health, boss.health = 420, 210
        boss.damage_by_mode = {mode: damage for mode, damage in boss.damage_by_mode.items()
                               if mode not in (LONG_THRUST, SCATTER_CUT, SIDESTEP_CUT)}
        floor.enemies = [boss]

        for now in (100, 200):
            advance(state, now)
            self.assertEqual((boss.max_health, boss.health), (520, 260))
            self.assertEqual(boss.damage_by_mode, CONFIG["damage_by_mode"])

    def test_penitent_second_phase_starts_with_three_separate_strikes_when_in_range(self):
        from acts.act_three.enemies.penitent_blade.behavior import real_attack_cells, take_penitent_turn
        from acts.act_three.enemies.penitent_blade.settings import CONFIG
        from game.state import EnemyState

        state = state_at(START)
        floor = state.floor
        floor.map = ["#######", "#.....#", "#.....#", "#.....#", "#######"]
        floor.barriers = {((3, 1), (3, 2))}
        floor.player_column, floor.player_row = 3, 2
        floor.penitent_gate = {"phase": "second", "bounds": (1, 1, 6, 4)}
        boss = EnemyState.from_config(enemy_type="the_penitent_blade", column=1, row=2,
                                      name=CONFIG["display_name"], config=CONFIG, belongs_to_boss_group=False)
        boss.second_phase_announced = True
        floor.enemies = [boss]

        take_penitent_turn(state, boss, {(3, 2)}, set(), {})

        self.assertEqual(boss.prepared_attack_mode, "penitent_feint")
        self.assertEqual(len(set(boss.attack_targets)), 3)
        self.assertNotIn((3, 1), boss.attack_targets)
        self.assertEqual({target for _, target, _ in floor.penitent_gate["feint"]["strikes"]}, set(boss.attack_targets))
        real = real_attack_cells(floor, boss.prepared_attack_mode, boss.attack_targets)
        self.assertEqual(len(real), 1)
        self.assertIn(real[0], boss.attack_targets)

    def test_penitent_throw_stops_at_a_sealed_edge(self):
        from acts.act_three.enemies.penitent_blade.encounter import start_throw

        state = state_at(START)
        floor = state.floor
        floor.map = ["########", "#......#", "########"]
        floor.player_column, floor.player_row = 3, 1
        floor.penitent_gate = {"bounds": (1, 1, 7, 2), "phase": "second"}
        floor.enemies = []
        floor.chests = []
        floor.breakable_crates = []
        floor.barriers = {((4, 1), (5, 1))}
        start_throw(state, SimpleNamespace(column=2), now=100)
        self.assertEqual(floor.penitent_gate["throw"]["destination"], (4, 1))
        self.assertEqual(floor.penitent_gate["phase"], "throw")
        self.assertTrue(floor.penitent_gate["grab_used"])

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
