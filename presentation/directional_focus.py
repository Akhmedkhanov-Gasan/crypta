def move_focus(rectangles, focus, direction):
    origin = rectangles[focus].center
    dx, dy = direction
    candidates = []
    for name, rectangle in rectangles.items():
        x = rectangle.centerx - origin[0]
        y = rectangle.centery - origin[1]
        forward = x * dx + y * dy
        if forward <= 0:
            continue
        sideways = abs(x * dy - y * dx)
        candidates.append((forward + 3 * sideways, sideways, name))
    return min(candidates)[2] if candidates else focus


def move_panel_focus(rectangles, focus, direction):
    bottom_sections = ("belt:", "ability:")
    candidates = rectangles
    if focus.startswith(bottom_sections):
        dx, dy = direction
        if dy < 0:
            candidates = {name: rect for name, rect in rectangles.items() if not name.startswith(bottom_sections)}
        elif dx and not dy:
            candidates = {name: rect for name, rect in rectangles.items() if name.startswith(bottom_sections)}
    return move_focus({focus: rectangles[focus], **candidates}, focus, direction)
