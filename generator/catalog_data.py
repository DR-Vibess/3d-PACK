"""Structured catalog definitions for 1,200 open-world game characters.

Designed for a 50x50 km main island surrounded by a 25 km ocean ring.
Total: 1,200 unique characters:
  - 400 Monsters (120 Terrestrial, 80 Insect/Arachnid, 100 Flying, 100 Aquatic)
  - 200 Domestic, Communal & Cute Animals (60 Mounts/Farm, 80 Pets/Woodland, 60 Birds/Friendly Sea)
  - 600 Humanoids (100 Cavemen, 100 Medieval, 100 Robotics, 100 Androids, 100 Kemonomimi/Horned, 100 Modern/Camera-Head)
"""

from __future__ import annotations

import hashlib
import random
from typing import Dict, List, Tuple


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
        alpha,
    )


def hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def _jitter_hex(hex_color: str, rng: random.Random, amount: int = 18) -> str:
    h = hex_color.lstrip("#")
    r = max(0, min(255, int(h[0:2], 16) + rng.randint(-amount, amount)))
    g = max(0, min(255, int(h[2:4], 16) + rng.randint(-amount, amount)))
    b = max(0, min(255, int(h[4:6], 16) + rng.randint(-amount, amount)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _slug(s: str) -> str:
    out = []
    for ch in s.lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in (" ", "-", "_", "/"):
            out.append("_")
    slug = "".join(out)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_")


BIOME_ZONES: Dict[str, str] = {
    "Ancient Forest": "NW Quadrant (0–25 km, dense canopy)",
    "Golden Plains": "Central Heartland (12–38 km, meadows & roads)",
    "Volcanic Peaks": "NE Caldera Ridge (30–48 km, high elevation)",
    "Frost Tundra": "North Highland Shelf (0–16 km, snow & glaciers)",
    "Sunlit Desert": "SE Dunes & Canyon (28–48 km, arid basin)",
    "Emerald Swamp": "SW Wetland Delta (4–22 km, marshes)",
    "Crystal Caverns": "Underground Voids & Mountain Rifts",
    "Sky Isles": "Floating Altitude Band (180–450 m AGL)",
    "Ruined Citadel": "Central-East Ancient Keep",
    "Village & Farmlands": "Safe Hubs Across Heartland & Coast",
    "Coastal Shallows": "Island Perimeter (0–5 km offshore)",
    "Coral Reefs": "South & East Warm Ring (3–12 km offshore)",
    "Open Ocean": "Mid-Sea Ring (8–18 km offshore)",
    "Deep Abyssal Sea": "Outer Trench Ring (18–25 km offshore)",
    "Frozen Fjord": "Northern Sea Shelf (5–22 km offshore)",
    "Neon Outpost": "Tech Sanctuaries & Ancient Vaults",
}

# Variant adjectives grouped by theme/biome for crisp, non-repetitive names
PREFIXES_MONSTER = [
    ("Obsidian", "Volcanic Peaks", ("#2B2730", "#4F312B", "#FF5E1A", "#1C1921", "#FF6D24")),
    ("Frostbite", "Frost Tundra", ("#D8ECFA", "#79A8CC", "#3BE0FF", "#3A4E63", "#56E3FF")),
    ("Elderwood", "Ancient Forest", ("#4A6B40", "#6B4E34", "#98E055", "#382E22", "#8DF249")),
    ("Dune", "Sunlit Desert", ("#C9A46B", "#9A7440", "#E8B750", "#594326", "#FFD166")),
    ("Mire", "Emerald Swamp", ("#3E5942", "#2D3D30", "#A6E22E", "#222E24", "#8AF038")),
    ("Aether", "Sky Isles", ("#6BA8D9", "#E9F3FA", "#5DF2E8", "#2F4E6B", "#6BF5FF")),
    ("Crystal", "Crystal Caverns", ("#5596B8", "#305B7A", "#68F0E8", "#233B4D", "#69FFF7")),
    ("Abyssal", "Deep Abyssal Sea", ("#1A3347", "#2A546B", "#3BF5C9", "#0F1E2B", "#39F5D0")),
    ("Coral", "Coral Reefs", ("#E8786F", "#2D9B93", "#FFD166", "#214E4A", "#FFE066")),
    ("Cinder", "Volcanic Peaks", ("#592B24", "#2E2626", "#FF8C24", "#1F1919", "#FF9A1F")),
    ("Blight", "Emerald Swamp", ("#5B6B47", "#3A402A", "#D4F038", "#292E1C", "#C5F536")),
    ("Storm", "Sky Isles", ("#485D78", "#8BA6C4", "#59D8FF", "#283547", "#7CE4FF")),
    ("Gilded", "Ruined Citadel", ("#B89648", "#615133", "#F7E07B", "#3B3120", "#FFE57A")),
    ("Ironclad", "Ruined Citadel", ("#58636E", "#394047", "#E68A3E", "#23282E", "#FF9E44")),
    ("Shadow", "Crystal Caverns", ("#2A2F3B", "#434C5E", "#5FE3C2", "#1B1E26", "#4CE8BF")),
    ("Sandstorm", "Sunlit Desert", ("#D6A86E", "#8A6034", "#FFBF4D", "#52381E", "#FFC857")),
    ("Glacier", "Frozen Fjord", ("#9ED0E8", "#4D7F9E", "#A6F4FF", "#2B4657", "#9BF2FF")),
    ("Tidecaller", "Open Ocean", ("#2E6B8A", "#5BA6B8", "#6BFFDF", "#1B3F52", "#59FFE0")),
    ("Rift", "Crystal Caverns", ("#384552", "#6A7D8F", "#FF6B57", "#212933", "#FF7866")),
    ("Ember", "Volcanic Peaks", ("#8A3324", "#3D221D", "#FFAA2B", "#261411", "#FFB732")),
    ("Mossback", "Ancient Forest", ("#597848", "#7A5F42", "#C9F07A", "#3F3223", "#B5EB63")),
    ("Trench", "Deep Abyssal Sea", ("#162A36", "#2B4D59", "#4AF7FF", "#0E1A21", "#4AF7FF")),
    ("Sunflare", "Sunlit Desert", ("#E08A3C", "#7A421D", "#FFE066", "#4D2A13", "#FFE570")),
    ("Timber", "Ancient Forest", ("#6B4B32", "#4E6939", "#A3E052", "#3B281B", "#9DE64E")),
    ("Basalt", "Volcanic Peaks", ("#3D3B40", "#63554E", "#FF6233", "#242226", "#FF6B3D")),
]

PREFIXES_ANIMAL = [
    ("Meadow", "Golden Plains", ("#C9A47A", "#E8DFD1", "#5E8C4A", "#3A2E25", "#000000")),
    ("Snowy", "Frost Tundra", ("#F0F4F7", "#C2CED6", "#5E93B8", "#353D45", "#000000")),
    ("Amber", "Ancient Forest", ("#D47D3B", "#F2DFC9", "#5C3D26", "#2E2219", "#000000")),
    ("Cinnamon", "Village & Farmlands", ("#9C5E39", "#E3C9B1", "#543322", "#291A13", "#000000")),
    ("Dapple", "Golden Plains", ("#7F7870", "#E8E4DF", "#4F4943", "#2B2825", "#000000")),
    ("Golden", "Village & Farmlands", ("#E0B056", "#F7E9C8", "#916A2A", "#3B2D18", "#000000")),
    ("Silver", "Frost Tundra", ("#B8C1C9", "#EEF2F5", "#5C6873", "#2D343B", "#000000")),
    ("Spotted", "Ancient Forest", ("#BA7C4D", "#F5ECDF", "#664026", "#302016", "#000000")),
    ("Blossom", "Golden Plains", ("#E8A6A6", "#FAF0EC", "#7D4F4F", "#382828", "#000000")),
    ("Coastal", "Coastal Shallows", ("#79A8B8", "#F0F4F5", "#3E6370", "#22343B", "#000000")),
    ("Highland", "Frost Tundra", ("#8C6A50", "#D9C9BA", "#4F3B2B", "#292019", "#000000")),
    ("Honey", "Village & Farmlands", ("#E3B65B", "#FFF2D6", "#8A6228", "#3B2D18", "#000000")),
    ("Dusk", "Ancient Forest", ("#6B5B53", "#C7BCB5", "#3D332E", "#241E1B", "#000000")),
    ("Pebble", "Coastal Shallows", ("#94999E", "#E3E6E8", "#50565C", "#292E33", "#000000")),
    ("Chestnut", "Village & Farmlands", ("#7A4329", "#C49C82", "#3F2113", "#24160F", "#000000")),
    ("Cream", "Village & Farmlands", ("#F0E6D2", "#FFFFFF", "#B8A488", "#42392F", "#000000")),
    ("Sage", "Emerald Swamp", ("#78946B", "#DCE6D3", "#42573A", "#253021", "#000000")),
    ("Sunbeam", "Sunlit Desert", ("#DEC08A", "#FCF5E6", "#9E7840", "#423420", "#000000")),
    ("Berry", "Ancient Forest", ("#B86058", "#F5E2DF", "#5E302C", "#2E1C1A", "#000000")),
    ("Harbor", "Coral Reefs", ("#4A8C99", "#E6F2F5", "#E88B5D", "#1E3B42", "#000000")),
]

# Base archetypes per sub-category
TERRESTRIAL_MONSTERS = [
    ("Dire Wolf", "quadruped", "wolf", "Medium", 1.35, "Run", "Pack Hunter"),
    ("Rock Golem", "golem", "rock", "Large", 3.1, "Heavy Walk", "Tank"),
    ("Forest Treant", "golem", "treant", "Giant", 4.2, "Heavy Walk", "Bruiser"),
    ("Cavern Troll", "golem", "brute", "Large", 2.9, "Walk", "Bruiser"),
    ("Crystal Beast", "quadruped", "armored", "Large", 2.1, "Run", "Charger"),
    ("Lava Brute", "golem", "lava", "Large", 3.3, "Heavy Walk", "Juggernaut"),
    ("Sandstalker Hound", "quadruped", "wolf", "Medium", 1.25, "Sprint", "Skirmisher"),
    ("Glacier Yeti", "golem", "yeti", "Large", 3.2, "Heavy Walk", "Bruiser"),
    ("Obsidian Boar", "quadruped", "boar", "Medium", 1.3, "Charge", "Charger"),
    ("Ruin Sentinel", "golem", "armored", "Large", 2.8, "March", "Guardian"),
    ("Alpha Bear", "quadruped", "bear", "Large", 2.0, "Walk/Charge", "Tank"),
    ("Spined Drakehound", "quadruped", "reptile", "Medium", 1.4, "Sprint", "Striker"),
    ("Bone Ravager", "quadruped", "wolf", "Medium", 1.5, "Sprint", "Assassin"),
    ("Swamp Behemoth", "golem", "moss", "Giant", 3.8, "Heavy Walk", "Tank"),
    ("Iron Colossus", "golem", "mech_golem", "Giant", 4.5, "Stomp", "Boss"),
    ("Saber Stalker", "quadruped", "feline", "Medium", 1.4, "Pounce", "Assassin"),
    ("Horned Minotaur", "golem", "minotaur", "Large", 2.6, "Charge", "Bruiser"),
    ("Dune Basilisk", "quadruped", "reptile", "Large", 1.6, "Slither/Run", "Ambush"),
    ("Feral Gargantuan", "golem", "brute", "Giant", 3.9, "Stomp", "Boss"),
    ("Thunder Stag", "quadruped", "deer", "Large", 2.2, "Gallop", "Elemental"),
    ("Ash Hyena", "quadruped", "wolf", "Small", 1.05, "Sprint", "Pack Hunter"),
    ("Magma Hound", "quadruped", "wolf", "Medium", 1.3, "Run", "Striker"),
    ("Shard Lynx", "quadruped", "feline", "Medium", 1.2, "Pounce", "Skirmisher"),
    ("Quartz Rhino", "quadruped", "armored", "Large", 2.0, "Charge", "Tank"),
]

INSECT_MONSTERS = [
    ("Armored Beetle", "insect", "beetle", "Small", 0.9, "Crawl", "Tank"),
    ("Razor Mantis", "insect", "mantis", "Medium", 1.7, "Skitter/Leap", "Assassin"),
    ("Dread Scorpion", "insect", "scorpion", "Medium", 1.3, "Skitter", "Ambush"),
    ("Giant Wasp", "insect", "wasp", "Small", 1.0, "Buzz/Fly", "Skirmisher"),
    ("Crystal Spider", "insect", "spider", "Medium", 1.15, "Skitter", "Ambush"),
    ("Titan Stag Beetle", "insect", "beetle", "Large", 1.85, "Heavy Crawl", "Bruiser"),
    ("Glow Moth", "insect", "moth", "Medium", 1.4, "Flutter", "Support"),
    ("Venom Dragonfly", "insect", "dragonfly", "Medium", 1.35, "Dart/Fly", "Striker"),
    ("Locust Raider", "insect", "locust", "Small", 0.85, "Hop/Fly", "Swarm"),
    ("Abyssal Centipede", "insect", "centipede", "Large", 1.2, "Slither/Crawl", "Striker"),
    ("Hive Queen", "insect", "wasp", "Large", 2.2, "Hover/Fly", "Boss"),
    ("Lantern Firefly", "insect", "firefly", "Tiny", 0.7, "Hover/Fly", "Scout"),
    ("Carapace Ant", "insect", "ant", "Small", 0.8, "Crawl", "Swarm"),
    ("Silk Weaver", "insect", "spider", "Large", 1.65, "Skitter", "Controller"),
    ("Amber Cicada", "insect", "cicada", "Small", 0.95, "Fly/Glide", "Scout"),
    ("Iron Scarab", "insect", "beetle", "Medium", 1.1, "Crawl/Fly", "Tank"),
]

FLYING_MONSTERS = [
    ("Wyvern", "flying", "dragon", "Giant", 3.6, "Fly", "Boss"),
    ("Sky Dragon", "flying", "dragon", "Giant", 4.4, "Fly", "Apex Boss"),
    ("Ash Drake", "flying", "dragon", "Large", 2.8, "Fly", "Striker"),
    ("Storm Griffin", "flying", "griffin", "Large", 2.5, "Fly/Walk", "Bruiser"),
    ("Frost Bat", "flying", "bat", "Small", 1.1, "Fly", "Swarm"),
    ("Phoenix", "flying", "bird_mon", "Large", 2.7, "Fly", "Elemental"),
    ("Stone Gargoyle", "flying", "gargoyle", "Medium", 2.1, "Fly/Perch", "Guardian"),
    ("Tempest Hawk", "flying", "bird_mon", "Medium", 1.6, "Soar", "Scout"),
    ("Harpy Stalker", "flying", "harpy", "Medium", 1.9, "Fly", "Skirmisher"),
    ("Manta Skyray", "flying", "skyray", "Large", 2.4, "Glide", "Support"),
    ("Blood Raven", "flying", "bird_mon", "Small", 1.0, "Fly", "Pack Hunter"),
    ("Thunder Roc", "flying", "bird_mon", "Giant", 3.9, "Soar", "Boss"),
    ("Nightwing Terror", "flying", "bat", "Large", 2.3, "Fly", "Assassin"),
    ("Cinder Valkyrie", "flying", "harpy", "Medium", 2.1, "Hover/Fly", "Striker"),
    ("Cloud Serpent", "flying", "serpent_fly", "Giant", 3.4, "Undulate/Fly", "Elemental"),
    ("Aether Owl", "flying", "owl_mon", "Medium", 1.65, "Glide", "Controller"),
    ("Iron Condor", "flying", "bird_mon", "Large", 2.4, "Soar", "Striker"),
    ("Siren Gull", "flying", "harpy", "Small", 1.4, "Fly", "Support"),
    ("Dread Mothra", "flying", "moth_big", "Large", 2.8, "Flutter", "Boss"),
    ("Spire Demon", "flying", "gargoyle", "Large", 2.7, "Fly", "Juggernaut"),
]

AQUATIC_MONSTERS = [
    ("Sea Serpent", "aquatic", "serpent", "Giant", 3.2, "Swim", "Boss"),
    ("Megalodon", "aquatic", "shark", "Giant", 3.5, "Swim", "Apex Predator"),
    ("Reef Shark", "aquatic", "shark", "Large", 2.2, "Swim", "Striker"),
    ("Kraken Spawn", "aquatic", "octopus", "Large", 2.6, "Swim", "Controller"),
    ("Abyssal Angler", "aquatic", "angler", "Medium", 1.7, "Swim", "Ambush"),
    ("Trench Crab", "aquatic", "crab", "Large", 1.8, "Walk/Swim", "Tank"),
    ("Jellyfish Colossus", "aquatic", "jelly", "Giant", 3.4, "Drift/Swim", "Controller"),
    ("Electric Eel", "aquatic", "eel", "Medium", 1.3, "Swim", "Striker"),
    ("Siren Ray", "aquatic", "ray", "Large", 1.8, "Glide/Swim", "Skirmisher"),
    ("Coral Leviathan", "aquatic", "serpent", "Giant", 4.1, "Swim", "Boss"),
    ("Spined Puffer", "aquatic", "puffer", "Small", 1.1, "Swim", "Tank"),
    ("Armored Nautilus", "aquatic", "nautilus", "Medium", 1.5, "Jet/Swim", "Support"),
    ("Void Squid", "aquatic", "octopus", "Large", 2.8, "Jet/Swim", "Assassin"),
    ("Riptide Barracuda", "aquatic", "fish", "Medium", 1.2, "Dart/Swim", "Striker"),
    ("Fjord Orca", "aquatic", "whale", "Giant", 3.1, "Swim", "Pack Hunter"),
    ("Depths Lobster", "aquatic", "crab", "Large", 1.65, "Walk/Swim", "Bruiser"),
    ("Biolume Medusa", "aquatic", "jelly", "Medium", 1.9, "Drift/Swim", "Support"),
    ("Bone Sawfish", "aquatic", "shark", "Large", 2.1, "Swim", "Bruiser"),
    ("Barnacle Turtle", "aquatic", "turtle", "Giant", 2.6, "Swim/Crawl", "Tank"),
    ("Kelp Horror", "aquatic", "octopus", "Giant", 3.3, "Swim", "Ambush"),
]

# Domestic, Communal & Cute Animals (200)
FARM_ANIMALS = [
    ("Riding Horse", "quadruped", "horse", "Large", 2.1, "Gallop", "Mount"),
    ("Swift Steed", "quadruped", "horse", "Large", 2.25, "Gallop", "Mount"),
    ("Village Pony", "quadruped", "pony", "Medium", 1.45, "Trot", "Cute Mount"),
    ("Starlight Unicorn", "quadruped", "unicorn", "Large", 2.2, "Gallop", "Mythic Mount"),
    ("Draft Mule", "quadruped", "horse", "Large", 1.95, "Walk/Trot", "Pack Mount"),
    ("Pack Donkey", "quadruped", "donkey", "Medium", 1.55, "Walk", "Pack Mount"),
    ("Fluffy Sheep", "quadruped", "sheep", "Small", 1.05, "Walk", "Livestock"),
    ("Mountain Goat", "quadruped", "goat", "Small", 1.15, "Climb/Walk", "Livestock"),
    ("Dairy Cow", "quadruped", "cow", "Large", 1.85, "Walk", "Livestock"),
    ("Chubby Pig", "quadruped", "pig", "Small", 0.9, "Trot", "Livestock"),
    ("Desert Camel", "quadruped", "camel", "Large", 2.35, "Walk", "Mount"),
    ("Cozy Alpaca", "quadruped", "llama", "Medium", 1.7, "Walk", "Companion"),
    ("Woolly Yak", "quadruped", "yak", "Large", 2.0, "Walk", "Pack Mount"),
    ("Gentle Ox", "quadruped", "cow", "Large", 2.05, "Walk", "Livestock"),
    ("Meadow Llama", "quadruped", "llama", "Medium", 1.75, "Walk", "Companion"),
]

PET_WOODLAND_ANIMALS = [
    ("Corgi Pup", "quadruped", "dog_cute", "Tiny", 0.62, "Trot/Hop", "Pet"),
    ("Loyal Hound", "quadruped", "dog", "Small", 0.92, "Run", "Companion"),
    ("Shiba Companion", "quadruped", "fox", "Small", 0.78, "Trot", "Pet"),
    ("Fluffy Kitten", "quadruped", "cat_cute", "Tiny", 0.55, "Pounce/Walk", "Pet"),
    ("Calico Cat", "quadruped", "cat_cute", "Tiny", 0.6, "Walk", "Pet"),
    ("Lop Bunny", "quadruped", "bunny", "Tiny", 0.52, "Hop", "Cute Critter"),
    ("Meadow Rabbit", "quadruped", "bunny", "Tiny", 0.58, "Hop", "Cute Critter"),
    ("Red Fox", "quadruped", "fox", "Small", 0.85, "Trot", "Woodland"),
    ("Arctic Fox", "quadruped", "fox", "Small", 0.8, "Trot", "Woodland"),
    ("Bamboo Panda", "quadruped", "panda", "Medium", 1.45, "Waddle/Walk", "Cute Wildlife"),
    ("Red Panda", "quadruped", "red_panda", "Tiny", 0.68, "Scurry", "Cute Pet"),
    ("Cozy Capybara", "quadruped", "capybara", "Small", 0.82, "Walk/Swim", "Communal"),
    ("Forest Fawn", "quadruped", "deer_cute", "Medium", 1.25, "Prance", "Wildlife"),
    ("Noble Stag", "quadruped", "deer", "Large", 1.95, "Gallop", "Wildlife"),
    ("River Otter", "quadruped", "otter", "Tiny", 0.6, "Scurry/Swim", "Cute Wildlife"),
    ("Bandit Raccoon", "quadruped", "raccoon", "Tiny", 0.64, "Scurry", "Woodland"),
    ("Bushy Squirrel", "quadruped", "squirrel", "Tiny", 0.48, "Scamper", "Woodland"),
    ("Prickly Hedgehog", "quadruped", "hedgehog", "Tiny", 0.42, "Waddle", "Cute Critter"),
    ("Sleepy Koala", "quadruped", "bear_cute", "Small", 0.72, "Climb/Walk", "Cute Wildlife"),
    ("Teddy Cub", "quadruped", "bear_cute", "Small", 0.85, "Waddle", "Cute Wildlife"),
]

BIRD_FRIENDLY_AQUATIC = [
    ("Farm Rooster", "flying", "chicken", "Tiny", 0.65, "Walk/Flutter", "Livestock"),
    ("Clucking Hen", "flying", "chicken", "Tiny", 0.56, "Walk", "Livestock"),
    ("Pond Duck", "flying", "duck", "Tiny", 0.58, "Waddle/Swim", "Waterfowl"),
    ("Graceful Swan", "flying", "swan", "Small", 1.05, "Glide/Swim", "Waterfowl"),
    ("Waddle Penguin", "flying", "penguin", "Small", 0.82, "Waddle/Swim", "Cute Critter"),
    ("Snow Owl", "flying", "owl", "Small", 0.78, "Fly", "Pet Bird"),
    ("Songbird Finch", "flying", "songbird", "Tiny", 0.45, "Fly", "Ambient"),
    ("Royal Peacock", "flying", "peacock", "Small", 1.15, "Strut", "Communal"),
    ("Playful Dolphin", "aquatic", "dolphin", "Large", 1.5, "Swim/Leap", "Friendly Sea"),
    ("Green Sea Turtle", "aquatic", "turtle", "Medium", 1.1, "Swim", "Friendly Sea"),
    ("Harbor Seal", "aquatic", "seal", "Medium", 0.95, "Swim/Slide", "Cute Sea"),
    ("Garden Koi", "aquatic", "koi", "Tiny", 0.65, "Swim", "Ambient"),
    ("Clownfish", "aquatic", "fish_cute", "Tiny", 0.48, "Swim", "Coral Critter"),
    ("Happy Frog", "quadruped", "frog", "Tiny", 0.44, "Hop/Swim", "Cute Critter"),
    ("Sunny Butterfly", "insect", "butterfly", "Tiny", 0.5, "Flutter", "Ambient"),
]

# Humanoid archetypes (6 categories x 100 = 600)
HUMANOID_GROUPS = {
    "caveman": {
        "category": "Prehistoric / Cavemen",
        "roles": [
            "Mammoth Hunter", "Flint Scout", "Cave Shaman", "Tribe Chieftain", "Stone-Axe Warrior",
            "Berry Gatherer", "Bone Crafter", "Fire Keeper", "Spear Stalker", "Pelt Nomad",
            "Ridge Climber", "Totem Elder", "Hide Tanner", "Fang Tracker", "River Fisher",
            "Hearth Healer", "Sling Thrower", "Cave Painter", "Mammoth Rider", "Obsidian Smith",
        ],
        "palettes": [
            ("#8A5A36", "#5E3D24", "#D9C3A3", "#D19E74", "#000000"),
            ("#6E472D", "#4A311E", "#E6D5B8", "#C28B61", "#000000"),
            ("#A3734B", "#664C34", "#C9A87C", "#E0B48F", "#000000"),
            ("#7D634A", "#4F3F2E", "#EDE0CB", "#B57B52", "#000000"),
            ("#5E4B3C", "#8F653E", "#F0E2CC", "#C9946B", "#FF7F2A"),
        ],
        "biomes": ["Ancient Forest", "Golden Plains", "Frost Tundra", "Volcanic Peaks"],
        "weapons": ["club", "spear", "stone_axe", "staff", "none"],
        "headgear": ["messy_hair", "bone_crown", "fur_hood", "skull_mask", "feather_band"],
    },
    "medieval": {
        "category": "Medieval / Middle-Aged",
        "roles": [
            "Iron Knight", "Sun Paladin", "Royal Guard", "Forest Ranger", "Longbow Archer",
            "Arcane Mage", "Village Cleric", "Master Blacksmith", "Guild Merchant", "Tavern Keeper",
            "Alchemist", "Plague Doctor", "Noble Lord", "Queen Consort", "Squire",
            "Road Bandit", "Halberdier", "Battle Bard", "Field Peasant", "Siege Engineer",
        ],
        "palettes": [
            ("#7A848E", "#8F2D2D", "#D9AD4E", "#E0B896", "#000000"),
            ("#2E4A70", "#9EA8B3", "#E6C25E", "#D6AA82", "#000000"),
            ("#405E3A", "#6E4D32", "#C9A25B", "#E6BF9C", "#000000"),
            ("#52453B", "#2B3D52", "#4AC9FF", "#CFA07E", "#4AC9FF"),
            ("#6E3A32", "#4F463E", "#D4B06A", "#BA8763", "#000000"),
        ],
        "biomes": ["Ruined Citadel", "Village & Farmlands", "Golden Plains", "Ancient Forest"],
        "weapons": ["sword", "shield_sword", "halberd", "staff", "axe", "none"],
        "headgear": ["knight_helm", "crown", "wizard_hat", "hood", "plague_mask", "circlet"],
    },
    "robot": {
        "category": "Robotics & Mecha",
        "roles": [
            "Combat Automaton", "Scout Strider", "Heavy Loader Bot", "Medical Unit", "Mining Rig",
            "Sentinel Guard", "Repair Drone", "Stealth Chassis", "Artillery Mech", "Courier Bot",
            "Solar Harvester", "Deep-Sea Diver Bot", "Reactor Tech", "Retro Tin Bot", "Forge Mech",
            "Beacon Warden", "Plasma Trooper", "Cargo Mule Bot", "Archivist Unit", "Shield Bearer Bot",
        ],
        "palettes": [
            ("#C7CFD6", "#3E4752", "#3BE0FF", "#22272E", "#42EBFF"),
            ("#E08B36", "#3B4047", "#FFE066", "#23262B", "#FFD447"),
            ("#5E6B78", "#2E353D", "#FF5E3A", "#1E2226", "#FF6847"),
            ("#9EA69E", "#4A524C", "#7FF06C", "#2A2E2B", "#70F05C"),
            ("#D9D4C7", "#59534B", "#52E5D2", "#2B2723", "#4AE8D4"),
        ],
        "biomes": ["Neon Outpost", "Ruined Citadel", "Volcanic Peaks", "Crystal Caverns"],
        "weapons": ["plasma_rifle", "energy_blade", "shield_arm", "wrench_arm", "none"],
        "headgear": ["box_head", "dome_head", "antenna_head", "visor_helm", "twin_optic"],
    },
    "android": {
        "category": "Androids & Cyborgs",
        "roles": [
            "Synth Runner", "Cyber Samurai", "Neon Courier", "AI Diplomat", "Bionic Medic",
            "Tactical Android", "Holo Engineer", "Orbital Colonist", "Chrono Hacker", "Valkyrie Synth",
            "Zero-G Pilot", "Chrome Duelist", "Neural Scribe", "Exo Ranger", "Data Broker",
            "Pulse Guardian", "Aegis Operative", "Cyber Idol", "Quantum Scout", "Bio-Link Monk",
        ],
        "palettes": [
            ("#DCE3EA", "#28303B", "#2EE6D6", "#E8C5B0", "#38F2E2"),
            ("#2E3440", "#4C566A", "#FF6B3D", "#D1A384", "#FF784D"),
            ("#EBF0F5", "#5C6B7A", "#4CC9FF", "#C49574", "#66D4FF"),
            ("#3A4042", "#78858A", "#C4F542", "#E3BA9C", "#BAFA42"),
            ("#404859", "#B5BDC9", "#FFD166", "#B07D5E", "#FFD97A"),
        ],
        "biomes": ["Neon Outpost", "Sky Isles", "Coastal Shallows", "Ruined Citadel"],
        "weapons": ["katana_neon", "plasma_rifle", "data_tablet", "spear_tech", "none"],
        "headgear": ["cyber_visor", "halo_ring", "sleek_hair", "oni_mech", "com_earset"],
    },
    "kemonomimi": {
        "category": "Animal-Eared & Horned People",
        "roles": [
            "Cat-Ear Rogue", "Fox Shrine Keeper", "Bunny Acrobat", "Wolf Knight", "Oni Warrior",
            "Deer-Antler Druid", "Dragon-Horn Lancer", "Bear-Ear Smith", "Mouse-Ear Scribe", "Lynx Archer",
            "Jackal Nomad", "Tanuki Merchant", "Ram-Horn Mystic", "Owl-Ear Scholar", "Tiger Brawler",
            "Neko Café Hero", "Kitsune Dancer", "Horned Paladin", "Elf-Ear Ranger", "Faun Musician",
        ],
        "palettes": [
            ("#3B4E6B", "#E8E2D6", "#E88B5D", "#F0C8AE", "#000000"),
            ("#B83B32", "#F7F2E8", "#E6B84D", "#E8BE9E", "#000000"),
            ("#3E6E52", "#D9E6C3", "#A6E066", "#D9A886", "#8CF25A"),
            ("#4F566B", "#C7CCD9", "#5ED6E8", "#F2CEB8", "#5CE1F5"),
            ("#6E4838", "#E3CFB8", "#E0A84B", "#C9936D", "#000000"),
        ],
        "biomes": ["Ancient Forest", "Village & Farmlands", "Golden Plains", "Sky Isles"],
        "weapons": ["katana", "staff", "spear", "sword", "none"],
        "headgear": ["cat_ears", "fox_ears", "bunny_ears", "oni_horns", "antlers", "wolf_ears", "dragon_horns", "elf_ears"],
    },
    "modern": {
        "category": "Modern & Camera-Head Humans",
        "roles": [
            "Camera-Head Scout", "Cinema-Head Hero", "Retro-TV Wanderer", "Lens-Head Agent", "VHS-Cam Chronicler",
            "Broadcast Knight", "Drone-Cam Operator", "Modern Explorer", "Trail Hiker", "Marine Biologist",
            "Deep-Sea Diver", "Bush Pilot", "Street Artist", "Field Medic", "Camp Chef",
            "Urban Courier", "Lighthouse Keeper", "Botanist", "Archeologist", "Radio Operator",
        ],
        "palettes": [
            ("#2E343B", "#505A66", "#E84C3D", "#E3BA9C", "#FF3B30"),
            ("#3E5E7A", "#D9E2EC", "#F2A93B", "#D19E7A", "#3BE0FF"),
            ("#5E6B4F", "#C4B498", "#E08B3C", "#BD8662", "#000000"),
            ("#40454C", "#8C96A0", "#42E695", "#F0C8AE", "#42F59E"),
            ("#8A3D36", "#E6DED3", "#3B9EE8", "#C9946B", "#3BAEFF"),
        ],
        "biomes": ["Village & Farmlands", "Neon Outpost", "Coastal Shallows", "Golden Plains"],
        "weapons": ["camera_rig", "backpack_tool", "lantern", "none", "staff"],
        "headgear": ["camera_head", "cinema_cam", "tv_head", "cap", "helmet_modern", "hair_modern"],
    },
}


def _make_entry(
    cid: str,
    name: str,
    super_category: str,
    category: str,
    sub_category: str,
    archetype: str,
    body_plan: str,
    variant: str,
    size_class: str,
    target_height_m: float,
    movement_type: str,
    combat_role: str,
    temperament: str,
    biomes: List[str],
    colors: Tuple[str, str, str, str, str],
    rig_type: str,
    tags: List[str],
    seed: int,
    extra: dict | None = None,
) -> dict:
    folder = {
        "Monster": f"models/monsters/{_slug(sub_category)}",
        "Animal": f"models/animals/{_slug(sub_category)}",
        "Humanoid": f"models/humanoids/{_slug(sub_category)}",
    }[super_category]
    filename = f"{cid.lower()}_{_slug(name)}.glb"
    model_path = f"{folder}/{filename}"
    primary, secondary, accent, detail, emissive = colors
    entry = {
        "id": cid,
        "name": name,
        "super_category": super_category,
        "category": category,
        "sub_category": sub_category,
        "archetype": archetype,
        "body_plan": body_plan,
        "variant": variant,
        "size_class": size_class,
        "target_height_m": round(target_height_m, 2),
        "movement_type": movement_type,
        "combat_role": combat_role,
        "temperament": temperament,
        "biomes": biomes,
        "world_spawn_zone": BIOME_ZONES.get(biomes[0], "Open World"),
        "colors": {
            "primary": primary,
            "secondary": secondary,
            "accent": accent,
            "detail": detail,
            "emissive": emissive,
        },
        "rig_type": rig_type,
        "tags": tags,
        "seed": seed,
        "model_path": model_path,
        "description": (
            f"{size_class} {category.lower()} ({archetype.lower()}) found in "
            f"{', '.join(biomes)}. Movement: {movement_type}. Role: {combat_role}."
        ),
    }
    if extra:
        entry.update(extra)
    return entry


def build_catalog(
    n_monsters: int = 400,
    n_animals: int = 200,
    n_humanoids: int = 600,
    master_seed: int = 42,
) -> List[dict]:
    """Deterministically build the full structured character catalog."""
    rng = random.Random(master_seed)
    entries: List[dict] = []

    # ------------------------------------------------------------------
    # 1) MONSTERS (default 400: 120 terrestrial, 80 insect, 100 flying, 100 aquatic)
    # ------------------------------------------------------------------
    m_ter = int(round(n_monsters * 0.30))
    m_ins = int(round(n_monsters * 0.20))
    m_fly = int(round(n_monsters * 0.25))
    m_aqu = n_monsters - (m_ter + m_ins + m_fly)

    monster_buckets = [
        ("Terrestrial", TERRESTRIAL_MONSTERS, m_ter, ["Volcanic Peaks", "Ancient Forest", "Frost Tundra", "Sunlit Desert", "Emerald Swamp", "Ruined Citadel", "Crystal Caverns"]),
        ("Insect", INSECT_MONSTERS, m_ins, ["Ancient Forest", "Emerald Swamp", "Sunlit Desert", "Crystal Caverns", "Golden Plains"]),
        ("Flying", FLYING_MONSTERS, m_fly, ["Sky Isles", "Volcanic Peaks", "Frost Tundra", "Ruined Citadel", "Coastal Shallows"]),
        ("Aquatic", AQUATIC_MONSTERS, m_aqu, ["Deep Abyssal Sea", "Open Ocean", "Coral Reefs", "Frozen Fjord", "Coastal Shallows"]),
    ]
    used_names = set()
    mid = 1
    for sub_cat, pool, count, biome_pool in monster_buckets:
        filtered_prefixes = [
            p for p in PREFIXES_MONSTER if p[1] in biome_pool or len(biome_pool) == 0
        ] or PREFIXES_MONSTER
        for i in range(count):
            arch_name, body_plan, variant, size_cls, base_h, move, role = pool[i % len(pool)]
            pref, primary_biome, pal = filtered_prefixes[(i * 7 + i // len(pool)) % len(filtered_prefixes)]
            tier_idx = i // (len(pool) * 2)
            tier_suffix = ["", " Alpha", " Elder", " Titan", " Prime"][min(tier_idx, 4)]
            name = f"{pref} {arch_name}{tier_suffix}".strip()
            k = 2
            while name in used_names:
                name = f"{pref} {arch_name} Mk-{k}"
                k += 1
            used_names.add(name)

            pal_j = tuple(_jitter_hex(c, rng, 16) if c != "#000000" else c for c in pal)
            h = base_h * rng.uniform(0.88, 1.24) * (1.0 + tier_idx * 0.08)
            sec_biome = rng.choice([b for b in biome_pool if b != primary_biome] or biome_pool)
            rig_map = {
                "quadruped": "Quadruped_18",
                "golem": "BipedHeavy_16",
                "insect": "Hexapod_22" if variant != "spider" else "Octopod_24",
                "flying": "WingedAvian_20",
                "aquatic": "SwimChain_16" if variant not in ("octopus", "jelly") else "Tentacle_20",
            }
            entries.append(
                _make_entry(
                    cid=f"MON_{mid:04d}",
                    name=name,
                    super_category="Monster",
                    category=f"{sub_cat} Monster",
                    sub_category=sub_cat,
                    archetype=arch_name,
                    body_plan=body_plan,
                    variant=variant,
                    size_class=size_cls,
                    target_height_m=h,
                    movement_type=move,
                    combat_role=role,
                    temperament="Hostile" if role not in ("Scout", "Support") else "Territorial",
                    biomes=[primary_biome, sec_biome],
                    colors=pal_j,
                    rig_type=rig_map.get(body_plan, "Creature_16"),
                    tags=["monster", sub_cat.lower(), variant, primary_biome.lower().replace(" ", "_"), role.lower().replace(" ", "_")],
                    seed=int(hashlib.md5(f"MON_{mid}_{name}".encode()).hexdigest()[:8], 16),
                )
            )
            mid += 1

    # ------------------------------------------------------------------
    # 2) DOMESTIC, COMMUNAL & CUTE ANIMALS (default 200: 60 farm/mounts, 80 pets/woodland, 60 birds/friendly sea)
    # ------------------------------------------------------------------
    a_farm = int(round(n_animals * 0.30))
    a_pet = int(round(n_animals * 0.40))
    a_bird = n_animals - (a_farm + a_pet)

    animal_buckets = [
        ("Mounts & Farm", FARM_ANIMALS, a_farm, ["Village & Farmlands", "Golden Plains", "Frost Tundra", "Sunlit Desert"]),
        ("Cute Pets & Woodland", PET_WOODLAND_ANIMALS, a_pet, ["Village & Farmlands", "Ancient Forest", "Golden Plains", "Frost Tundra"]),
        ("Birds & Friendly Aquatic", BIRD_FRIENDLY_AQUATIC, a_bird, ["Coastal Shallows", "Coral Reefs", "Village & Farmlands", "Golden Plains", "Frozen Fjord"]),
    ]
    aid = 1
    for sub_cat, pool, count, biome_pool in animal_buckets:
        for i in range(count):
            arch_name, body_plan, variant, size_cls, base_h, move, role = pool[i % len(pool)]
            pref, primary_biome, pal = PREFIXES_ANIMAL[(i * 3 + aid) % len(PREFIXES_ANIMAL)]
            if sub_cat == "Birds & Friendly Aquatic" and body_plan == "aquatic":
                primary_biome = rng.choice(["Coastal Shallows", "Coral Reefs", "Open Ocean", "Frozen Fjord"])
            elif sub_cat == "Mounts & Farm" and variant in ("horse", "pony", "unicorn", "cow", "sheep", "pig"):
                primary_biome = rng.choice(["Village & Farmlands", "Golden Plains"])
            name = f"{pref} {arch_name}"
            k = 2
            while name in used_names:
                name = f"{pref} {arch_name} {k}"
                k += 1
            used_names.add(name)

            pal_j = tuple(_jitter_hex(c, rng, 18) if c != "#000000" else c for c in pal)
            h = base_h * rng.uniform(0.90, 1.15)
            sec_biome = rng.choice([b for b in biome_pool if b != primary_biome] or biome_pool)
            rig_map = {
                "quadruped": "Quadruped_Cute_18",
                "flying": "Avian_Cute_16",
                "aquatic": "Swim_Friendly_14",
                "insect": "Winged_Tiny_10",
            }
            entries.append(
                _make_entry(
                    cid=f"ANI_{aid:04d}",
                    name=name,
                    super_category="Animal",
                    category="Domestic & Cute Animal",
                    sub_category=sub_cat,
                    archetype=arch_name,
                    body_plan=body_plan,
                    variant=variant,
                    size_class=size_cls,
                    target_height_m=h,
                    movement_type=move,
                    combat_role=role,
                    temperament="Friendly" if role in ("Mount", "Cute Mount", "Mythic Mount", "Pet", "Companion", "Communal") else "Peaceful",
                    biomes=[primary_biome, sec_biome],
                    colors=pal_j,
                    rig_type=rig_map.get(body_plan, "Animal_14"),
                    tags=["animal", "cute", "friendly", variant, role.lower().replace(" ", "_")],
                    seed=int(hashlib.md5(f"ANI_{aid}_{name}".encode()).hexdigest()[:8], 16),
                )
            )
            aid += 1

    # ------------------------------------------------------------------
    # 3) HUMANOIDS (default 600: 100 of each of the 6 major groups!)
    # ------------------------------------------------------------------
    group_keys = ["caveman", "medieval", "robot", "android", "kemonomimi", "modern"]
    per_group = n_humanoids // len(group_keys)
    rem = n_humanoids % len(group_keys)

    titles = ["Novice", "Veteran", "Elite", "Master", "Elder", "Nomad", "Royal", "Wandering", "Frost", "Ember", "Dawn", "Dusk", "Star", "Iron", "Moss", "Azure"]
    hid = 1
    for gi, gkey in enumerate(group_keys):
        g = HUMANOID_GROUPS[gkey]
        cnt = per_group + (1 if gi < rem else 0)
        for i in range(cnt):
            role = g["roles"][i % len(g["roles"])]
            pal = g["palettes"][(i * 3 + gi) % len(g["palettes"])]
            pal_j = tuple(_jitter_hex(c, rng, 18) if c != "#000000" else c for c in pal)
            title = titles[(i // len(g["roles"]) + i * 2) % len(titles)]
            # Keep camera-head humans explicitly recognizable
            if gkey == "modern" and i < 35:
                headgear = ["camera_head", "cinema_cam", "tv_head"][i % 3]
                if "Camera" not in role and "Cinema" not in role and "TV" not in role and "Lens" not in role and "VHS" not in role and "Broadcast" not in role and "Drone-Cam" not in role:
                    role = ["Camera-Head Scout", "Cinema-Head Hero", "Retro-TV Wanderer", "Lens-Head Agent"][i % 4]
            else:
                headgear = g["headgear"][i % len(g["headgear"])]

            weapon = g["weapons"][i % len(g["weapons"])]
            name = f"{title} {role}"
            k = 2
            while name in used_names:
                name = f"{title} {role} #{k}"
                k += 1
            used_names.add(name)

            primary_biome = g["biomes"][i % len(g["biomes"])]
            sec_biome = g["biomes"][(i + 1) % len(g["biomes"])]
            h = rng.uniform(1.62, 1.94)
            if gkey == "robot" and ("Heavy" in role or "Artillery" in role or "Colossus" in role or "Mining" in role):
                h = rng.uniform(2.05, 2.48)
                size_cls = "Large"
            else:
                size_cls = "Medium"

            build_style = rng.choice(["standard", "athletic", "sturdy", "slender"])
            is_camera = headgear in ("camera_head", "cinema_cam", "tv_head")
            entries.append(
                _make_entry(
                    cid=f"HUM_{hid:04d}",
                    name=name,
                    super_category="Humanoid",
                    category=g["category"],
                    sub_category=gkey.capitalize(),
                    archetype=role,
                    body_plan="humanoid",
                    variant=gkey,
                    size_class=size_cls,
                    target_height_m=h,
                    movement_type="Walk/Run" if gkey != "robot" else "Walk/Boost",
                    combat_role=role,
                    temperament="Playable / NPC" if gkey not in ("robot",) else "NPC / Ally / Hostile",
                    biomes=[primary_biome, sec_biome],
                    colors=pal_j,
                    rig_type="Humanoid_22" if gkey != "kemonomimi" else "Humanoid_EarsTail_26",
                    tags=[
                        "humanoid",
                        gkey,
                        headgear,
                        weapon,
                        *(["camera_head"] if is_camera else []),
                        primary_biome.lower().replace(" ", "_"),
                    ],
                    seed=int(hashlib.md5(f"HUM_{hid}_{name}".encode()).hexdigest()[:8], 16),
                    extra={
                        "headgear": headgear,
                        "weapon": weapon,
                        "build": build_style,
                    },
                )
            )
            hid += 1

    return entries
