import pygame

from acts.act_three.audio.environment.dungeon import DungeonAmbience
from acts.act_three.audio.music.playlist import ExplorationPlaylist
from acts.act_three.audio.music.confessor import ConfessorMusic
from acts.act_three.audio.environment.torch import TorchAmbience
from game.combat_log import add_log_message


class ActThreeAudioRuntime:
    def __init__(self):
        self.music_attempted = False
        self._playlist = None
        self._boss_music = None
        self._ambience = None
        self._torch = None
        self._last_update = None
        self._paused = False
        self._player = None
        self._enemy_banks = ()

    def reset(self):
        for bank in self._enemy_banks:
            bank.pause(False)
            bank.stop()
        if self._playlist is not None:
            self._playlist.stop()
        if self._boss_music is not None:
            self._boss_music.stop()
        if self._ambience is not None:
            self._ambience.stop()
        if self._torch is not None:
            self._torch.stop()
        self.__init__()

    def set_music_volume(self, volume):
        if self._playlist is not None:
            self._playlist.set_volume(volume)
        if self._boss_music is not None:
            self._boss_music.set_volume(volume)

    def set_paused(self, paused, current_time):
        if self._paused != paused:
            for bank in self._enemy_banks:
                bank.pause(paused)
            if self._playlist is not None:
                self._playlist.pause(paused)
            if self._boss_music is not None:
                self._boss_music.pause(paused)
            if self._ambience is not None:
                self._ambience.pause(paused)
            if self._torch is not None:
                self._torch.pause(paused)
            self._paused = paused
            self._last_update = current_time

    def ensure_music(
        self,
        game_state,
        current_act,
        music_volume,
        act_one_music_attempted,
        act_two_audio_runtime,
        sounds,
    ):
        if current_act != 3:
            if self.music_attempted:
                self.reset()
            return act_one_music_attempted

        self._enemy_banks = sounds.enemy_banks
        if game_state.player.health <= 0:
            if self._playlist is not None:
                self._playlist.pause(True)
            if self._boss_music is not None:
                self._boss_music.pause(True)
            if self._ambience is not None:
                self._ambience.pause(True)
            if self._torch is not None:
                self._torch.pause(True)
            return act_one_music_attempted

        if self._player is not None and self._player is not game_state.player:
            self.reset()
        self._enemy_banks = sounds.enemy_banks
        if not self.music_attempted:
            self.music_attempted = True
            self._player = game_state.player
            act_one_music_attempted = False
            act_two_audio_runtime.music_attempted = False
            try:
                if pygame.mixer.get_init() is None:
                    pygame.mixer.init()
                pygame.mixer.music.stop()
                self._playlist = ExplorationPlaylist()
                self._boss_music = ConfessorMusic()
                self._ambience = DungeonAmbience(game_state.combat_log)
                self._torch = TorchAmbience()
                if not self._playlist.paths:
                    add_log_message(game_state.combat_log, "Act III music playlist is empty.", category="system")
                if not self._ambience.sounds:
                    add_log_message(game_state.combat_log, "Act III dungeon ambience is empty.", category="system")
            except (OSError, pygame.error) as error:
                add_log_message(game_state.combat_log, f"Act III atmosphere unavailable: {error}", category="system")

        now = pygame.time.get_ticks()
        elapsed = 0 if self._last_update is None else max(0, min(250, now - self._last_update))
        self._last_update = now
        if self._paused or pygame.mixer.get_init() is None:
            return act_one_music_attempted
        boss_playing = False
        if self._boss_music is not None:
            path = self._boss_music.desired_path(game_state.floor)
            if path is not None and self._playlist is not None:
                self._playlist.stop()
            boss_volume = music_volume
            encounter = game_state.floor.confessor_encounter
            if encounter is not None and encounter["scene"] == "death":
                boss_volume *= max(0, 1 - encounter["elapsed"] / 4600)
            boss_playing = self._boss_music.update(path, elapsed, boss_volume, game_state.combat_log)
        if self._playlist is not None and not boss_playing:
            self._playlist.update(elapsed, music_volume, game_state.combat_log)
        if self._ambience is not None:
            self._ambience.update(
                elapsed,
                music_volume > 0 and (boss_playing or (self._playlist is not None and self._playlist.playing)),
                sounds.master_volume,
            )
        if self._torch is not None:
            self._torch.update(game_state, elapsed, sounds.master_volume)
        return act_one_music_attempted


__all__ = ["ActThreeAudioRuntime"]
