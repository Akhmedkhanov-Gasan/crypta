from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from acts.act_three.quests.trader import finish_trader_dialogue, trader_dialogue
from acts.act_three.quests.trader_seal import has_guild_seal, prepare_carried_seal
from acts.act_two.consumables import GUILD_SEAL, store_act_two_consumable
from acts.act_two.quests.seal_return import return_to_trader, seal_return_available
from acts.act_two.quests.trader_seal import open_seal_return_prompt
from application.run_session import _create_registry
from game.persistence.state_codec import decode_state, encode_state
from game.state import GameState, PlayerState


class TraderSealChecks(unittest.TestCase):
    def state(self, act=2, seal=True):
        player = PlayerState(40, 15, 4, 6, player_class="rogue")
        floor = SimpleNamespace(
            presentation_act=act,
            map=["#######", "#.....#", "#.....#", "#.....#", "#######"],
            barriers=set(), player_column=1, player_row=2,
            enemies=[], chests=[], breakable_crates=[], spike_traps=[], passages=[],
            stairs_column=5, stairs_row=3, treasury_room=None,
            quest_trader=None, trader=SimpleNamespace(column=4, row=2),
        )
        state = GameState(0, floor, player, [])
        if seal:
            store_act_two_consumable(player, GUILD_SEAL)
            state.act_two_quests.trader_seal.seal_recovered = True
        return state

    def test_return_can_only_start_once(self):
        state = self.state()
        quest = state.act_two_quests.trader_seal
        open_seal_return_prompt(state)
        self.assertTrue(quest.return_prompt_open)
        return_to_trader(state, 100)
        self.assertTrue(quest.return_teleport_used)
        self.assertEqual(state.floor_transition_target_index, 0)
        self.assertEqual(state.floor_transition_target_cell, (3, 2))
        state.floor_transition_started_at = -1
        open_seal_return_prompt(state)
        self.assertFalse(quest.return_prompt_open)
        return_to_trader(state, 200)
        self.assertEqual(state.floor_transition_started_at, -1)
        self.assertTrue(has_guild_seal(state.player))

    def test_failed_arrival_does_not_consume_return(self):
        state = self.state()
        state.floor.map = ["#######"] * 5
        return_to_trader(state, 100)
        self.assertFalse(state.act_two_quests.trader_seal.return_teleport_used)
        self.assertEqual(state.floor_transition_started_at, -1)

    def test_no_seal_means_no_return(self):
        state = self.state(seal=False)
        state.act_two_quests.trader_seal.seal_recovered = True
        open_seal_return_prompt(state)
        return_to_trader(state, 100)
        self.assertFalse(state.act_two_quests.trader_seal.return_prompt_open)
        self.assertEqual(state.floor_transition_started_at, -1)

    def test_act_three_disables_return_and_moves_seal_without_unlocking_pack(self):
        state = self.state(act=3)
        state.player.subclass = "assassin"
        state.act_two_quests.trader_seal.return_prompt_open = True
        prepare_carried_seal(state)
        self.assertEqual(state.player.act_three.inventory_slots.count(GUILD_SEAL), 1)
        self.assertNotIn(GUILD_SEAL, state.player.act_two.consumable_slots)
        self.assertFalse(state.player.act_three.inventory_unlocked)
        prepare_carried_seal(state)
        self.assertEqual(state.player.act_three.inventory_slots.count(GUILD_SEAL), 1)
        state.floor.presentation_act = 2
        store_act_two_consumable(state.player, GUILD_SEAL)
        open_seal_return_prompt(state)
        return_to_trader(state, 100)
        self.assertFalse(state.act_two_quests.trader_seal.return_prompt_open)
        self.assertEqual(state.floor_transition_started_at, -1)

    def test_old_act_three_character_cannot_use_return_on_act_two_floor(self):
        state = self.state()
        state.player.subclass = "assassin"
        self.assertFalse(seal_return_available(state))

    def test_stranger_returns_seal_without_false_memories_or_urn_reward(self):
        state = self.state(act=3)
        state.player.subclass = "assassin"
        prepare_carried_seal(state)
        text = " ".join(line for _, line in trader_dialogue(state))
        self.assertIn("A living customer!", text)
        self.assertIn("My guild seal!", text)
        self.assertNotIn("Last time", text)
        self.assertNotIn("After you brought back", text)
        finish_trader_dialogue(state)
        self.assertTrue(state.act_two_quests.trader_seal.completed)
        self.assertTrue(state.act_two_quests.trader_seal.started)
        self.assertFalse(has_guild_seal(state.player))
        self.assertTrue(state.player.act_three.trader_quest["introduced"])
        self.assertNotIn("phase", state.player.act_three.trader_quest)
        self.assertIn("proper pack", " ".join(line for _, line in trader_dialogue(state)))

    def test_known_trader_accepts_seal_from_legacy_belt(self):
        state = self.state(act=3)
        state.player.subclass = "assassin"
        state.act_two_quests.trader_seal.started = True
        text = " ".join(line for _, line in trader_dialogue(state))
        self.assertIn("Well, look who made it", text)
        self.assertIn("My guild seal!", text)
        finish_trader_dialogue(state)
        self.assertFalse(has_guild_seal(state.player))
        self.assertTrue(state.act_two_quests.trader_seal.completed)

    def test_completed_seal_quest_retains_recognition(self):
        state = self.state(act=3, seal=False)
        state.act_two_quests.trader_seal.completed = True
        self.assertIn("After you brought back", " ".join(line for _, line in trader_dialogue(state)))

    def test_unfinished_seal_quest_without_seal_has_no_false_thanks(self):
        state = self.state(act=3, seal=False)
        state.act_two_quests.trader_seal.started = True
        text = " ".join(line for _, line in trader_dialogue(state))
        self.assertIn("No luck with my guild seal?", text)
        self.assertNotIn("After you brought back", text)
        finish_trader_dialogue(state)
        self.assertFalse(state.act_two_quests.trader_seal.completed)

    def test_first_meeting_without_seal_does_not_invent_a_previous_meeting(self):
        state = self.state(act=3, seal=False)
        text = " ".join(line for _, line in trader_dialogue(state))
        self.assertIn("A living customer!", text)
        self.assertNotIn("Last time", text)
        self.assertNotIn("After you brought back", text)

    def test_full_inventory_keeps_seal_safe_until_handover(self):
        state = self.state(act=3)
        state.player.act_three.inventory_slots[:] = ["potion"] * 20
        prepare_carried_seal(state)
        self.assertIn(GUILD_SEAL, state.player.act_two.consumable_slots)
        finish_trader_dialogue(state)
        self.assertFalse(has_guild_seal(state.player))
        self.assertEqual(state.player.act_three.inventory_slots, ["potion"] * 20)
        self.assertTrue(state.act_two_quests.trader_seal.completed)

    def test_return_and_carried_seal_survive_save(self):
        state = self.state(act=3)
        prepare_carried_seal(state)
        quest = state.act_two_quests.trader_seal
        quest.return_teleport_used = True
        registry = _create_registry()
        snapshot = encode_state((state.player, quest), registry, lambda item: None)
        player, restored = decode_state(snapshot, registry, lambda item: None)
        self.assertTrue(restored.return_teleport_used)
        self.assertTrue(restored.act_three_reached)
        self.assertEqual(player.act_three.inventory_slots.count(GUILD_SEAL), 1)
        state.player = player
        state.act_two_quests.trader_seal = restored
        self.assertFalse(seal_return_available(state))

    def test_old_save_restores_default_return_flags(self):
        state = self.state()
        quest = state.act_two_quests.trader_seal
        del quest.return_teleport_used
        del quest.act_three_reached
        registry = _create_registry()
        snapshot = encode_state(quest, registry, lambda item: None)
        restored = decode_state(snapshot, registry, lambda item: None)
        self.assertFalse(restored.return_teleport_used)
        self.assertFalse(restored.act_three_reached)


if __name__ == "__main__":
    unittest.main()
