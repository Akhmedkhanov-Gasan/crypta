from collections import deque
import random

import pygame
import resource_store as resources


class PlayerSoundBank:
    directory = None
    sound_profiles = {}
    skill_kinds = ()

    def __init__(self, sounds):
        self.sounds = sounds
        self.master_volume = 1.0
        self._player = None
        self._bags = {}
        self._last = {}
        self._voices = {}
        self._pending = []
        self._seen = deque(maxlen=128)

    @classmethod
    def load(cls):
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
        except pygame.error:
            return cls({})
        sounds = {}
        for kind, (directory, volume) in cls.sound_profiles.items():
            variants = []
            for path in resources.glob_resources(cls.directory / directory, "*.mp3"):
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
        group = "skill" if kind in self.skill_kinds else "voice"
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
            channel.set_volume(self.sound_profiles[kind][1] * self.master_volume)
            bag.pop()
            self._last[kind] = index
            self._voices[group] = (channel, sound, fade_at)

    def _update_voices(self, current_time):
        for group, (channel, sound, fade_at) in tuple(self._voices.items()):
            if not channel.get_busy() or channel.get_sound() is not sound:
                del self._voices[group]
            elif fade_at is not None and current_time >= fade_at:
                channel.fadeout(80)
                del self._voices[group]
