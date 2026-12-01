# The Penitent Blade

Place a Tiled point named `the_penitent_blade` on a walkable cell. The existing enemy marker loader creates the boss without an introduction. No map is modified automatically.

The boss pursues immediately on enemy turns. The footprint is one cell. Attack cells are locked at preparation, use the existing threat markers, and resolve on the next enemy turn. Each attack is followed by one recovery turn. Walls and occupied movement destinations constrain movement and attacks.

Initial tuning: 420 health. Phase two starts at 50% health and consumes one turn. Basic cut covers the three forward adjacent cells for 12–15 base damage. Phase two rotates a two-cell sweeping combo (18–22), a three-cell straight verdict (22–26), and the basic cut. Before verdict, a two-cell disappearing step attempts to close distance along a clear cardinal path. Damage uses the shared combat resolver; the combo animation represents one area damage event, not multiple stacked hits.

Sprites load from `assets/sprites/act_3/bosses/the_penitent_blade`, preserving source canvas proportions. Oversized frames anchor the body to the bottom right for left-facing attacks and bottom left for right-facing attacks. Up/down actions retain their cell anchor. Death always uses the available downward kneeling sequence and holds its final frame.

Phase two adds brief silver blade traces and a decaying camera shake capped at three pixels while the boss is visible. There is no opening cutscene or arena lock.

Validation: Not run; manual verification pending. Review balance, animation timing, enlarged frame anchors, blink alignment and directional silhouettes in game.
