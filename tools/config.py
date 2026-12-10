"""
Renderer settings. Coordinates are in 1280x720 output space.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_IMAGE = ROOT / "src" / "input_x4.png"
OUT_DIR = ROOT / "out"

WIDTH, HEIGHT = 1280, 720
N_FRAMES = 34
JPEG_QUALITY = 95
SUPERSAMPLE = 2
SEED = 7

SATURATION_GAIN = 1.08
CONTRAST_GAIN = 1.04
UNSHARP_AMOUNT = 0.45
UNSHARP_SIGMA = 1.1
UNSHARP_AMOUNT_HQ = 0.30
UNSHARP_SIGMA_HQ = 0.8

FACE_SKIN_SEEDS = [(560, 600), (720, 620), (640, 560), (600, 680)]
EYE_SEEDS = [(680, 560)]
SHIRT_SEEDS = [(600, 712), (620, 700)]
LOCK_DILATE_PX = 4
FACE_CORE_POLY = [(640, 500), (735, 500), (745, 600), (700, 660), (600, 690),
                  (560, 640), (560, 580)]
GIRL_POLY = [(498, 420), (520, 395), (590, 372), (665, 338), (705, 330),
             (735, 345), (745, 390), (752, 445), (735, 450), (700, 420),
             (640, 415), (560, 432), (528, 470), (500, 470)]

HAIR_BBOX = (480, 385, 800, 585)
HAIR_SWAY_PX = 2.2
HAIR_LIFT_PX = 0.6
HAIR_RAMP_Y = (440, 560)
HAIR_LOCK_FALLOFF = (2.0, 9.0)
HAIR_WAVE_PER_PX = 0.018

GALAXY_CENTER = (1044.0, 608.0)
GALAXY_AXES = (238.0, 99.0)
GALAXY_TILT_DEG = 10.2
GALAXY_SWEEP_DEG = 12.0
GALAXY_FEATHER = (0.86, 1.04)
GALAXY_DIRECTION = -1

SPRITES = {
    "earth":        dict(bbox=(432, 6, 542, 130),   amp=(2.0, 3.0), tilt=1.2, phase=0.00, thr=40),
    "satellite":    dict(bbox=(338, 74, 400, 110),  amp=(3.0, 1.5), tilt=2.0, phase=0.35, thr=45),
    "purple_moon":  dict(bbox=(768, 38, 830, 96),   amp=(1.5, 2.5), tilt=0.0, phase=0.60, thr=35),
    "pink_left":    dict(bbox=(0, 164, 54, 236),    amp=(0.0, 2.5), tilt=0.0, phase=0.15, thr=45),
    "teal_ufo":     dict(bbox=(498, 218, 582, 276), amp=(3.0, 1.5), tilt=1.5, phase=0.80, thr=45),
    "bubble":       dict(bbox=(334, 360, 396, 414), amp=(2.0, 2.5), tilt=0.0, phase=0.50, thr=45),
    "ring_saucer":  dict(bbox=(898, 16, 1165, 190), amp=(2.5, 1.5), tilt=0.6, phase=0.25, thr=55),
    "orange_ring":  dict(bbox=(930, 370, 1010, 440),amp=(1.5, 2.0), tilt=1.5, phase=0.70, thr=45),
    "pink_right":   dict(bbox=(1196, 166, 1280, 240),amp=(0.0, 2.0), tilt=0.0, phase=0.45, thr=45),
    "ring_planet":  dict(bbox=(36, 580, 262, 720),  amp=(2.5, 0.0), tilt=0.0, phase=0.90, thr=45),
}
SPRITE_FEATHER_PX = 1.5

STAR_TOPHAT_K = 7
STAR_MIN_LUMA = 28
STAR_TWINKLE_AMP = 0.70
STAR_FREQS = (1, 2)
STAR_SPARKLE_COUNT = 34
STAR_SPARKLE_MIN_LUMA = 40
STAR_SPARKLE_MIN_DISTANCE = 30
STAR_SPARKLE_MAX_ARM_PX = 12
STAR_SPARKLE_GAIN = 260.0
STAR_SPARKLE_THRESHOLD = 0.55
NEBULA_BLUR = 31
NEBULA_GLOW_AMP = 0.14

BLINK_CLOSURE = {20: 0.30, 21: 0.75, 22: 1.0, 23: 0.70, 24: 0.30}
BLINK_INSET_PX = 3
BLINK_CLOSED_LEVEL = 0.62
BLINK_LID_SAG_PX = 5.0
BLINK_LINE_PX = 2.2

BLOOM_THRESHOLD = 150
BLOOM_SIGMAS = (3.0, 10.0)
BLOOM_GAIN = (0.35, 0.22)
SHIMMER_AMP = 9.0
SHIMMER_PURPLE = (255, 75, 180)
SHIMMER_CYAN = (255, 170, 60)
VIGNETTE = 0.18

METEOR_FRAMES = (7, 14)
METEOR_START = (318.0, 128.0)
METEOR_END = (92.0, 292.0)
METEOR_TAIL_PX = 85.0
METEOR_PEAK = 0.55
METEOR_WIDTH = 1.6
