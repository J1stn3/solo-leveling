"""Gameplay constants (tile grid / combat tuning; tileSize = 32)."""

from __future__ import annotations

APP_DISPLAY_NAME = "Solo Leveling"

TILE_SIZE = 32
TILED_TILE_W = 16
MAP_W = 50
MAP_H = 50
SCALE = TILE_SIZE // TILED_TILE_W

PLAYER_START = (2 * TILE_SIZE, 3 * TILE_SIZE)
PLAYER_MAX_LIFE = 200.0
# World units per second (was 2.5×tile; bumped for snappier Flet desktop feel).
PLAYER_SPEED = TILE_SIZE * 4.0
PLAYER_MELEE_DAMAGE = 25.0
PLAYER_STAMINA_MAX = 100.0
PLAYER_MELEE_STAMINA = 15
PLAYER_RANGE_STAMINA = 10
PLAYER_RANGE_DAMAGE = 10.0

# Combat pacing (not in original Dart; improves game feel in keyboard-only Flet build)
MELEE_COOLDOWN = 0.32
RANGED_COOLDOWN = 0.42
KNOCKBACK_FORCE_ENEMY = 140.0
KNOCKBACK_FORCE_PLAYER = 100.0
KNOCKBACK_DRAG = 10.0

GOBLIN_LIFE = 120.0
GOBLIN_SPEED = TILE_SIZE * 1.5
GOBLIN_ATTACK = 25.0
GOBLIN_VISION = TILE_SIZE * 4
GOBLIN_ATTACK_INTERVAL = 0.8

IMP_LIFE = 80.0
IMP_SPEED = TILE_SIZE * 2.0
IMP_ATTACK = 10.0
IMP_VISION = TILE_SIZE * 5
IMP_ATTACK_INTERVAL = 0.3

MINI_LIFE = 150.0
MINI_SPEED = TILE_SIZE * 1.5
MINI_MELEE = 50.0 / 3.0
MINI_RANGE = 50.0
MINI_VISION_CHASE = TILE_SIZE * 3
MINI_VISION_RANGE = TILE_SIZE * 5
MINI_MELEE_INTERVAL = 0.3

BOSS_LIFE = 200.0
BOSS_SPEED = TILE_SIZE * 1.5
BOSS_ATTACK = 40.0
BOSS_VISION = TILE_SIZE * 4
BOSS_FIRST_SEE = TILE_SIZE * 6
BOSS_ATTACK_INTERVAL = 1.5
BOSS_SUMMON_INTERVAL = 2.0

SPIKE_DAMAGE = 60.0
POTION_HEAL = 30.0

STAMINA_REGEN = 2.0
STAMINA_REGEN_INTERVAL = 0.15

ENEMY_EMOTE_RADIUS = TILE_SIZE * 6

# Patrol: default loop half-size around spawn (world pixels)
GOBLIN_PATROL_HALF = TILE_SIZE * 2.5
IMP_PATROL_HALF = TILE_SIZE * 1.75
BOSS_CHILD_PATROL_HALF = TILE_SIZE * 1.25

# New Game+: extra dungeon runs on same map (dungeon_level 0 .. MAX-1)
MAX_DUNGEON_LEVELS = 3
ENEMY_HP_SCALE_PER_LEVEL = 0.18
ENEMY_DAMAGE_SCALE_PER_LEVEL = 0.1

# Inventory item ids (string keys)
ITEM_KEY = "key"
ITEM_POTION = "potion"
MAX_POTION_STACK = 9

# Camera: viewport culling margin (tiles beyond screen still drawn for smooth scroll)
VIEW_MARGIN_TILES = 3
# Higher = camera snaps to player faster (less laggy / “pulsing” background when moving).
CAMERA_LERP = 30.0

# Simulation tick rate (Hz).
GAME_LOOP_HZ = 40.0
# Redraw framebuffer every N sim ticks (40 Hz / 3 ≈ 13 texture updates/s). Stride 8 feels like a
# slideshow; stride 1 is heavy on CPU; 3 is a practical default with ``ft.Image`` + shell batching.
GAME_RENDER_STRIDE = 3
