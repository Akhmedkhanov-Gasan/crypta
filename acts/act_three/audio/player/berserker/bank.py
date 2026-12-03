from collections import deque
import random

import pygame
import resource_store as resources

from acts.act_three.abilities.berserker_runes import spin_duration
from acts.act_three.audio.player.berserker.settings import DIRECTORY, SOUNDS
from acts.act_three.audio.player.berserker.timing import spin_contact_delay
from acts.act_three.settings import (
    BERSERKER_LAST_RAGE_ANIMATION_MS,
    BERSERKER_RENDING_SPIN_ANIMATION_MS,
)
from game.events import GameEventType


class BerserkerSoundBank:
    def __init__(self, sounds):
        self.sounds = sounds
        self.master_volume = 1.0
        self._player = None
        self._bags = {}
        self._last = {}
        self._voices = {}
        self._pending = []
        self._seen = deque(maxlen=128)
        self._rage_started_at = None

    @classmethod
    def load(cls):
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
        except pygame.error:
            return cls({})
        sounds = {}
        for kind, (directory, volume) in SOUNDS.items():
            variants = []
            for path in resources.glob_resources(DIRECTORY / directory, "*.mp3"):
                try:
                    variants.append(resources.load_sound(str(path)))
                except (OSError, pygame.error):
                    continue
            if variants:
                sounds[kind] = variants
        return cls(sounds)

    def set_master_volume(self, volume):
        self.master_volume = max(0.0, min(1.0, volume))

    def _stop(self):
        for channel, sound, _ in self._voices.values():
            if channel.get_busy() and channel.get_sound() is sound:
                channel.fadeout(80)
        self._voices.clear()
        self._pending.clear()

    def _play(self, kind, fade_at=None):
        variants = self.sounds.get(kind)
        if not variants or pygame.mixer.get_init() is None:
            return
        group = "skill" if kind in ("rending_spin", "last_rage") else "voice"
        previous = self._voices.pop(group, None)
        if previous is not None:
            channel, sound, _ = previous
            if channel.get_busy() and channel.get_sound() is sound:
                channel.fadeout(80)
        bag = self._bags.setdefault(kind, [])
        if not bag:
            bag.extend(range(len(variants)))
            random.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._last.get(kind):
                bag[0], bag[-1] = bag[-1], bag[0]
        index = bag[-1]
        sound = variants[index]
        channel = sound.play()
        if channel is not None:
            channel.set_volume(SOUNDS[kind][1] * self.master_volume)
            bag.pop()
            self._last[kind] = index
            self._voices[group] = (channel, sound, fade_at)

    def update(self, player, current_time, melee):
        if self._player is not player:
            self._stop()
            self._seen.clear()
            self._rage_started_at = None
            self._player = player
        if player.subclass != "berserker":
            self._stop()
            return
        for group, (channel, sound, fade_at) in tuple(self._voices.items()):
            if not channel.get_busy() or channel.get_sound() is not sound:
                del self._voices[group]
            elif fade_at is not None and current_time >= fade_at:
                channel.fadeout(80)
                del self._voices[group]
        if player.health <= 0:
            self._pending.clear()
            return
        started_at = player.berserker_last_rage_started_at
        if started_at != self._rage_started_at:
            self._rage_started_at = started_at
            if started_at > 0 and 0 <= current_time - started_at < 250:
                self._play("last_rage", started_at + BERSERKER_LAST_RAGE_ANIMATION_MS)
        pending, self._pending = self._pending, []
        for due_at in sorted(pending):
            if current_time < due_at:
                self._pending.append(due_at)
            elif current_time - due_at <= 180:
                if not melee.play_skill_hit("berserker", current_time):
                    self._pending.append(due_at)

    def play_events(self, events, player, melee):
        now = pygame.time.get_ticks()
        self.update(player, now, melee)
        if player.subclass != "berserker":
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
            kind = event.data.get("kind")
            started_at = player.berserker_crushing_leap_started_at
            if kind in ("basic", "environment_attack", "secret_wall"):
                self._play("rending_spin", now + BERSERKER_RENDING_SPIN_ANIMATION_MS - 80)
            elif kind == "ability" and event.data.get("ability") == "power cleave":
                self._play("rending_spin", now + BERSERKER_RENDING_SPIN_ANIMATION_MS - 80)
            elif kind == "berserker_rending_spin":
                self._play("rending_spin", started_at + spin_duration(player) - 80)
                self._pending.extend(
                    started_at + spin_contact_delay(player, cell)
                    for cell in event.data.get("hit_positions", ())
                )
            elif kind == "rune_of_devastation" and event.data.get("hit_positions"):
                self._pending.append(started_at + BERSERKER_RENDING_SPIN_ANIMATION_MS + 120)
        self._pending = sorted(set(self._pending))
