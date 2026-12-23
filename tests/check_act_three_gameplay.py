from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.blacksmith.recipes import IMPLEMENTED_FORGE_RANK
from acts.act_three.forge import can_forge_upgrade, forge_rank, forge_recipe, forge_work, try_forge_upgrade
from acts.act_three.items.inventory import get_inventory_slots, store_inventory_item
from acts.act_three.items.use import use_belt_item
from acts.act_three.player_actions import resolve_act_three_player_action
from acts.act_three.revisit.progress import restore_progress
from acts.act_three.trader_catalog import trader_item
from acts.act_two.consumables import store_act_two_consumable
from acts.act_two.state import RunePuzzlePhase
from enemies import ENEMY_TYPES
from game.events import GameEventType
from game.state import EnemyState, FloorState, GameState, PlayerState
from logic import can_player_move_between, move_enemy


class ActThreeGameplayChecks(unittest.TestCase):
    def test_player_death_allows_skipping_and_exiting_without_waiting(self):
        from acts.act_three.death import DIALOGUE_MS, END_MS, handle_death_event

        hero = PlayerState(40, 0, 1, 1, player_class="rogue", subclass="assassin")
        state = GameState(0, None, hero, [])
        state.act_three.death_scene = {"elapsed": 120, "updated_at": 120}
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        space = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)
        self.assertEqual(handle_death_event(escape, state, 121, None, (1280, 720)), "menu")
        self.assertEqual(handle_death_event(enter, state, 121, None, (1280, 720)), "menu")
        self.assertIsNone(handle_death_event(space, state, 121, None, (1280, 720)))
        self.assertEqual(state.act_three.death_scene["elapsed"], DIALOGUE_MS)
        self.assertEqual(state.act_three.death_scene["updated_at"], 121)
        state.act_three.death_scene["elapsed"] = END_MS - 1
        self.assertIsNone(handle_death_event(space, state, 122, None, (1280, 720)))
        self.assertEqual(state.act_three.death_scene["elapsed"], END_MS)

    def test_revisit_preserves_unclaimed_rune_reward(self):
        for phase, act_two_pact, act_three_pact, claimed in (
            (RunePuzzlePhase.REWARD_AVAILABLE, None, None, False),
            (RunePuzzlePhase.CLAIMED, None, None, True),
            (RunePuzzlePhase.REWARD_AVAILABLE, "broken_seal", None, True),
            (RunePuzzlePhase.REWARD_AVAILABLE, None, "shattered_seal", True),
        ):
            with self.subTest(phase=phase, act_two_pact=act_two_pact, act_three_pact=act_three_pact):
                hero = PlayerState(40, 20, 1, 1, player_class="rogue", subclass="assassin")
                hero.act_two.bloody_pact_id = act_two_pact
                hero.act_three.altar_pact_id = act_three_pact
                pedestal = {}
                floor = SimpleNamespace(act_three_bloody_altar=None, act_three_revisit={"pedestal": pedestal})
                previous = SimpleNamespace(
                    treasury_room=None,
                    rune_room=SimpleNamespace(phase=phase, activated_runes={0, 1, 2}),
                )

                restore_progress(hero, floor, previous)

                self.assertIs(pedestal["claimed"], claimed)
                self.assertEqual(pedestal["activated"], {0, 1, 2})

    def test_forge_completes_every_available_weapon_and_armor_rank(self):
        for upgrade in ("weapon", "armor"):
            hero = PlayerState(40, 20, 10, 10, player_class="rogue", subclass="archer")
            hero.act_three.inventory_unlocked = True
            hero.act_three.blacksmith_quest["completed"] = True
            state = GameState(0, None, hero, [])
            self.assertGreater(IMPLEMENTED_FORGE_RANK, 0)
            self.assertTrue(store_inventory_item(hero, "gemstone"))

            for rank in range(1, IMPLEMENTED_FORGE_RANK + 1):
                with self.subTest(upgrade=upgrade, rank=rank):
                    recipe = forge_recipe(hero, upgrade)
                    self.assertTrue(recipe)
                    materials = [item for item, amount in recipe.items() for _ in range(amount)]
                    if len(materials) > 1:
                        ore = materials.pop()
                        self.assertTrue(store_inventory_item(hero, ore))
                        self.assertTrue(try_forge_upgrade(state, upgrade))
                        self.assertEqual(forge_rank(hero, upgrade), rank - 1)
                        self.assertEqual(forge_work(hero, upgrade)[ore], 1)
                        self.assertNotIn(ore, get_inventory_slots(hero))
                        self.assertFalse(try_forge_upgrade(state, upgrade))
                        self.assertEqual(forge_work(hero, upgrade)[ore], 1)

                    for item in materials:
                        self.assertTrue(store_inventory_item(hero, item))
                    self.assertTrue(try_forge_upgrade(state, upgrade))
                    self.assertEqual(forge_rank(hero, upgrade), rank)
                    self.assertEqual(forge_work(hero, upgrade), {})
                    self.assertEqual([item for item in get_inventory_slots(hero) if item], ["gemstone"])

            next_recipe = forge_recipe(hero, upgrade)
            if next_recipe:
                self.assertTrue(store_inventory_item(hero, next(iter(next_recipe))))
            self.assertFalse(can_forge_upgrade(hero, upgrade))
            self.assertFalse(try_forge_upgrade(state, upgrade))

    def test_trader_healing_description_matches_consumable_effect(self):
        for inventory_unlocked in (False, True):
            for item in ("potion", "healing_scroll"):
                with self.subTest(item=item, inventory_unlocked=inventory_unlocked):
                    hero = PlayerState(40, 10, 10, 10, player_class="rogue", subclass="archer")
                    hero.act_three.inventory_unlocked = inventory_unlocked
                    floor = SimpleNamespace(presentation_act=3, player_column=1, player_row=1)
                    state = GameState(0, floor, hero, [])
                    description = trader_item(hero, item).description
                    amount = re.search(r"Restores (\d+) HP\.", description)
                    self.assertIsNotNone(amount, description)
                    self.assertTrue(store_act_two_consumable(hero, item, 0))
                    self.assertTrue(use_belt_item(state, 0, None, 0))
                    self.assertEqual(hero.health - 10, int(amount.group(1)))
                    self.assertIsNone(hero.act_two.consumable_slots[0])

    def test_hero_and_standard_enemy_agree_on_cardinal_terrain(self):
        for label, tile, barriers, allowed in (
            ("open", ".", (), True),
            ("wall", "#", (), False),
            ("sealed edge", ".", (((1, 1), (2, 1)),), False),
        ):
            with self.subTest(terrain=label):
                grid = ("#####", f"#.{tile}.#", "#####")
                self.assertEqual(can_player_move_between(grid, 1, 1, 2, 1, barriers), allowed)
                enemy_step = move_enemy(grid, {"column": 1, "row": 1}, 3, 1, set(), barriers)
                self.assertEqual(enemy_step, (2, 1) if allowed else (1, 1))

    def test_hero_and_standard_enemy_do_not_enter_an_occupied_cell(self):
        hero = PlayerState(40, 20, 1, 1, player_class="rogue", subclass="assassin")
        enemy = EnemyState.from_config("goblin", 2, 1, "Blocking goblin", ENEMY_TYPES["goblin"], False)
        enemy.dodge_chance = 0
        floor = FloorState(
            map=["#####", "#...#", "#####"], player_column=1, player_row=1,
            enemies=[enemy], chests=[], potions=[], stairs_column=3, stairs_row=1,
            boss_door=None, boss_room=None, boss_columns=[], boss_emitters=[],
            seal_boss_door_during_fight=False, boss_fight_started=False, presentation_act=3,
        )
        state = GameState(0, floor, hero, [])
        resolve_act_three_player_action(
            state, SimpleNamespace(key=pygame.K_RIGHT), (1, 0), None, False, False, 3, None,
        )
        self.assertEqual((floor.player_column, floor.player_row), (1, 1))
        self.assertTrue(any(event.type is GameEventType.HIT and event.target == enemy.name for event in state.events))
        self.assertEqual(move_enemy(floor.map, {"column": 1, "row": 1}, 3, 1, {(2, 1)}), (1, 1))

    def test_armored_goblin_steps_out_of_a_diagonal_stalemate(self):
        from acts.act_three.enemies.armored.behavior import take_armored_turn

        hero = PlayerState(40, 20, 1, 1, player_class="rogue", subclass="assassin")
        goblin = EnemyState.from_config("goblin", 1, 3, "Ironbound Goblin", ENEMY_TYPES["goblin"], False)
        goblin.is_armored = goblin.is_aggro = True
        goblin.move_every = 1
        floor = FloorState(
            map=["#####", "#...#", "#...#", "#...#", "#####"], player_column=2, player_row=2,
            enemies=[goblin], chests=[], potions=[], stairs_column=3, stairs_row=1,
            boss_door=None, boss_room=None, boss_columns=[], boss_emitters=[],
            seal_boss_door_during_fight=False, boss_fight_started=False, presentation_act=3,
            barriers={((1, 2), (2, 2))},
        )
        state = GameState(0, floor, hero, [])

        self.assertTrue(take_armored_turn(state, goblin, {(2, 2)}, set(), {}))
        self.assertEqual((goblin.column, goblin.row), (2, 3))
        self.assertTrue(take_armored_turn(state, goblin, {(2, 2)}, set(), {}))
        self.assertIn((2, 2), goblin.attack_targets)


if __name__ == "__main__":
    unittest.main()
