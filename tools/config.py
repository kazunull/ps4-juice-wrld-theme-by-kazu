"""
Central configuration for the PS4 dynamic theme loop.

All coordinates are in OUTPUT space (1280x720). Tweak values here only;
the other modules read everything from this file.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_IMAGE = ROOT / "src" / "input_x4.png"   # Real-ESRGAN x4 von input.jpg
OUT_DIR = ROOT / "out"

# ---------------------------------------------------------------- frames ----
WIDTH, HEIGHT = 1280, 720
N_FRAMES = 34            # 00..33 -> 34 x DXT1(1280x720, no mips) = 15,671,552 bytes
JPEG_QUALITY = 95
SEED = 7                 # deterministic star phases etc.

# --------------------------------------------------------- colour refresh ----
SATURATION_GAIN = 1.08   # subtle colour refresh
CONTRAST_GAIN = 1.04     # gentle S-ish contrast around mid grey
UNSHARP_AMOUNT = 0.45    # crispness after the 768->1280 upscale
UNSHARP_SIGMA = 1.1
UNSHARP_AMOUNT_HQ = 0.30  # nach Real-ESRGAN-Quelle (bereits scharf)
UNSHARP_SIGMA_HQ = 0.8

# ------------------------------------------------------------ lock areas ----
# Seed points used to flood-select the boy's face/neck/shirt/eye regions.
FACE_SKIN_SEEDS = [(560, 600), (720, 620), (640, 560), (600, 680)]
EYE_SEEDS = [(680, 560)]
SHIRT_SEEDS = [(600, 712), (620, 700)]
LOCK_DILATE_PX = 4       # grow the lock to swallow the black comic outlines
# Hard rectangle-ish polygon that is ALWAYS locked (eye + lid + face core).
FACE_CORE_POLY = [(640, 500), (735, 500), (745, 600), (700, 660), (600, 690),
                  (560, 640), (560, 580)]
# Girl in the white hoodie: always locked (pixel-identical every frame).
GIRL_POLY = [(498, 420), (520, 395), (590, 372), (665, 338), (705, 330),
             (735, 345), (745, 390), (752, 445), (735, 450), (700, 420),
             (640, 415), (560, 432), (528, 470), (500, 470)]

# ----------------------------------------------------------- dreadlocks ----
HAIR_BBOX = (480, 385, 800, 585)     # x0, y0, x1, y1 search window
HAIR_SWAY_PX = 2.2                   # max horizontal sway at the tips
HAIR_LIFT_PX = 0.6                   # tiny vertical component
HAIR_RAMP_Y = (440, 560)             # 0 weight at crown -> full at tips
HAIR_LOCK_FALLOFF = (2.0, 9.0)       # px distance from locked face where sway fades in
HAIR_WAVE_PER_PX = 0.018             # phase travel across strands (radians/px)

# ------------------------------------------------------- spiral galaxy ----
GALAXY_CENTER = (1044.0, 608.0)
GALAXY_AXES = (238.0, 99.0)          # semi-major, semi-minor
GALAXY_TILT_DEG = 10.2               # major axis tilt (image coords)
GALAXY_SWEEP_DEG = 12.0              # rotation per loop (seamless crossfade)
GALAXY_FEATHER = (0.86, 1.04)        # normalised radius feather band
GALAXY_DIRECTION = -1                # -1 = counter-clockwise on screen

# -------------------------------------------------------- drifting sprites ----
# name: bbox (x0,y0,x1,y1), drift amplitude (ax, ay) px, tilt amplitude deg,
#       phase (0..1), threshold for sprite extraction (HSV value).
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

# ------------------------------------------------------- stars & nebulae ----
STAR_TOPHAT_K = 7            # kernel for star isolation
STAR_MIN_LUMA = 28           # min tophat response to count as star
STAR_TWINKLE_AMP = 0.38      # +/- fraction of star brightness
STAR_FREQS = (1, 2)          # integer cycles per loop (keeps loop seamless)
STAR_SPARKLE_COUNT = 18      # selected bright stars get a short four-point glint
STAR_SPARKLE_MIN_LUMA = 50
STAR_SPARKLE_MIN_DISTANCE = 34
STAR_SPARKLE_MAX_ARM_PX = 8
STAR_SPARKLE_GAIN = 190.0
STAR_SPARKLE_THRESHOLD = 0.72 # only the brightest part of the twinkle becomes a glint
NEBULA_BLUR = 31
NEBULA_GLOW_AMP = 0.14       # +/- fraction of the low-freq colour layer

# ------------------------------------------------------------------ blink ----
# Closure per frame (0 = open, 1 = shut). Frames not listed are fully open and
# identical to the source eye. One quick, calm blink mid-loop; 00 and 33 open.
BLINK_CLOSURE = {20: 0.30, 21: 0.75, 22: 1.0, 23: 0.70, 24: 0.30}
BLINK_INSET_PX = 3      # erode this far inside the eye outline (outline never painted)
BLINK_CLOSED_LEVEL = 0.62 # lid edge height (fraction of eye) when shut
BLINK_LID_SAG_PX = 5.0    # lid edge curvature (lower in the middle)
BLINK_LINE_PX = 2.2       # thickness of the black lid line
