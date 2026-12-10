"""Mask construction: lock (face/girl), hair, galaxy, sprites, stars."""
import cv2
import numpy as np

import config as C


def _poly_mask(shape, pts):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.array(pts, np.int32)], 1)
    return m


def _flood_component(binary, seeds):
    """Union of connected components of `binary` that contain any seed."""
    n, lab = cv2.connectedComponents(binary.astype(np.uint8), connectivity=8)
    out = np.zeros_like(binary, np.uint8)
    for x, y in seeds:
        k = lab[y, x]
        if k:
            out |= (lab == k).astype(np.uint8)
    return out


def _fill_holes(m):
    h, w = m.shape
    ff = m.copy().astype(np.uint8) * 255
    pad = cv2.copyMakeBorder(ff, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    mask = np.zeros((h + 4, w + 4), np.uint8)
    cv2.floodFill(pad, mask, (0, 0), 255)
    holes = (pad[1:-1, 1:-1] == 0)
    return (m.astype(bool) | holes).astype(np.uint8)


def hsv_of(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2HSV)


def lock_mask(img):
    """Pixels that must be identical in every frame (boy's face/head/neck/shirt + girl)."""
    hsv = hsv_of(img)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)

    skin = (h <= 9) & (s > 90) & (v > 95) & (v < 185)
    skin[: 470] = False
    skin[:, :520] = False
    skin[:, 800:] = False
    face = _flood_component(skin, C.FACE_SKIN_SEEDS)
    face = _fill_holes(face)  # swallows mouth/ear/nose lines inside the face

    white = (v > 200) & (s < 40)
    eye = _flood_component(white, C.EYE_SEEDS)
    shirt = _flood_component((s < 45) & (v > 90) & (np.arange(img.shape[0])[:, None] > 650),
                             C.SHIRT_SEEDS)

    lock = face | eye | shirt | _poly_mask(img.shape, C.FACE_CORE_POLY)
    k = 2 * C.LOCK_DILATE_PX + 1
    lock = cv2.dilate(lock, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    # everything below the hairline of the boy (neck/shirt/outline to frame bottom)
    lower = np.zeros_like(lock)
    lower[655:, 540:700] = 1
    lock |= lower & cv2.dilate(face | shirt, np.ones((25, 25), np.uint8))
    girl = _poly_mask(img.shape, C.GIRL_POLY)
    return lock.astype(np.uint8), girl.astype(np.uint8)


def hair_weight(img, lock, girl):
    """Smooth 0..1 sway weight for the dreadlocks."""
    hsv = hsv_of(img)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    hair = ((h >= 9) & (h <= 24) & (s > 70) & (v > 35)) | ((h >= 9) & (h <= 20) & (v > 160) & (s > 60))
    x0, y0, x1, y1 = C.HAIR_BBOX
    box = np.zeros_like(lock)
    box[y0:y1, x0:x1] = 1
    hair = hair.astype(np.uint8) & box
    hair = cv2.morphologyEx(hair, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    # include the black outlines around strands
    hair = cv2.dilate(hair, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) & box
    w = hair.astype(np.float32)

    ys = np.arange(img.shape[0], dtype=np.float32)[:, None]
    a, b = C.HAIR_RAMP_Y
    t = np.clip((ys - a) / (b - a), 0, 1)
    w *= (t * t * (3 - 2 * t))

    # fade out near anything locked -> face/girl boundaries never get pulled
    protect = (lock | girl).astype(np.uint8)
    dist = cv2.distanceTransform(1 - protect, cv2.DIST_L2, 5)
    d0, d1 = C.HAIR_LOCK_FALLOFF
    f = np.clip((dist - d0) / (d1 - d0), 0, 1)
    w *= f * f * (3 - 2 * f)
    w = cv2.GaussianBlur(w, (0, 0), 2.0)
    w *= (1 - protect)
    return w


def galaxy_coords(shape):
    """Normalised elliptical coordinates (u, v, r) around the galaxy centre."""
    H, W = shape[:2]
    cx, cy = C.GALAXY_CENTER
    a, b = C.GALAXY_AXES
    th = np.deg2rad(C.GALAXY_TILT_DEG)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    u = (dx * np.cos(th) + dy * np.sin(th)) / a
    v = (-dx * np.sin(th) + dy * np.cos(th)) / b
    return u, v, np.sqrt(u * u + v * v)


def galaxy_alpha(shape):
    _, _, r = galaxy_coords(shape)
    r0, r1 = C.GALAXY_FEATHER
    t = np.clip((r1 - r) / (r1 - r0), 0, 1)
    return (t * t * (3 - 2 * t)).astype(np.float32)


def sprite_masks(img):
    """Return {name: (alpha float32 full-frame, hard uint8 full-frame)}."""
    hsv = hsv_of(img)
    out = {}
    for name, sp in C.SPRITES.items():
        x0, y0, x1, y1 = sp["bbox"]
        sub = hsv[y0:y1, x0:x1]
        m = ((sub[..., 2] > sp["thr"]) | (sub[..., 1] > 120) & (sub[..., 2] > 25)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 1:  # keep the main body only (stray stars stay in the background)
            keep = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
            m = (lab == keep).astype(np.uint8)
        m = _fill_holes(m)
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        full = np.zeros(img.shape[:2], np.uint8)
        full[y0:y1, x0:x1] = m
        alpha = cv2.GaussianBlur(full.astype(np.float32), (0, 0), C.SPRITE_FEATHER_PX)
        alpha = np.maximum(alpha, full * 0.0)  # keep float
        out[name] = (alpha, full)
    return out


def star_layer(img, exclude):
    """Positive top-hat 'star' layer + per-pixel twinkle phase/frequency maps."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (C.STAR_TOPHAT_K, C.STAR_TOPHAT_K))
    f = img.astype(np.float32)
    tophat = np.clip(f - cv2.morphologyEx(f, cv2.MORPH_OPEN, k), 0, None)
    luma = tophat.max(axis=2)
    seeds = (luma > C.STAR_MIN_LUMA).astype(np.uint8) & (1 - exclude)
    grow = cv2.dilate(seeds, np.ones((3, 3), np.uint8))
    n, lab = cv2.connectedComponents(grow)
    rng = np.random.default_rng(C.SEED)
    phases = rng.uniform(0, 2 * np.pi, n).astype(np.float32)
    freqs = rng.choice(C.STAR_FREQS, n).astype(np.float32)
    phases[0] = 0
    freqs[0] = 0
    sel = (lab > 0).astype(np.float32)
    layer = tophat * sel[..., None]
    return layer, phases[lab], freqs[lab], sel
