#!/usr/bin/env python3
"""
Render the seamless 34-frame PS4 dynamic-theme loop from a single image.

    python3 tools/render_frames.py [--src src/input.jpg] [--out out]

Outputs
    out/frames_png/00.png..33.png   lossless masters (use these for DDS)
    out/frames_jpg/00.jpg..33.jpg   intermediate JPGs (as requested)
    out/debug/masks_overlay.png     what is locked / swaying / rotating / drifting
    out/debug/base.png              colour-refreshed 1280x720 still

Every motion is a function of phase = 2*pi*t/N with integer frequencies, so
frame N would equal frame 0 exactly -> 33 -> 00 is a normal step, no jump.
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import masks as M   # noqa: E402
from blink import Blink  # noqa: E402


# ------------------------------------------------------------------ base ----
def make_base(src_path):
    src = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if src is None:
        raise SystemExit(f"cannot read {src_path}")
    if src.shape[1] > C.WIDTH:
        # hochskalierte Quelle (Real-ESRGAN): sauber herunterrechnen, nur leicht nachschärfen
        up = cv2.resize(src, (C.WIDTH, C.HEIGHT), interpolation=cv2.INTER_AREA).astype(np.float32)
        amount, sigma = C.UNSHARP_AMOUNT_HQ, C.UNSHARP_SIGMA_HQ
    else:
        up = cv2.resize(src, (C.WIDTH, C.HEIGHT), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
        # mild JPEG-block cleanup that keeps edges/stars (edge-preserving)
        up = cv2.bilateralFilter(up, 5, 12, 3)
        amount, sigma = C.UNSHARP_AMOUNT, C.UNSHARP_SIGMA
    # crispness
    blur = cv2.GaussianBlur(up, (0, 0), sigma)
    up = up + amount * (up - blur)
    up = np.clip(up, 0, 255)
    # subtle colour refresh: saturation + gentle contrast
    hsv = cv2.cvtColor(up.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * C.SATURATION_GAIN, 0, 255)
    out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    out = (out - 128.0) * C.CONTRAST_GAIN + 128.0
    return np.clip(out, 0, 255).astype(np.uint8)


# --------------------------------------------------------------- effects ----
class Galaxy:
    """In-place rotation in the galaxy's own (de-projected) plane.

    A full 360 deg turn in 34 frames would be far too fast, so each frame mixes
    two copies rotated SWEEP deg apart (variance-preserving crossfade). The
    result is a continuous, gentle spin whose frame 33 -> 00 step is identical
    to every other step.
    """

    def __init__(self, base):
        self.base = base.astype(np.float32)
        self.u, self.v, _ = M.galaxy_coords(base.shape)
        self.alpha = M.galaxy_alpha(base.shape)[..., None]
        cx, cy = C.GALAXY_CENTER
        a, b = C.GALAXY_AXES
        th = np.deg2rad(C.GALAXY_TILT_DEG)
        self.p = (cx, cy, a, b, np.cos(th), np.sin(th))

    def rotated(self, deg):
        cx, cy, a, b, ct, st = self.p
        r = np.deg2rad(deg)
        u = self.u * np.cos(r) + self.v * np.sin(r)     # source coords (inverse map)
        v = -self.u * np.sin(r) + self.v * np.cos(r)
        X, Y = u * a, v * b
        mx = (cx + X * ct - Y * st).astype(np.float32)
        my = (cy + X * st + Y * ct).astype(np.float32)
        return cv2.remap(self.base, mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)

    def frame(self, t, n):
        p = t / n
        sweep = C.GALAXY_SWEEP_DEG * C.GALAXY_DIRECTION
        A = self.rotated(sweep * p)
        B = self.rotated(sweep * (p - 1.0))
        # smooth weights, w_a(0)=1, w_a(1)=0
        wa = 0.5 + 0.5 * np.cos(np.pi * p)
        wb = 1.0 - wa
        mean = wa * cv2.GaussianBlur(A, (0, 0), 6) + wb * cv2.GaussianBlur(B, (0, 0), 6)
        mix = wa * A + wb * B
        g = mean + (mix - mean) / np.sqrt(wa * wa + wb * wb)   # keep speckle contrast
        return np.clip(g, 0, 255), self.alpha


class Sprites:
    def __init__(self, base, sprite_masks):
        self.base = base.astype(np.float32)
        self.items = []
        for name, (alpha, hard) in sprite_masks.items():
            sp = C.SPRITES[name]
            x0, y0, x1, y1 = sp["bbox"]
            pad = 8
            X0, Y0 = max(0, x0 - pad), max(0, y0 - pad)
            X1, Y1 = min(C.WIDTH, x1 + pad), min(C.HEIGHT, y1 + pad)
            a = alpha[Y0:Y1, X0:X1][..., None]
            rgb = self.base[Y0:Y1, X0:X1] * a
            self.items.append((name, sp, (X0, Y0, X1, Y1), rgb, a))

    def composite(self, frame, t, n):
        ph = 2 * np.pi * t / n
        for name, sp, (X0, Y0, X1, Y1), rgb, a in self.items:
            q = ph + 2 * np.pi * sp["phase"]
            dx = sp["amp"][0] * np.sin(q)
            dy = sp["amp"][1] * np.cos(q)
            tilt = sp["tilt"] * np.sin(q + 0.7)
            h, w = a.shape[:2]
            Mx = cv2.getRotationMatrix2D((w / 2, h / 2), tilt, 1.0)
            Mx[0, 2] += dx
            Mx[1, 2] += dy
            rgb2 = cv2.warpAffine(rgb, Mx, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT)
            a2 = cv2.warpAffine(a[..., 0], Mx, (w, h), flags=cv2.INTER_CUBIC,
                                borderMode=cv2.BORDER_CONSTANT)
            a2 = np.clip(a2, 0, 1)[..., None]
            roi = frame[Y0:Y1, X0:X1]
            frame[Y0:Y1, X0:X1] = roi * (1 - a2) + np.clip(rgb2, 0, None)
        return frame


class Hair:
    def __init__(self, weight):
        self.w = weight
        H, W = weight.shape
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def warp(self, frame, t, n):
        ph = 2 * np.pi * t / n
        q = ph + self.xx * C.HAIR_WAVE_PER_PX
        dx = C.HAIR_SWAY_PX * self.w * np.sin(q)
        dy = C.HAIR_LIFT_PX * self.w * np.sin(2 * q)   # tiny lift on each swing
        mx = (self.xx - dx).astype(np.float32)
        my = (self.yy - dy).astype(np.float32)
        warped = cv2.remap(frame, mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
        m = (self.w > 1e-4)[..., None]
        return np.where(m, warped, frame)


def select_star_sparkles(star, phase_map, freq_map):
    """Choose spaced bright star centers for small seamless four-point glints."""
    luma = star.max(axis=2)
    local_max = cv2.dilate(luma, np.ones((5, 5), np.uint8))
    peaks = np.argwhere((luma >= C.STAR_SPARKLE_MIN_LUMA) & (luma >= local_max - 1e-3))
    if not len(peaks):
        return []

    order = np.argsort(luma[peaks[:, 0], peaks[:, 1]])[::-1]
    selected = []
    min_d2 = C.STAR_SPARKLE_MIN_DISTANCE ** 2
    for i in order:
        y, x = map(int, peaks[i])
        if any((y - sy) ** 2 + (x - sx) ** 2 < min_d2 for sy, sx, *_ in selected):
            continue
        strength = float(np.clip(luma[y, x] / 110.0, 0.45, 1.0))
        arm = int(np.clip(4 + luma[y, x] / 36.0, 4, C.STAR_SPARKLE_MAX_ARM_PX))
        selected.append((y, x, arm, float(phase_map[y, x]), float(freq_map[y, x]), strength))
        if len(selected) >= C.STAR_SPARKLE_COUNT:
            break
    return selected


def add_star_sparkles(frame, sparkles, phase):
    """Add brief, bright, four-point flashes over selected stars."""
    color = np.array((1.10, 1.04, 0.98), np.float32)  # faintly cool white, BGR
    for y, x, arm, star_phase, freq, strength in sparkles:
        wave = np.sin(freq * phase + star_phase)
        pulse = np.clip((wave - C.STAR_SPARKLE_THRESHOLD) / (1.0 - C.STAR_SPARKLE_THRESHOLD), 0.0, 1.0) ** 1.5
        if pulse <= 0:
            continue
        gain = C.STAR_SPARKLE_GAIN * pulse * strength
        frame[y, x] += color * gain * 1.35
        for d in range(1, arm + 1):
            fade = (1.0 - d / (arm + 1.0)) ** 1.35
            for sign in (-1, 1):
                xx, yy = x + sign * d, y + sign * d
                if 0 <= xx < frame.shape[1]:
                    frame[y, xx] += color * gain * fade
                if 0 <= yy < frame.shape[0]:
                    frame[yy, x] += color * gain * fade
                if d <= max(1, arm // 2):
                    diag_fade = fade * 0.28
                    if 0 <= xx < frame.shape[1] and 0 <= yy < frame.shape[0]:
                        frame[yy, xx] += color * gain * diag_fade
                    if 0 <= xx < frame.shape[1] and 0 <= y - sign * d < frame.shape[0]:
                        frame[y - sign * d, xx] += color * gain * diag_fade


# ---------------------------------------------------------------- render ----
def build(src_path, out_dir):
    out_dir = Path(out_dir)
    for d in ("frames_png", "frames_jpg", "debug"):
        (out_dir / d).mkdir(parents=True, exist_ok=True)

    base = make_base(src_path)
    cv2.imwrite(str(out_dir / "debug" / "base.png"), base)

    lock, girl = M.lock_mask(base)
    protect = (lock | girl).astype(bool)
    hair_w = M.hair_weight(base, lock, girl)
    gal_a = M.galaxy_alpha(base.shape)
    sp_masks = M.sprite_masks(base)

    # clean plate behind the drifting sprites
    sp_union = np.zeros(base.shape[:2], np.uint8)
    for _, hard in sp_masks.values():
        sp_union |= hard
    sp_hole = cv2.dilate(sp_union, np.ones((9, 9), np.uint8))
    plate = cv2.inpaint(base, sp_hole, 5, cv2.INPAINT_TELEA).astype(np.float32)

    # stars + nebula only in open space
    character = np.zeros(base.shape[:2], bool)          # whole boy+hair+girl area
    hx0, hy0, hx1, hy1 = C.HAIR_BBOX
    character[hy0:hy1, hx0:hx1] = True
    space_excl = (protect | character | (hair_w > 0) | (gal_a > 0) | (sp_hole > 0)).astype(np.uint8)
    space_excl = cv2.dilate(space_excl, np.ones((7, 7), np.uint8))
    star, s_phase, s_freq, _ = M.star_layer(base, space_excl)
    sparkles = select_star_sparkles(star, s_phase, s_freq)
    space = 1.0 - cv2.GaussianBlur(space_excl.astype(np.float32), (0, 0), 4)
    neb = cv2.GaussianBlur(base.astype(np.float32), (0, 0), C.NEBULA_BLUR / 3)
    yy, xx = np.mgrid[0:C.HEIGHT, 0:C.WIDTH].astype(np.float32)
    neb_phase = 2 * np.pi * (0.7 * xx / C.WIDTH + 0.3 * yy / C.HEIGHT)

    galaxy = Galaxy(base)
    sprites = Sprites(base, sp_masks)
    hair = Hair(hair_w)
    blink = Blink(base)
    base_f = base.astype(np.float32)

    _debug_overlay(base, lock, girl, hair_w, gal_a, sp_union, star, out_dir / "debug" / "masks_overlay.png")

    n = C.N_FRAMES
    for t in range(n):
        ph = 2 * np.pi * t / n
        f = plate.copy()
        # stars twinkle (integer cycles per loop)
        tw = C.STAR_TWINKLE_AMP * np.sin(s_freq * ph + s_phase)
        f += star * tw[..., None]
        add_star_sparkles(f, sparkles, ph)
        # soft nebula glow
        f += neb * (C.NEBULA_GLOW_AMP * np.sin(ph + neb_phase) * space)[..., None]
        # spiral galaxy
        g, ga = galaxy.frame(t, n)
        f = f * (1 - ga) + g * ga
        # planets / saucers drift
        f = sprites.composite(f, t, n)
        # dreadlocks sway
        f = hair.warp(f, t, n)
        # hard lock: face, eye, neck, shirt, girl are bit-identical every frame
        f[protect] = base_f[protect]
        # blink: only inside the eye outline, only on BLINK_CLOSURE frames
        f = blink.apply(f, base_f, t)
        f = np.clip(f + 0.5, 0, 255).astype(np.uint8)

        name = f"{t:02d}"
        cv2.imwrite(str(out_dir / "frames_png" / f"{name}.png"), f)
        cv2.imwrite(str(out_dir / "frames_jpg" / f"{name}.jpg"), f,
                    [cv2.IMWRITE_JPEG_QUALITY, C.JPEG_QUALITY, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                     cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        print(f"frame {name} done", flush=True)

    np.save(out_dir / "debug" / "lock_mask.npy", protect)
    np.save(out_dir / "debug" / "eye_mask.npy", blink.interior)
    print(f"wrote {n} frames to {out_dir}")


def _debug_overlay(base, lock, girl, hair_w, gal_a, sp_union, star, path):
    o = base.astype(np.float32) * 0.45
    o[lock.astype(bool)] = o[lock.astype(bool)] * 0.4 + np.array([0, 0, 255]) * 0.6        # red   = locked boy
    o[girl.astype(bool)] = o[girl.astype(bool)] * 0.4 + np.array([255, 0, 255]) * 0.6      # magenta = locked girl
    o += hair_w[..., None] * np.array([0, 255, 0]) * 0.7                                    # green = hair sway
    o += (gal_a[..., None] * np.array([255, 180, 0]) * 0.35)                                # blue/cyan = galaxy
    edges = cv2.Canny(sp_union * 255, 50, 150) > 0
    o[edges] = (0, 255, 255)                                                                # yellow = sprites
    o += star * 1.5                                                                         # twinkling stars
    cv2.imwrite(str(path), np.clip(o, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(C.SRC_IMAGE))
    ap.add_argument("--out", default=str(C.OUT_DIR))
    a = ap.parse_args()
    build(a.src, a.out)
