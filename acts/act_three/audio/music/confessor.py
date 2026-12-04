import pygame
import resource_store as resources

from acts.act_three.audio.settings import MUSIC_DIRECTORY, MUSIC_GAIN
from game.combat_log import add_log_message


DIRECTORY = resources.PROJECT_ROOT / "assets/audio/sounds_act_3/enemies/confessor"


class ConfessorMusic:
    def __init__(self):
        self.path = None
        self.playing = False
        self.elapsed = 0
        self.failed = set()

    def desired_path(self, floor):
        encounter = floor.confessor_encounter
        if encounter is None or encounter["phase"] == "complete":
            return None
        if encounter["phase"] in ("torment", "warned") and encounter["scene"] != "separate":
            return None
        phase = 2 if "resist" in encounter["completed"] else 1
        paths = (DIRECTORY / f"confessor_fase_{phase}.mp3", MUSIC_DIRECTORY / "confessor.mp3",
                 DIRECTORY / "confessor.mp3", DIRECTORY / "confessor_fase_1.mp3")
        return next((path for path in paths if path not in self.failed and resources.is_file(path)), None)

    def update(self, path, elapsed, volume, combat_log):
        if path is None:
            self.stop()
            return False
        if path != self.path or not self.playing:
            try:
                resources.load_music(str(path))
                pygame.mixer.music.set_volume(0)
                pygame.mixer.music.play(-1, fade_ms=900)
                self.path = path
                self.playing = True
                self.elapsed = 0
            except (OSError, pygame.error) as error:
                self.failed.add(path)
                self.stop()
                add_log_message(combat_log, f"Confessor music unavailable: {path.name}: {error}", category="system")
                return False
        self.elapsed += elapsed
        self.set_volume(volume)
        return True

    def set_volume(self, volume):
        if self.playing and pygame.mixer.get_init() is not None:
            pygame.mixer.music.set_volume(max(0, min(1, volume)) * MUSIC_GAIN * min(1, self.elapsed / 900))

    def pause(self, paused):
        if self.playing and pygame.mixer.get_init() is not None:
            if paused:
                pygame.mixer.music.pause()
            else:
                pygame.mixer.music.unpause()

    def stop(self):
        if self.playing and pygame.mixer.get_init() is not None:
            pygame.mixer.music.stop()
        self.path = None
        self.playing = False
