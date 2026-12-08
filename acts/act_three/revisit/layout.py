ROOM_ROOT = "assets/maps/act_3/rooms"

NARROW_TEMPLATES = (
    "regular/room_regular_ns_01.tmx",
    "regular/room_regular_ns_04.tmx",
    "regular/room_regular_ns_05.tmx",
    "regular/room_regular_we_03.tmx",
    "regular/room_regular_we_06.tmx",
    "corridor_straight_ns_01.tmx",
    "corridor_straight_we_01.tmx",
    "corridor_l_junction/corridor_l_junction_ne_01.tmx",
    "corridor_l_junction/corridor_l_junction_nw_01.tmx",
    "corridor_l_junction/corridor_l_junction_se_01.tmx",
    "corridor_l_junction/corridor_l_junction_ws_01.tmx",
)


def layout_config(act_floor):
    return {
        "map_path": f"{ROOM_ROOT}/room_entry/room_entry_03.tmx",
        "exit_map_path": f"{ROOM_ROOT}/room_exit/room_exit_01.tmx",
        "exit_template_directory": f"{ROOM_ROOT}/room_exit",
        "room_template_directory": ROOM_ROOT,
        "room_template_paths": tuple(f"{ROOM_ROOT}/{path}" for path in NARROW_TEMPLATES),
        "generated_piece_count": 8 + act_floor,
        "prefer_simple_rooms": True,
        "prefer_turns": True,
        "allow_dead_ends": False,
    }
