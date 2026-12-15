from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from application.run_session import _create_registry
from acts.act_three.items.use import advance_regeneration, use_belt_item
from acts.act_three.rune_master.state import RuneCard
from acts.act_two.consumables import store_act_two_consumable
from enemies import ENEMY_TYPES
from game.factories import create_floor_state
from game.persistence.state_codec import decode_state, encode_state
from game.state import EnemyState, GameState, PlayerState
from levels import FLOOR_CONFIGS
from systems.bleeding import apply_bleed
from systems.enemy_turn import _advance_enemy_bleed


class SaveCompatibilityChecks(unittest.TestCase):
    def setUp(self):
        self.registry = _create_registry()

    def snapshot(self, value):
        saved = encode_state(value, self.registry, lambda item: None)
        saved["schema"] = "0" * 64
        return saved

    def restore(self, saved):
        return decode_state(saved, self.registry, lambda item: None)

    def test_old_player_gets_new_rune_fields_without_losing_progress(self):
        player = PlayerState(40, 15, 4, 6, subclass="assassin", gold_count=83)
        del player.act_three.ability_runes
        del player.act_three.ultimate_bonus_strikes_awarded
        del player.act_three.archer_mirror_actions
        restored = self.restore(self.snapshot(player))
        self.assertEqual(restored.health, 15)
        self.assertEqual(restored.gold_count, 83)
        self.assertEqual(restored.act_three.ability_runes, {})
        self.assertEqual(restored.act_three.archer_mirror_actions, [])
        self.assertIs(restored.act_three.ultimate_bonus_strikes_awarded, False)
        self.assertIn("ultimate_bonus_strikes_awarded", vars(restored.act_three))

    def test_existing_runes_and_carnage_bonus_are_preserved(self):
        player = PlayerState(40, 15, 4, 6)
        player.act_three.ability_runes["f"] = "rune_of_carnage"
        player.ultimate_bonus_strikes_awarded = True
        restored = self.restore(self.snapshot(player))
        self.assertEqual(restored.act_three.ability_runes, {"f": "rune_of_carnage"})
        self.assertTrue(restored.ultimate_bonus_strikes_awarded)

    def test_active_bleed_and_regeneration_resume_after_save(self):
        index = next(i for i, config in enumerate(FLOOR_CONFIGS) if config["act"] == 3)
        floor = create_floor_state(index)
        player = PlayerState(40, 12, 4, 6, player_class="rogue", subclass="archer")
        player.act_three.inventory_unlocked = True
        state = GameState(index, floor, player, [])
        target = EnemyState.from_config("goblin", 1, 1, "Bleeding goblin", ENEMY_TYPES["goblin"], False)
        floor.enemies.append(target)
        apply_bleed(target, damage=1, turns=3)
        self.assertTrue(store_act_two_consumable(player, "regeneration_draught", 0))
        self.assertTrue(use_belt_item(state, 0, None, 0))
        advance_regeneration(state)

        saved = encode_state(state, self.registry, lambda item: None)
        restored = self.restore(saved)
        restored_target = restored.floor.enemies[-1]
        self.assertEqual(restored_target.name, target.name)
        self.assertEqual((restored_target.bleed_turns, restored_target.bleed_damage), (3, 1))
        self.assertEqual(restored.player.act_three.regeneration_ticks, player.act_three.regeneration_ticks)
        self.assertEqual(restored.player.health, player.health)
        health_before_regeneration = player.health

        for run, enemy in ((state, target), (restored, restored_target)):
            health_before_tick = enemy.health
            _advance_enemy_bleed(run, enemy)
            advance_regeneration(run)
            self.assertEqual(enemy.health, health_before_tick - 1)
            self.assertEqual(enemy.bleed_turns, 2)
        self.assertGreater(player.health, health_before_regeneration)
        self.assertEqual(restored.player.health, player.health)
        self.assertEqual(restored.player.act_three.regeneration_ticks, player.act_three.regeneration_ticks)

    def test_nested_cycles_and_shared_references_are_preserved(self):
        players = [PlayerState(40, 15, 4, 6), PlayerState(40, 20, 4, 6)]
        for player in players:
            del player.act_three.ability_runes
        saved = {"players": players, "same_player": players[0]}
        saved["self"] = saved
        restored = self.restore(self.snapshot(saved))
        self.assertIs(restored["self"], restored)
        self.assertIs(restored["same_player"], restored["players"][0])
        restored["players"][0].act_three.ability_runes["q"] = "rune_of_displacement"
        self.assertEqual(restored["players"][1].act_three.ability_runes, {})

    def test_frozen_cards_get_new_default_fields(self):
        card = RuneCard("rune", "q", "Rune", "Description")
        object.__delattr__(card, "icon_paths")
        object.__delattr__(card, "placeholder")
        restored = self.restore(self.snapshot(card))
        self.assertEqual(restored.icon_paths, ())
        self.assertIs(restored.placeholder, False)

    def test_missing_required_fields_are_rejected(self):
        player = PlayerState(40, 15, 4, 6)
        del player.health
        with self.assertRaisesRegex(ValueError, "Missing required saved field: PlayerState.health"):
            self.restore(self.snapshot(player))

    def test_unregistered_types_are_rejected(self):
        saved = self.snapshot(PlayerState(40, 15, 4, 6))
        del self.registry["game.state.PlayerState"]
        with self.assertRaisesRegex(Exception, "Unsupported saved type: game.state.PlayerState"):
            self.restore(saved)

    def test_unknown_formats_and_malformed_headers_are_rejected(self):
        for key, value in (("format", "crypta-state-999"), ("schema", None), ("schema", "invalid")):
            with self.subTest(key=key, value=value):
                saved = self.snapshot(PlayerState(40, 15, 4, 6))
                saved[key] = value
                with self.assertRaisesRegex(ValueError, "incompatible"):
                    self.restore(saved)


if __name__ == "__main__":
    unittest.main()
