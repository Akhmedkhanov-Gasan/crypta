from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.abilities.charges import ability_is_passive
from acts.act_three.abilities.paladin import (
    is_valid_paladin_shield_charge_target, perform_paladin_shield_charge,
    request_paladin_shield_charge, update_paladin_shield_charge_preview,
)
from acts.act_three.abilities.paladin_runes import effective_dodge_chance, migrate_paladin_ultimate
from acts.act_three.abilities.progression import unlock_ability_slot
from acts.act_three.abilities.paladin_sacred_ground import (
    perform_paladin_sacred_ground, request_paladin_sacred_ground, resolve_paladin_sacred_ground,
)
from acts.act_three.combat.paladin import add_paladin_block_chance
from acts.act_three.presentation.paladin.rune_effects import draw_crusade_activation, draw_paladin_rune_effects
from acts.act_three.rune_master.catalog import upgrade_choices
from acts.act_three.rune_master.selection import apply_rune
from acts.act_three.settings import PALADIN_SACRED_GROUND_CHARGES, PALADIN_SACRED_GROUND_IMPACT_MS
from application.run_session import _create_registry
from game.persistence.state_codec import decode_state, encode_state
from settings import WARRIOR_IMPACT_BLOCK_CHANCE
from systems.player_combat import attack_enemy, try_block_enemy_attack
from tests.check_act_three_runes import enemy, equip, state


def paladin(enemies=()):
    game = state("paladin", enemies)
    game.player.player_class = "warrior"
    return game


class PaladinRuneChecks(unittest.TestCase):
    def setUp(self):
        roll = patch("systems.player_combat.roll_player_damage", side_effect=lambda low, high: low)
        roll.start()
        self.addCleanup(roll.stop)
        for target in ("drop_from_monster", "try_spawn_enemy_after_death", "release_mimic_loot"):
            mocked = patch(f"systems.player_combat.{target}")
            mocked.start()
            self.addCleanup(mocked.stop)

    def ultimate(self, game, rune=None):
        if rune:
            equip(game, "f", rune)
        self.assertTrue(request_paladin_sacred_ground(game, 100))
        self.assertTrue(perform_paladin_sacred_ground(game, 100 + PALADIN_SACRED_GROUND_IMPACT_MS))

    def ram(self, game, target=(9, 5)):
        equip(game, "q", "rune_of_battering_ram")
        self.assertTrue(request_paladin_shield_charge(game))
        self.assertTrue(update_paladin_shield_charge_preview(game, target))
        self.assertTrue(perform_paladin_shield_charge(game, 100, lambda *args: None))

    def test_catalog_and_all_icons_are_connected(self):
        game = paladin()
        for slot in ("q", "f"):
            cards = upgrade_choices(game.player, slot)
            self.assertEqual(len(cards), 2)
            for card in cards:
                self.assertFalse(card.placeholder)
                self.assertTrue(apply_rune(game, card))
                self.assertTrue(all(Path(path).is_file() for path in card.icon_paths[:2]))

    def test_tower_shield_stacks_guard_and_impact(self):
        game = paladin()
        equip(game, "q", "rune_of_tower_shield")
        self.assertAlmostEqual(add_paladin_block_chance(game.player, 0), 0.5)
        self.assertAlmostEqual(add_paladin_block_chance(game.player, WARRIOR_IMPACT_BLOCK_CHANCE),
                               min(0.65, 0.5 + WARRIOR_IMPACT_BLOCK_CHANCE))
        self.assertEqual(add_paladin_block_chance(game.player, 1), 0.65)

    def test_regular_guard_keeps_its_existing_cap(self):
        self.assertEqual(add_paladin_block_chance(paladin().player, 1), 0.4)

    def test_tower_shield_is_passive_and_does_not_start_charge(self):
        game = paladin()
        equip(game, "q", "rune_of_tower_shield")
        self.assertTrue(ability_is_passive(game.player, "q"))
        self.assertFalse(request_paladin_shield_charge(game))
        self.assertFalse(game.player.paladin_shield_charge_aiming)

    def test_tower_shield_reduces_damage(self):
        foe = enemy("target", 6, 5, 1000)
        game = paladin([foe])
        equip(game, "q", "rune_of_tower_shield")
        attack_enemy(game, foe, 100, 100, 0)
        self.assertEqual(foe.health, 925)

    def test_tower_damage_penalty_remains_effective_at_low_damage(self):
        foe = enemy("target", 6, 5)
        game = paladin([foe])
        equip(game, "q", "rune_of_tower_shield")
        for _ in range(5):
            attack_enemy(game, foe, 2, 2, 0)
        self.assertEqual(foe.health, 93)

    def test_crusade_replaces_zone_and_forbids_all_block_and_dodge(self):
        game = paladin()
        equip(game, "q", "rune_of_tower_shield")
        game.player.selected_rune_id = "rune_of_impact"
        game.player.dodge_chance = 1
        self.ultimate(game, "rune_of_fervent_crusade")
        self.assertEqual(game.player.act_three.paladin_crusade_hits, 6)
        self.assertEqual(game.player.paladin_sacred_ground_cells, [])
        self.assertEqual(effective_dodge_chance(game.player), 0)
        with patch("systems.player_combat.random.random", return_value=0):
            self.assertFalse(try_block_enemy_attack(game, "enemy"))

    def test_crusade_spends_six_successful_hits_and_restores_defenses(self):
        foe = enemy("target", 6, 5, 1000)
        game = paladin([foe])
        game.player.dodge_chance = 0.5
        game.player.debug_unlimited_abilities = False
        unlock_ability_slot(game.player, "f")
        self.ultimate(game, "rune_of_fervent_crusade")
        for _ in range(6):
            attack_enemy(game, foe, 4, 4, 0)
            self.assertEqual(game.player.paladin_sacred_ground_charge, 0)
        self.assertEqual(foe.health, 958)
        self.assertEqual(game.player.act_three.paladin_crusade_hits, 0)
        self.assertEqual(effective_dodge_chance(game.player), 0.5)
        self.assertEqual(add_paladin_block_chance(game.player, 0), 0.25)
        attack_enemy(game, foe, 4, 4, 0)
        self.assertEqual(foe.health, 954)
        self.assertEqual(game.player.paladin_sacred_ground_charge, 1)

    def test_crusade_misses_do_not_spend_hits(self):
        foe = enemy("target", 6, 5)
        foe.dodge_chance = 1
        game = paladin([foe])
        self.ultimate(game, "rune_of_fervent_crusade")
        attack_enemy(game, foe, 4, 4, 0)
        self.assertEqual(game.player.act_three.paladin_crusade_hits, 6)
        self.assertEqual(game.player.paladin_sacred_ground_charge, 0)

    def test_zone_does_not_expire_on_empty_turns(self):
        game = paladin()
        self.ultimate(game)
        for _ in range(100):
            self.assertEqual(resolve_paladin_sacred_ground(game), 0)
        self.assertEqual(game.player.paladin_sacred_ground_hits, 6)
        self.assertEqual(len(game.player.paladin_sacred_ground_cells), 9)

    def test_zone_counts_each_enemy_once_per_pulse(self):
        foes = [enemy("first", 6, 5), enemy("second", 5, 6), enemy("large", 4, 4)]
        foes[-1].footprint_width = 2
        game = paladin(foes)
        self.ultimate(game)
        self.assertEqual(game.player.paladin_sacred_ground_hits, 3)
        self.assertEqual([foe.health for foe in foes], [98, 98, 98])

    def test_zone_stops_exactly_at_its_last_hit(self):
        first, second = enemy("first", 6, 5), enemy("second", 5, 6)
        game = paladin([first, second])
        self.ultimate(game)
        game.player.paladin_sacred_ground_hits = 1
        self.assertEqual(resolve_paladin_sacred_ground(game), 1)
        self.assertEqual((first.health, second.health), (96, 98))
        self.assertEqual(game.player.paladin_sacred_ground_cells, [])
        self.assertEqual(resolve_paladin_sacred_ground(game), 0)

    def test_sanctuary_heals_and_stuns_each_damaged_enemy(self):
        foes = [enemy("first", 6, 5), enemy("second", 5, 6)]
        game = paladin(foes)
        game.player.max_health, game.player.health = 100, 30
        self.ultimate(game, "rune_of_redeeming_sanctuary")
        self.assertEqual(game.player.health, 36)
        self.assertEqual([foe.stun_turns for foe in foes], [1, 1])
        self.assertEqual(game.player.paladin_sacred_ground_hits, 4)

    def test_sanctuary_does_not_heal_or_stun_a_dodged_hit(self):
        foe = enemy("target", 6, 5)
        foe.dodge_chance = 1
        game = paladin([foe])
        game.player.health = 1
        self.ultimate(game, "rune_of_redeeming_sanctuary")
        self.assertEqual((game.player.health, foe.stun_turns), (1, 0))
        self.assertEqual(game.player.paladin_sacred_ground_hits, 6)

    def test_sanctuary_fractional_healing_does_not_exceed_budget_at_low_hp(self):
        foe = enemy("target", 6, 5)
        game = paladin([foe])
        game.player.max_health, game.player.health = 16, 1
        self.ultimate(game, "rune_of_redeeming_sanctuary")
        for _ in range(11):
            resolve_paladin_sacred_ground(game)
        self.assertEqual(game.player.health, 3)

    def test_active_ground_recharges_from_attacks_and_allows_recast(self):
        for rune in (None, "rune_of_redeeming_sanctuary", "rune_of_fervent_crusade"):
            with self.subTest(next_cast_rune=rune):
                foe = enemy("target", 6, 5, 1000)
                game = paladin([foe])
                player = game.player
                player.debug_unlimited_abilities = False
                unlock_ability_slot(player, "f")
                self.ultimate(game, rune if rune == "rune_of_redeeming_sanctuary" else None)
                if rune == "rune_of_fervent_crusade":
                    card = next(card for card in upgrade_choices(player, "f") if card.id == rune)
                    self.assertTrue(apply_rune(game, card))

                remaining_hits = player.paladin_sacred_ground_hits
                self.assertGreater(remaining_hits, 0)
                self.assertEqual(player.paladin_sacred_ground_charge, 0)
                for charge in range(1, PALADIN_SACRED_GROUND_CHARGES + 1):
                    self.assertFalse(request_paladin_sacred_ground(game, 10000))
                    attack_enemy(game, foe, 4, 4, 0)
                    self.assertEqual(player.paladin_sacred_ground_charge, charge)
                self.assertEqual(player.paladin_sacred_ground_hits, remaining_hits)

                game.floor.player_column = 8
                self.assertTrue(request_paladin_sacred_ground(game, 10000))
                self.assertTrue(perform_paladin_sacred_ground(game, 10000 + PALADIN_SACRED_GROUND_IMPACT_MS))
                self.assertEqual(player.paladin_sacred_ground_charge, 0)
                if rune == "rune_of_fervent_crusade":
                    self.assertEqual(player.paladin_sacred_ground_hits, 0)
                    self.assertEqual(player.act_three.paladin_crusade_hits, 6)
                else:
                    self.assertEqual(player.paladin_sacred_ground_anchor, (8, 5))
                    self.assertEqual(player.paladin_sacred_ground_hits, 6)

    def test_recast_replaces_old_ground_and_refills_six_hits(self):
        game = paladin()
        self.ultimate(game)
        game.player.paladin_sacred_ground_hits = 2
        game.floor.player_column = 8
        self.assertTrue(request_paladin_sacred_ground(game, 10000))
        self.assertTrue(perform_paladin_sacred_ground(game, 10000 + PALADIN_SACRED_GROUND_IMPACT_MS))
        self.assertEqual(game.player.paladin_sacred_ground_anchor, (8, 5))
        self.assertEqual(game.player.paladin_sacred_ground_hits, 6)
        self.assertNotIn((4, 4), game.player.paladin_sacred_ground_cells)

    def test_sanctuary_recast_resets_healing_and_spent_hits(self):
        game = paladin()
        self.ultimate(game, "rune_of_redeeming_sanctuary")
        game.player.paladin_sacred_ground_hits = 1
        game.player.act_three.paladin_sanctuary_healing_progress = 0.9
        self.assertTrue(request_paladin_sacred_ground(game, 10000))
        self.assertTrue(perform_paladin_sacred_ground(game, 10000 + PALADIN_SACRED_GROUND_IMPACT_MS))
        self.assertEqual(game.player.paladin_sacred_ground_hits, 6)
        self.assertEqual(game.player.act_three.paladin_sanctuary_healing_progress, 0)

    def test_crusade_recast_replaces_remaining_hits(self):
        game = paladin()
        self.ultimate(game, "rune_of_fervent_crusade")
        game.player.act_three.paladin_crusade_hits = 2
        self.assertTrue(request_paladin_sacred_ground(game, 10000))
        self.assertTrue(perform_paladin_sacred_ground(game, 10000 + PALADIN_SACRED_GROUND_IMPACT_MS))
        self.assertEqual(game.player.act_three.paladin_crusade_hits, 6)
        self.assertEqual(game.player.paladin_sacred_ground_hits, 0)

    def test_zone_does_not_damage_enemies_on_another_floor(self):
        foe = enemy("target", 6, 5)
        game = paladin([foe])
        self.ultimate(game)
        game.floor_index = 1
        self.assertEqual(resolve_paladin_sacred_ground(game), 0)
        self.assertEqual(foe.health, 98)
        self.assertEqual(game.player.paladin_sacred_ground_hits, 5)

    def test_ram_pushes_all_enemies_and_finishes_without_overlap(self):
        foes = [enemy(str(index), index, 5) for index in (6, 7, 8)]
        game = paladin(foes)
        self.ram(game)
        self.assertEqual((game.floor.player_column, game.floor.player_row), (9, 5))
        self.assertEqual([foe.health for foe in foes], [96, 96, 96])
        self.assertTrue(all(foe.row != 5 for foe in foes))
        self.assertEqual([foe.stun_turns for foe in foes], [1, 1, 1])

    def test_ram_collision_deals_extra_damage_and_stops_at_survivor(self):
        foe = enemy("target", 6, 5)
        blocker = enemy("blocker", 7, 5)
        game = paladin([foe, blocker])
        game.floor.map[4] = "######.####"
        game.floor.map[6] = "######.####"
        game.floor.barriers.update({((6, 5), (6, 6)), ((6, 4), (6, 5))})
        self.ram(game)
        self.assertEqual((game.floor.player_column, game.floor.player_row), (5, 5))
        self.assertEqual((foe.health, blocker.health), (94, 100))
        self.assertTrue(game.player.act_three.paladin_ram_impacts[0][2])

    def test_ram_does_not_move_large_or_immobile_enemies(self):
        foe = enemy("target", 6, 5)
        foe.is_immobile = True
        game = paladin([foe])
        self.ram(game)
        self.assertEqual((foe.column, foe.row), (6, 5))
        self.assertEqual((game.floor.player_column, game.floor.player_row), (5, 5))

    def test_base_charge_retains_one_turn_stun(self):
        foe = enemy("target", 6, 5)
        game = paladin([foe])
        request_paladin_shield_charge(game)
        update_paladin_shield_charge_preview(game, (9, 5))
        self.assertEqual(game.player.paladin_shield_charge_target, (6, 5))
        self.assertTrue(perform_paladin_shield_charge(game, 100, lambda *args: None))
        self.assertEqual((foe.health, foe.stun_turns), (96, 1))

    def test_charge_cannot_cross_barriers(self):
        game = paladin()
        request_paladin_shield_charge(game)
        game.floor.barriers.add(((5, 5), (6, 5)))
        self.assertFalse(is_valid_paladin_shield_charge_target(game, (7, 5)))

    def test_ultimate_state_survives_save_and_legacy_zone_migrates(self):
        game = paladin()
        self.ultimate(game, "rune_of_fervent_crusade")
        game.player.act_three.paladin_crusade_hits = 7
        registry = _create_registry()
        restored = decode_state(encode_state(game.player, registry, lambda item: None), registry, lambda item: None)
        migrate_paladin_ultimate(restored)
        self.assertEqual(restored.act_three.paladin_crusade_hits, 6)
        restored.act_three.paladin_crusade_hits = 0
        restored.paladin_sacred_ground_turns = 3
        migrate_paladin_ultimate(restored)
        self.assertEqual(restored.paladin_sacred_ground_hits, 6)
        self.assertEqual(restored.paladin_sacred_ground_turns, 0)

    def test_effects_render_at_multiple_animation_phases(self):
        surface = pygame.Surface((1024, 768), pygame.SRCALPHA)
        game = paladin()
        self.ultimate(game, "rune_of_fervent_crusade")
        game.player.act_three.paladin_rune_block_started_at = 100
        game.player.act_three.paladin_ram_impacts = [(5, 5, True, 100)]
        for tick in (160, 300, 500):
            surface.fill((0, 0, 0, 0))
            draw_paladin_rune_effects(surface, game.player, (360, 360), 0, 0, tick)
            self.assertGreater(surface.get_bounding_rect().width, 0)
        for elapsed in (160, 650, 1200):
            surface.fill((0, 0, 0, 0))
            draw_crusade_activation(surface, (360, 360), elapsed, 1600, 72)
            self.assertGreater(surface.get_bounding_rect().width, 0)


if __name__ == "__main__":
    unittest.main()
