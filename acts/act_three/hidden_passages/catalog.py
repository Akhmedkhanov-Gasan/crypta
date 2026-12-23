LOCATIONS = (
    ("confessor", "III", "Confessor's Hall", "The prison beneath the crypt."),
    ("pre_oracle", "II", "Before the Oracle", "The old entrance. The way ahead is buried."),
    ("penitent", "I", "The Penitent Blade", "The passage beside the fallen keeper."),
)

SERVICE_NAMES = {
    "blacksmith": "Blacksmith",
    "trader": "Trader",
    "rune_master": "Rune Master",
    "bloody_altar": "Bloody Altar",
}

RELEASE_MS = 2600
WALK_STEP_MS = 620
PRISONER_WALK_MS = 1100
PRISONER_IDLE_MS = 1750
PRISONER_ENTER_MS = 2000
OPEN_MS = 1200
ENTER_MS = 1600
TRAVEL_MS = 1800

INTRO = (
    "Free... at last. I have spent too long listening to these walls.",
    "There are ways through the crypt that almost no one knows. I can show you two. The rest you must find yourself.",
    "One leads back to the Oracle's entrance, beyond the collapse. Come. I will show you where it is.",
)

PASSAGE_EXPLANATION = (
    "Here. See the mark? The stone gives way if you know where to press. Follow me, then touch the opening.",
)

ARRIVAL = (
    ("prisoner", "Here we are. The collapse is on the other side."),
    ("player", "We're back here? You promised to show me a passage. I thought you knew how to get out."),
    ("prisoner", "I know where the way out is. I can't open it."),
    ("player", "Then give me a straight answer for once. The old man keeps changing me, and I don't even know who I was before."),
    ("player", "Why did I wake up locked away down there? Who the fuck am I?"),
    ("prisoner", "I don't know who you are. But I saw them lock the last door. The Penitent Blade took the key. He still has it."),
    ("prisoner", "I saw him go back to the first floor of the old crypt, where you first woke up. Get the key and come back here. I'll show you the way."),
    ("prisoner", "Touch a marked passage to choose where to go. Look for the same mark near those who dwell in the crypt."),
    ("prisoner", "Open their passages, and you can return to them. The other ways are yours to find."),
)
