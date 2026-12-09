from dataclasses import dataclass

import pygame

from presentation.movement import smoothstep


WINDOW_OPEN_MS = 240
WINDOW_CLOSE_MS = 180


@dataclass
class WindowFrame:
    surface: pygame.Surface
    updated_at: int
    progress: float = 0.0


class WindowTransitions:
    def __init__(self):
        self.scope = None
        self.frames = {}

    def reset_scope(self, scope):
        if self.scope != scope:
            self.scope = scope
            self.frames.clear()

    def discard(self, name):
        self.frames.pop(name, None)

    def layer(self, name, screen, current_time):
        frame = self.frames.get(name)
        if frame is None or frame.surface.get_size() != screen.get_size():
            frame = WindowFrame(pygame.Surface(screen.get_size(), pygame.SRCALPHA), current_time)
            self.frames[name] = frame
        frame.surface.set_alpha(255)
        frame.surface.fill((0, 0, 0, 0))
        return frame.surface

    def present(self, name, screen, visible, current_time, *, offset=(0, 8)):
        frame = self.frames.get(name)
        if frame is None:
            return False
        elapsed = max(0, current_time - frame.updated_at)
        frame.updated_at = current_time
        if visible:
            frame.progress = min(1.0, frame.progress + elapsed / WINDOW_OPEN_MS)
        else:
            frame.progress = max(0.0, frame.progress - elapsed / WINDOW_CLOSE_MS)
        if not visible and frame.progress == 0:
            del self.frames[name]
            return False
        opacity = smoothstep(frame.progress)
        frame.surface.set_alpha(round(255 * opacity))
        screen.blit(frame.surface, (
            round(offset[0] * (1 - opacity)),
            round(offset[1] * (1 - opacity)),
        ))
        frame.surface.set_alpha(255)
        return True

    def draw(self, name, screen, visible, current_time, render, *, offset=(0, 8)):
        if visible:
            render(self.layer(name, screen, current_time))
        return self.present(name, screen, visible, current_time, offset=offset)


def window_transitions(assets, channel, screen, game_state):
    transitions = assets.get(channel)
    if transitions is None:
        transitions = WindowTransitions()
        assets[channel] = transitions
    transitions.reset_scope((id(game_state), id(game_state.floor), screen.get_size()))
    return transitions
