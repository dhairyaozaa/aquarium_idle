from typing import Dict

PLANT_TYPES: Dict[str, dict] = {
    "seagrass": dict(label="Seagrass", cost=30, o2=0.040, color=(62, 188, 82), color2=(28, 110, 48), height=55, desc="Basic plant. Steady oxygen."),
    "kelp": dict(label="Kelp", cost=75, o2=0.095, color=(48, 158, 68), color2=(18, 96, 38), height=90, desc="Tall and very efficient."),
    "coral_red": dict(label="Red Coral", cost=65, o2=0.065, color=(218, 78, 58), color2=(148, 30, 22), height=52, desc="Y-branching coral."),
    "coral_blue": dict(label="Blue Coral", cost=120, o2=0.120, color=(80, 162, 255), color2=(35, 90, 210), height=58, desc="Fan coral with high oxygen."),
    "anemone": dict(label="Anemone", cost=95, o2=0.085, color=(255, 162, 78), color2=(210, 98, 28), height=42, desc="Tentacle anemone."),
    "mushroom_coral": dict(label="Mushroom Coral", cost=150, o2=0.155, color=(180, 120, 255), color2=(100, 50, 190), height=44, desc="Best oxygen output."),
    "tube_worms": dict(label="Tube Worms", cost=55, o2=0.050, color=(255, 120, 180), color2=(200, 60, 120), height=48, desc="Feathery tube cluster."),
    "brain_coral": dict(label="Brain Coral", cost=180, o2=0.175, color=(210, 170, 80), color2=(150, 110, 40), height=50, desc="Massive dome coral."),
    "bubble_coral": dict(label="Bubble Coral", cost=140, o2=0.130, color=(230, 240, 180), color2=(160, 180, 80), height=40, desc="Inflated bubble tips."),
    "sea_fan": dict(label="Sea Fan", cost=110, o2=0.105, color=(255, 140, 200), color2=(200, 80, 160), height=70, desc="Elegant branching fan."),
}

FISH_SPECIES: Dict[str, dict] = {
    "goldfish": dict(label="Goldfish", cost=50, o2_use=0.030, color=(255, 180, 28), fin_color=(240, 130, 18), speed=1.15, size=21, income=0.45, desc="Friendly starter fish."),
    "clownfish": dict(label="Clownfish", cost=110, o2_use=0.038, color=(255, 98, 28), fin_color=(240, 55, 10), speed=1.55, size=19, income=0.82, desc="Striped and lively."),
    "bluetang": dict(label="Blue Tang", cost=175, o2_use=0.050, color=(48, 102, 228), fin_color=(28, 68, 198), speed=1.72, size=23, income=1.20, desc="Fast and bright."),
    "angelfish": dict(label="Angelfish", cost=245, o2_use=0.058, color=(198, 178, 252), fin_color=(155, 128, 218), speed=0.88, size=27, income=1.85, desc="Graceful and elegant."),
    "pufferfish": dict(label="Pufferfish", cost=200, o2_use=0.065, color=(218, 195, 80), fin_color=(185, 155, 50), speed=0.75, size=24, income=1.50, desc="Round and lovable."),
    "shark": dict(label="Hammerhead", cost=500, o2_use=0.120, color=(118, 138, 158), fin_color=(88, 108, 128), speed=2.55, size=44, income=4.20, desc="Apex predator."),
    "jellyfish": dict(label="Jellyfish", cost=340, o2_use=0.038, color=(198, 118, 252), fin_color=(158, 78, 218), speed=0.58, size=29, income=2.55, desc="Mystical drifter."),
    "seahorse": dict(label="Seahorse", cost=285, o2_use=0.028, color=(218, 148, 60), fin_color=(188, 108, 38), speed=0.45, size=20, income=2.10, desc="Delicate and rare."),
    "neon_tetra": dict(label="Neon Tetra", cost=80, o2_use=0.022, color=(80, 220, 255), fin_color=(40, 160, 220), speed=1.90, size=14, income=0.65, desc="Schools in packs."),
    "discus": dict(label="Discus", cost=320, o2_use=0.055, color=(255, 120, 60), fin_color=(220, 70, 30), speed=0.70, size=28, income=2.40, desc="Vivid disc shape."),
    "lionfish": dict(label="Lionfish", cost=380, o2_use=0.080, color=(200, 80, 40), fin_color=(240, 140, 80), speed=1.10, size=32, income=3.10, desc="Spiny ambush hunter."),
    "betta": dict(label="Betta", cost=150, o2_use=0.032, color=(180, 40, 220), fin_color=(220, 80, 255), speed=0.95, size=18, income=1.10, desc="Flowing fins."),
    "manta": dict(label="Manta Ray", cost=650, o2_use=0.140, color=(40, 50, 80), fin_color=(60, 80, 120), speed=1.80, size=48, income=5.50, desc="Majestic glider."),
}

ACCESSORY_TYPES: Dict[str, dict] = {
    "tophat": dict(label="Top Hat", cost=80, desc="Very distinguished."),
    "crown": dict(label="Crown", cost=160, desc="Royal treatment."),
    "bow": dict(label="Bow Tie", cost=55, desc="Dapper."),
    "shades": dict(label="Shades", cost=95, desc="Too cool for school."),
    "halo": dict(label="Halo", cost=210, desc="Angelic fish."),
    "scarf": dict(label="Scarf", cost=70, desc="Cozy and stylish."),
    "pirate_hat": dict(label="Pirate Hat", cost=130, desc="Argh, matey."),
    "monocle": dict(label="Monocle", cost=115, desc="Very sophisticated."),
    "party_hat": dict(label="Party Hat", cost=60, desc="Always celebrating."),
}

HERBIVORE_SPECIES = {"goldfish", "clownfish", "bluetang", "angelfish", "neon_tetra", "discus", "betta"}
PREDATOR_SPECIES = {"shark", "lionfish"}
SCHOOLING_SPECIES = {"neon_tetra", "goldfish", "clownfish", "bluetang", "betta"}
