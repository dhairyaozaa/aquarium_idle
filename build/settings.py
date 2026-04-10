import pygame

FPS = 60
SAND_H = 58
PIXEL_SZ = 6
MIN_WINDOW_W = 320
MIN_WINDOW_H = 240

GROW_FAST = 1.0 / (5 * 60 * FPS)
GROW_SLOW = 1.0 / (30 * 60 * FPS)

DEEP = (5, 18, 45)
SURF_GLOW = (22, 100, 168)
SAND_LT = (200, 182, 132)
SAND_DK = (155, 135, 95)
BUBBLE_C = (185, 222, 255)
UI_BG = (6, 14, 28)
UI_BORDER = (32, 85, 155)
COIN_C = (255, 210, 45)
O2_GREEN = (75, 228, 115)
O2_RED = (228, 65, 50)
WARN_C = (255, 158, 35)
TXT = (212, 236, 255)
TXT_DIM = (110, 155, 200)
BTN_BLUE = (38, 125, 215)
BTN_HOV = (58, 155, 255)
PANEL_BG = (10, 22, 42)
CARD_BG = (16, 32, 54)
CARD_BG_ALT = (10, 24, 42)
CARD_HOVER = (27, 52, 84)
CARD_EDGE = (88, 165, 248)
CARD_EDGE_SOFT = (45, 92, 142)
GLASS_ACCENT = (170, 226, 255)
SUCCESS_C = (92, 225, 150)

SW = 1280
SH = 720
TANK = pygame.Rect(10, 65, 1258, 576)
SAND_Y = TANK.bottom - SAND_H

# Hunger / growth settings
# Hunger increases over time (per frame unit used in updates)
# Slower hunger: now takes ~12 minutes to fully starve instead of 8
HUNGER_RATE = 1.0 / (20 * 60 * FPS)
# Threshold above which fish will seek food
HUNGRY_THRESHOLD = 0.35
# How much hunger is reduced by eating plants (multiplies damage amount)
# Increased so each bite replenishes more hunger
HUNGER_EAT_PLANT = 1.4
# How much hunger is reduced by eating other fish
HUNGER_EAT_PREY = 1.0
# Minimum plant growth to leave intact when nibbling
MIN_PLANT_GROWTH = 0.10

# Save settings
SAVE_INTERVAL_SEC = 10
SAVE_FILE = "aquarium_save.json"

# Reproduction settings (seconds)
# Increased intervals and slightly lowered chance to reduce runaway growth
REPRO_INTERVAL_MIN_SEC = 60
REPRO_INTERVAL_MAX_SEC = 180
# Chance to produce offspring when timer expires
REPRO_CHANCE = 0.40
# Max fish allowed in tank to avoid runaway population
MAX_FISH = 30

# Reproduction visual / gestation tuning
# How long before birth to show a 'ready' indicator (seconds)
REPRO_READY_DISPLAY_SEC = 6
# If two fish are both within this window (seconds) and close, they'll mate
REPRO_READY_WINDOW_SEC = 8
# Gestation (seconds) range after mating before baby appears
REPRO_GESTATION_MIN_SEC = 2
REPRO_GESTATION_MAX_SEC = 5
# Pixel radius to search for a mate
REPRO_MATE_RADIUS = 140

# Flee settings (tuned)
FLEE_RADIUS = 120
FLEE_CHANCE = 0.65
FLEE_COOLDOWN_MIN_SEC = 6
FLEE_COOLDOWN_MAX_SEC = 14


def update_layout(width: int, height: int) -> None:
    global SW, SH, TANK, SAND_Y

    SW = max(MIN_WINDOW_W, int(width))
    SH = max(MIN_WINDOW_H, int(height))
    TANK = pygame.Rect(10, 65, SW - 22, SH - 144)
    SAND_Y = TANK.bottom - SAND_H