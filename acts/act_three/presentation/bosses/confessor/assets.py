import pygame
import resource_store as resources


def load_assets(assets, directory, size):
    root = directory / "bosses/confessor"
    folders = {"combined": "idle_confessor_prisoner", "separation": "separation", "torment": "torment",
               "death": "confessor/confessor_death"}
    for action in ("idle", "attack", "hit"):
        for direction in ("down", "left", "up", "right"):
            folder = f"{action}_{direction}" if direction == "right" else f"confessor_{action}_{direction}"
            folders[f"{action}_{direction}"] = f"confessor/{action}/{folder}"
    for action in ("idle", "chain_prepare", "chain_pull", "obscure_enter", "obscure_idle", "resist"):
        folders[f"prisoner_{action}"] = f"prisoner/prisoner_{action}"
    folders["prisoner_release"] = "prisoner_release"
    for name, folder in folders.items():
        frames = []
        source_directory = directory / "npcs/prisoner/prisoner_release" if name == "prisoner_release" else root / folder
        for path in resources.glob_resources(source_directory, "*.png"):
            source = resources.load_image(path).convert_alpha()
            frames.append(pygame.transform.scale(source, (round(source.get_width() * size / 64),
                                                         round(source.get_height() * size / 64))))
        if not frames:
            raise ValueError(f"Missing Confessor animation: {folder}")
        assets[f"confessor_{name}"] = tuple(frames)


def frame(assets, name, elapsed, duration=1000, loop=True, reverse=False):
    frames = assets[f"confessor_{name}"]
    progress = max(0, elapsed) / max(1, duration)
    index = int(progress * len(frames))
    index = index % len(frames) if loop else min(len(frames) - 1, index)
    return frames[len(frames) - 1 - index if reverse else index]
