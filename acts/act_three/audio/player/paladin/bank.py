import pygame

from acts.act_three.audio.player.base import PlayerSoundBank
from acts.act_three.audio.player.melee.profiles import CONTACT_DELAY_MS
from acts.act_three.audio.player.paladin.settings import DIRECTORY, SOUNDS
from acts.act_three.settings import (
    PALADIN_SACRED_GROUND_CAST_MS,
    PALADIN_SHIELD_CHARGE_TRAVEL_MS,
    PALADIN_SHIELD_CHARGE_WINDUP_MS,
)
from game.events import GameEventType


class PaladinSoundBank(PlayerSoundBank):
    directory = DIRECTORY
    sound_profiles = SOUNDS
    skill_kinds = ("shield_charge", "sacred_ground")

    def __init__(self, sounds):
        super().__init__(sounds)
        self._sacred_started_at = None

    def update(self, player, current_time, melee):
        if self._player is not player:
            self._stop()
            self._seen.clear()
            self._sacred_started_at = None
            self._player = player
        if player.subclass != "paladin":
            self._stop()
            return
        self._update_voices(current_time)
        if player.health <= 0:
            self._pending.clear()
            return
        started_at = player.paladin_sacred_ground_started_at
        if started_at != self._sacred_started_at:
            self._sacred_started_at = started_at
            if started_at > 0 and 0 <= current_time - started_at < 250:
                self._play("sacred_ground", started_at + PALADIN_SACRED_GROUND_CAST_MS - 80)
        pending, self._pending = self._pending, []
        for due_at in sorted(pending):
            if current_time < due_at:
                self._pending.append(due_at)
            elif current_time - due_at <= 180:
                if not melee.play_skill_hit("paladin", current_time):
                    self._pending.append(due_at)

    def play_events(self, events, player, melee):
        now = pygame.time.get_ticks()
        self.update(player, now, melee)
        if player.subclass != "paladin":
            return
        fresh = [event for event in events if not any(event is previous for previous in self._seen)]
        self._seen.extend(fresh)
        if any(event.type is GameEventType.DEATH and event.actor == "hero" for event in fresh):
            self._stop()
            self._play("death")
            return
        if player.health <= 0:
            return
        if any(
            event.type is GameEventType.HIT and event.target == "hero"
            and (event.amount or 0) > 0 and not event.data.get("blocked", False)
            for event in fresh
        ):
            self._play("hurt")
        for event in fresh:
            if event.type is not GameEventType.ATTACK or event.actor != "hero":
                continue
            if event.data.get("kind") in ("paladin_shield_charge", "paladin_battering_ram"):
                impact_at = (
                    player.paladin_shield_charge_started_at
                    + PALADIN_SHIELD_CHARGE_WINDUP_MS
                    + PALADIN_SHIELD_CHARGE_TRAVEL_MS
                )
                self._play("shield_charge", impact_at + 80)
                self._pending.append(impact_at)
            elif event.data.get("kind") == "ability" and event.data.get("ability") == "power cleave":
                self._pending.append(now + CONTACT_DELAY_MS)
        self._pending = sorted(set(self._pending))
