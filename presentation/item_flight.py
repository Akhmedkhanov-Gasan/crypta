import math


def item_arc_point(origin, target, progress):
    distance = math.hypot(target[0] - origin[0], target[1] - origin[1])
    height = max(30, min(82, round(distance * 0.28)))
    return (
        round(origin[0] + (target[0] - origin[0]) * progress),
        round(origin[1] + (target[1] - origin[1]) * progress - 4 * height * progress * (1 - progress)),
    )
