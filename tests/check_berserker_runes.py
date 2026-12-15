from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pygame

from acts.act_three.abilities.berserker import (
    perform_berserker_crushing_leap,
    request_berserker_last_rage, update_berserker_crushing_leap_preview,
)
from acts.act_three.abilities.berserker_runes import devastation_cells, record_rage_damage, spin_duration
from acts.act_three.abilities.last_rage import consume_last_rage_hit, migrate_last_rage
from acts.act_three.presentation.berserker.crushing_leap import rending_spin_world_position
from acts.act_three.presentation.berserker.rune_effects import draw_berserker_rune_effects, draw_devastation
from acts.act_three.presentation.world.player_state import create_player_render_state
from acts.act_three.rune_master.catalog import upgrade_choices
from acts.act_three.rune_master.selection import apply_rune
from application.run_session import _create_registry
from game.healing import heal_player
from game.persistence.state_codec import decode_state, encode_state
from systems.enemy_turn import _advance_enemy_bleed
from systems.player_actions import try_use_potion
from systems.player_combat import attack_enemy, damage_player, resolve_enemy_defeat
from tests.check_act_three_runes import enemy, equip, state


def berserker(enemies=()):
    game = state("berserker", enemies)
    game.player.player_class = "warrior"
    return game


class BerserkerRuneChecks(unittest.TestCase):
    def setUp(self):
        for target in ("drop_from_monster", "try_spawn_enemy_after_death", "release_mimic_loot"):
            mock = patch(f"systems.player_combat.{target}")
            mock.start()
            self.addCleanup(mock.stop)
        roll = patch("systems.player_combat.roll_player_damage", side_effect=lambda low, high: low)
        roll.start()
        self.addCleanup(roll.stop)

    def spin(self, game, rune):
        equip(game, "q", rune)
        game.player.berserker_crushing_leap_aiming = True
        self.assertTrue(update_berserker_crushing_leap_preview(game, (8, 5)))
        self.assertTrue(perform_berserker_crushing_leap(game, 100, lambda *args: None))

    def rage(self, game, rune):
        equip(game, "f", rune)
        self.assertTrue(request_berserker_last_rage(game, 100))

    def test_catalog_has_two_real_runes_per_slot(self):
        game = berserker()
        for slot in ("q", "f"):
            cards = upgrade_choices(game.player, slot)
            self.assertEqual(len(cards), 2)
            for card in cards:
                self.assertFalse(card.placeholder)
                self.assertTrue(apply_rune(game, card))
                self.assertTrue(all(Path(path).is_file() for path in card.icon_paths[:2]))

    def test_blood_wheel_bleeds_for_three_turns(self):
        foe = enemy("target", 6, 5)
        game = berserker([foe])
        self.spin(game, "rune_of_blood_wheel")
        self.assertEqual((foe.health, foe.bleed_damage, foe.bleed_turns), (96, 1, 3))
        for _ in range(3):
            _advance_enemy_bleed(game, foe)
        self.assertEqual((foe.health, foe.bleed_turns), (93, 0))

    def test_blood_wheel_does_not_bleed_dodged_hits(self):
        foe = enemy("target", 6, 5)
        foe.dodge_chance = 1
        game = berserker([foe])
        self.spin(game, "rune_of_blood_wheel")
        self.assertEqual((foe.health, foe.bleed_turns), (100, 0))

    def test_large_enemy_is_hit_once_by_each_rotation(self):
        foe = enemy("large", 6, 5)
        foe.footprint_width = 2
        game = berserker([foe])
        self.spin(game, "rune_of_devastation")
        self.assertEqual(foe.health, 94)

    def test_devastation_hits_all_eight_cells_only(self):
        foes = [enemy(f"near-{dx}-{dy}", 8 + dx, 5 + dy)
                for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
        far = enemy("far", 8, 7)
        game = berserker([*foes, far])
        self.spin(game, "rune_of_devastation")
        self.assertEqual((game.floor.player_column, game.floor.player_row), (8, 5))
        for foe in foes:
            self.assertEqual(foe.health, 94 if foe.column == 7 and foe.row == 5 else 98)
        self.assertEqual(far.health, 100)

    def test_devastation_cannot_hit_through_barriers(self):
        game = berserker()
        game.floor.barriers.add(((5, 5), (6, 5)))
        self.assertNotIn((6, 5), devastation_cells(game.floor))
        self.assertNotIn((6, 6), devastation_cells(game.floor))

    def test_second_rotation_keeps_player_at_destination(self):
        game = berserker()
        self.spin(game, "rune_of_devastation")
        self.assertEqual(spin_duration(game.player), 1000)
        self.assertEqual(rending_spin_world_position(game.player, 900, 64), (512, 320))
        render = create_player_render_state(game.player, None, 0, 900)
        self.assertTrue(render.berserker_spin_active)
        self.assertIsNone(rending_spin_world_position(game.player, 1100, 64))

    def test_second_wind_uses_actual_damage_and_heals_only_at_end(self):
        foe = enemy("target", 6, 5, 2)
        game = berserker([foe])
        game.player.health = 1
        self.rage(game, "rune_of_second_wind")
        attack_enemy(game, foe, 100, 100, 0)
        self.assertAlmostEqual(game.player.act_three.berserker_deferred_healing, 0.2)
        record_rage_damage(game.player, 98)
        self.assertEqual(game.player.health, 1)
        self.assertEqual(heal_player(game.player, 30), 0)
        for _ in range(7):
            damage_player(game, 100)
            self.assertEqual(game.player.health, 1)
        self.assertEqual(damage_player(game, 100), 0)
        self.assertEqual(game.player.health, 11)
        self.assertEqual(game.player.act_three.berserker_deferred_healing, 0)
        consume_last_rage_hit(game)
        self.assertEqual(game.player.health, 11)

    def test_second_wind_healing_cannot_exceed_forty_percent(self):
        game = berserker()
        game.player.health = 1
        self.rage(game, "rune_of_second_wind")
        record_rage_damage(game.player, 10000)
        for _ in range(8):
            damage_player(game, 100)
        self.assertEqual(game.player.health, 17)

    def test_bleed_contributes_to_second_wind(self):
        foe = enemy("target", 6, 5)
        game = berserker([foe])
        self.rage(game, "rune_of_second_wind")
        foe.bleed_damage, foe.bleed_turns = 10, 3
        _advance_enemy_bleed(game, foe)
        self.assertEqual(game.player.act_three.berserker_deferred_healing, 1)

    def test_death_wish_adds_damage_without_healing(self):
        foe = enemy("target", 6, 5, 1000)
        game = berserker([foe])
        self.rage(game, "rune_of_death_wish")
        self.assertEqual(game.player.health, 1)
        attack_enemy(game, foe, 100, 100, 0)
        self.assertEqual(foe.health, 797)
        self.assertEqual(heal_player(game.player, 40), 0)
        damage_player(game, 100)
        self.assertEqual(game.player.health, 1)

    def test_death_wish_extends_only_twice_and_rewards_are_idempotent(self):
        foes = [enemy(str(index), 6, 5, 1) for index in range(4)]
        game = berserker(foes)
        self.rage(game, "rune_of_death_wish")
        for foe in foes:
            self.assertTrue(attack_enemy(game, foe, 4, 4, 0))
            resolve_enemy_defeat(game, foe)
            resolve_enemy_defeat(game, foe)
        self.assertEqual(game.player.berserker_last_rage_hits, 10)
        self.assertEqual(game.player.act_three.berserker_rage_extensions, 2)
        for _ in range(10):
            damage_player(game, 100)
        self.assertEqual(game.player.health, 1)
        self.assertEqual(heal_player(game.player, 3), 3)

    def test_blood_hunger_cannot_bypass_rage_healing_restrictions(self):
        for rune in ("rune_of_death_wish", "rune_of_second_wind"):
            with self.subTest(rune=rune):
                foe = enemy("target", 6, 5, 1000)
                game = berserker([foe])
                game.player.health = 1
                game.player.act_two.bloody_pact_id = "blood_hunger"
                self.rage(game, rune)
                attack_enemy(game, foe, 100, 100, 0)
                self.assertEqual(game.player.health, 1)
                self.assertEqual(game.player.act_two.blood_hunger_healing_progress, 0)

    def test_healing_items_are_not_consumed_during_death_wish(self):
        from acts.act_three.items.use import use_belt_item

        game = berserker()
        self.rage(game, "rune_of_death_wish")
        for item in ("potion", "healing_scroll", "regeneration_draught", "ironblood_tonic"):
            game.player.act_two.consumable_slots = [item]
            self.assertFalse(use_belt_item(game, 0, None, 200))
            self.assertEqual(game.player.act_two.consumable_slots, [item])
        game.player.act_two.consumable_slots = ["potion"]
        self.assertFalse(try_use_potion(game, 0))

    def test_regular_last_rage_allows_healing_and_protects_eight_hits(self):
        game = berserker()
        game.player.health = 5
        self.assertTrue(request_berserker_last_rage(game, 100))
        self.assertEqual(game.player.berserker_last_rage_hits, 8)
        self.assertEqual(heal_player(game.player, 5), 5)

    def test_eighth_hit_is_protected_and_ninth_hit_can_kill(self):
        game = berserker()
        self.assertTrue(request_berserker_last_rage(game, 100))
        for remaining in range(7, -1, -1):
            damage_player(game, 999)
            self.assertEqual(game.player.health, 1)
            self.assertEqual(game.player.berserker_last_rage_hits, remaining)
        self.assertEqual(game.player.berserker_last_rage_charge, 0)
        damage_player(game, 999)
        self.assertEqual(game.player.health, 0)

    def test_damage_over_time_consumes_protection_at_one_hp(self):
        game = berserker()
        self.rage(game, "rune_of_death_wish")
        for kind in ("fire", "bleed", "physical"):
            self.assertEqual(damage_player(game, 5, kind), 0)
        self.assertEqual(game.player.berserker_last_rage_hits, 5)

    def test_zero_damage_and_outgoing_attacks_do_not_consume_hits(self):
        foe = enemy("target", 6, 5, 1000)
        game = berserker([foe])
        self.rage(game, "rune_of_second_wind")
        for _ in range(20):
            damage_player(game, 0)
            attack_enemy(game, foe, 4, 4, 0)
        self.assertEqual(game.player.berserker_last_rage_hits, 8)

    def test_new_save_preserves_spent_hits_and_rune_extensions(self):
        game = berserker()
        self.rage(game, "rune_of_death_wish")
        for _ in range(3):
            damage_player(game, 100)
        registry = _create_registry()
        saved = encode_state(game.player, registry, lambda item: None)
        restored = decode_state(saved, registry, lambda item: None)
        migrate_last_rage(restored)
        self.assertEqual(restored.berserker_last_rage_hits, 5)
        self.assertEqual(restored.act_three.berserker_rage_rune, "rune_of_death_wish")

    def test_legacy_active_rage_migrates_once_without_losing_stored_healing(self):
        game = berserker()
        game.player.act_three.berserker_last_rage_turns = 3
        game.player.act_three.berserker_deferred_healing = 7.5
        del game.player.act_three.berserker_last_rage_hits
        registry = _create_registry()
        snapshot = encode_state(game.player, registry, lambda item: None)
        snapshot["schema"] = "0" * 64
        restored = decode_state(snapshot, registry, lambda item: None)
        migrate_last_rage(restored)
        self.assertEqual(restored.berserker_last_rage_hits, 8)
        self.assertEqual(restored.act_three.berserker_deferred_healing, 7.5)
        restored.berserker_last_rage_hits = 2
        migrate_last_rage(restored)
        self.assertEqual(restored.berserker_last_rage_hits, 2)
        self.assertEqual(restored.act_three.berserker_last_rage_turns, 0)

    def test_status_counter_uses_hits(self):
        from acts.act_three.presentation.hud.status_effects import _active_statuses

        game = berserker()
        self.rage(game, "rune_of_death_wish")
        status = next(status for status in _active_statuses(game.player) if status.key == "last_rage")
        self.assertEqual((status.count, status.unit), (8, "hits"))

    def test_new_state_survives_save_and_restore(self):
        game = berserker()
        self.rage(game, "rune_of_second_wind")
        record_rage_damage(game.player, 37)
        registry = _create_registry()
        saved = encode_state(game.player, registry, lambda item: None)
        restored = decode_state(saved, registry, lambda item: None)
        self.assertAlmostEqual(restored.act_three.berserker_deferred_healing, 3.7)
        self.assertEqual(restored.act_three.berserker_rage_rune, "rune_of_second_wind")

    def test_rune_effects_render_without_display(self):
        surface = pygame.Surface((640, 640), pygame.SRCALPHA)
        game = berserker()
        for rune in ("rune_of_second_wind", "rune_of_death_wish"):
            game.player.berserker_last_rage_hits = 0
            self.rage(game, rune)
            for tick in (101, 270, 550, 900):
                surface.fill((0, 0, 0, 0))
                self.assertTrue(draw_berserker_rune_effects(surface, game.player, (220, 220), 0, 0, tick))
                self.assertGreater(surface.get_bounding_rect().width, 0)
        for tick in (40, 120, 240, 350):
            surface.fill((0, 0, 0, 0))
            draw_devastation(surface, (220, 220), 0, 0, tick, 64)
            self.assertGreater(surface.get_bounding_rect().width, 0)

    def test_activation_effect_handles_both_palettes_and_duration_edges(self):
        from acts.act_three.presentation.berserker.effect_brushes import ASH, BLOOD
        from acts.act_three.presentation.berserker.last_rage import draw_last_rage_activation_effect

        surface = pygame.Surface((640, 640), pygame.SRCALPHA)
        for palette in (ASH, BLOOD):
            for elapsed in (-1, 1040, 1200):
                surface.fill((0, 0, 0, 0))
                draw_last_rage_activation_effect(surface, (220, 220), elapsed, 1040, 72, palette)
                self.assertEqual(surface.get_bounding_rect().width, 0)
            for elapsed in (120, 380, 800, 1039):
                surface.fill((0, 0, 0, 0))
                draw_last_rage_activation_effect(surface, (220, 220), elapsed, 1040, 72, palette)
                self.assertGreater(surface.get_bounding_rect().width, 0)

    def test_regular_rage_and_both_spin_phases_render_through_game_hooks(self):
        from acts.act_three.presentation.berserker.crushing_leap import draw_rending_spin_effect
        from acts.act_three.presentation.status_effects import (
            _draw_berserker_rage_effect, _draw_berserker_last_rage_effect,
        )

        surface = pygame.Surface((1024, 768), pygame.SRCALPHA)
        for stage in (1, 2):
            surface.fill((0, 0, 0, 0))
            _draw_berserker_rage_effect(surface, 220, 220, 550, stage)
            self.assertGreater(surface.get_bounding_rect().width, 0)
        _draw_berserker_last_rage_effect(surface, 220, 220, 550)
        game = berserker()
        self.spin(game, "rune_of_devastation")
        for tick in (420, 800, 1099):
            surface.fill((0, 0, 0, 0))
            draw_rending_spin_effect(surface, game.player, 0, 0, tick, 72)
            self.assertGreater(surface.get_bounding_rect().width, 0)


if __name__ == "__main__":
    unittest.main()
