import json
from functools import lru_cache

import resource_store as resources

from presentation.figma_layout import scale_figma_layout
from presentation.figma_ui import figma_rect


@lru_cache(maxsize=1)
def _source_layout():
    path = "assets/ui/layouts/act_3/passageways.json"
    with resources.open_text(path, encoding="utf-8-sig") as source:
        layout = json.load(source)
    if (layout.get("schema_version") != 1 or layout.get("screen") != "passageways"
            or layout.get("act") != 3 or layout.get("coordinate_space") != "frame"
            or layout.get("frame", {}).get("width") != 1280
            or layout.get("frame", {}).get("height") != 720):
        raise ValueError(f"Invalid hidden passage map layout: {path}")
    templates = layout["location_rows"]["templates"]
    if not templates:
        raise ValueError("Hidden passage map requires a location row template.")
    bounds = figma_rect({"x": 0, "y": 0, "width": 1280, "height": 720})
    pending = [layout]
    while pending:
        item = pending.pop()
        if isinstance(item, dict):
            if "asset_path" in item and not resources.is_file(item["asset_path"]):
                raise FileNotFoundError(item["asset_path"])
            for key in ("rect", "hitbox", "viewport"):
                data = item.get(key)
                if isinstance(data, dict):
                    rectangle = figma_rect(data)
                    if rectangle.width <= 0 or rectangle.height <= 0 or not bounds.contains(rectangle):
                        raise ValueError(f"Invalid hidden passage map rectangle: {data}")
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return layout


@lru_cache(maxsize=4)
def get_layout(scale=1.0):
    return scale_figma_layout(_source_layout(), scale)


def row_templates(layout):
    return [template for _, template in sorted(layout["location_rows"]["templates"].items())]
