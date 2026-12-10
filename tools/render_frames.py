#!/usr/bin/env python3
"""
Render the 34 frame background loop.

    python tools/render_frames.py [--src src/input_x4.png] [--out out]
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C
import masks as M
from blink import Blink


def make_base(src_path, size=None, scale=1):
    src = cv2.imread(str(src_path), cv2.IMREAD_COLOR)
    if src is None:
        raise SystemExit(f"cannot read {src_path}")
    size = size or (C.WIDTH, C.HEIGHT)
    if src.shape[1] > size[0]:
        up = cv2.resize(src, size, interpolation=cv2.INTER_AREA).astype(np.float32)
        amount, sigma = C.UNSHARP_AMOUNT_HQ, C.UNSHARP_SIGMA_HQ * scale
    else:
        up = cv2.resize(src, size, interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
        up = cv2.bilateralFilter(up, 5, 12, 3)
        amount, sigma = C.UNSHARP_AMOUNT, C.UNSHARP_SIGMA
    blur = cv2.GaussianBlur(up, (0, 0), sigma)
    up = up + amount * (up - blur)
    up = np.clip(up, 0, 255)
    hsv = cv2.cvtColor(up.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * C.SATURATION_GAIN, 0, 255)
    out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    out = (out - 128.0) * C.CONTRAST_GAIN + 128.0
    return np.clip(out, 0, 255).astype(np.uint8)


class Galaxy:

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
        u = self.u * np.cos(r) + self.v * np.sin(r)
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
        wa = 0.5 + 0.5 * np.cos(np.pi * p)
        wb = 1.0 - wa
        mean = wa * cv2.GaussianBlur(A, (0, 0), 6) + wb * cv2.GaussianBlur(B, (0, 0), 6)
        mix = wa * A + wb * B
        g = mean + (mix - mean) / np.sqrt(wa * wa + wb * wb)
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
        dy = C.HAIR_LIFT_PX * self.w * np.sin(2 * q)
        mx = (self.xx - dx).astype(np.float32)
        my = (self.yy - dy).astype(np.float32)
        warped = cv2.remap(frame, mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
        m = (self.w > 1e-4)[..., None]
        return np.where(m, warped, frame)


def select_star_sparkles(star, phase_map, freq_map):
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
    color = np.array((1.10, 1.04, 0.98), np.float32)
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


class Shader:

    def __init__(self, shape, open_mask):
        H, W = shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.a = 2 * np.pi * (1.3 * xx / W + 0.6 * yy / H)
        self.b = 2 * np.pi * (-0.8 * xx / W + 1.1 * yy / H)
        self.mask = open_mask[..., None]
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
        self.vig = (1.0 - C.VIGNETTE * np.clip(r, 0, 1) ** 2.2 * open_mask)[..., None]
        self.purple = np.array(C.SHIMMER_PURPLE, np.float32) / 255.0
        self.cyan = np.array(C.SHIMMER_CYAN, np.float32) / 255.0

    def apply(self, f, ph):
        luma = f.mean(axis=2)
        bright = f * np.clip((luma - C.BLOOM_THRESHOLD) / (255 - C.BLOOM_THRESHOLD), 0, 1)[..., None]
        for sig, gain in zip(C.BLOOM_SIGMAS, C.BLOOM_GAIN):
            f = f + gain * cv2.GaussianBlur(bright, (0, 0), sig)
        wp = (0.5 + 0.5 * np.sin(self.a - ph)) ** 3
        wc = (0.5 + 0.5 * np.sin(self.b - 2 * ph)) ** 3
        tint = wp[..., None] * self.purple + wc[..., None] * self.cyan
        dark = 1.0 - np.clip(f / 255.0, 0, 1)
        f = f + C.SHIMMER_AMP * tint * dark * self.mask
        return f * self.vig


def meteor_layer(t, shape):
    f0, f1 = C.METEOR_FRAMES
    if not f0 <= t <= f1:
        return None
    H, W = shape[:2]
    S = 4
    p = (t - f0) / max(1, f1 - f0)
    env = np.sin(np.pi * (0.15 + 0.85 * p)) ** 1.5
    (x0, y0), (x1, y1) = C.METEOR_START, C.METEOR_END
    hx, hy = x0 + (x1 - x0) * p, y0 + (y1 - y0) * p
    L = np.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    canvas = np.zeros((H * S, W * S), np.float32)
    steps = 40
    for i in range(steps):
        a, b = i / steps, (i + 1) / steps
        pa = (hx - ux * C.METEOR_TAIL_PX * a, hy - uy * C.METEOR_TAIL_PX * a)
        pb = (hx - ux * C.METEOR_TAIL_PX * b, hy - uy * C.METEOR_TAIL_PX * b)
        val = (1 - a) ** 2
        cv2.line(canvas, (int(pa[0] * S), int(pa[1] * S)), (int(pb[0] * S), int(pb[1] * S)),
                 float(val), max(1, int(C.METEOR_WIDTH * S * (1 - 0.6 * a))), cv2.LINE_AA)
    cv2.circle(canvas, (int(hx * S), int(hy * S)), int(1.6 * S), 1.0, -1, cv2.LINE_AA)
    small = cv2.resize(canvas, (W, H), interpolation=cv2.INTER_AREA)
    glow = cv2.GaussianBlur(small, (0, 0), 2.5)
    lay = np.clip(small + 0.6 * glow, 0, 1.4) * env * C.METEOR_PEAK * 255.0
    color = np.array((1.0, 0.93, 0.97), np.float32)
    return lay[..., None] * color


def build(src_path, out_dir):
    out_dir = Path(out_dir)
    for d in ("frames_png", "frames_jpg", "debug"):
        (out_dir / d).mkdir(parents=True, exist_ok=True)

    S = C.SUPERSAMPLE
    W, H = C.WIDTH, C.HEIGHT
    base_hi = make_base(src_path, (W * S, H * S), S)
    base = cv2.resize(base_hi, (W, H), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(out_dir / "debug" / "base.png"), base)

    lock, girl = M.lock_mask(base)
    protect = (lock | girl).astype(bool)
    hair_w = M.hair_weight(base, lock, girl)
    gal_a = M.galaxy_alpha(base.shape)
    sp_masks = M.sprite_masks(base)

    sp_union = np.zeros(base.shape[:2], np.uint8)
    for _, hard in sp_masks.values():
        sp_union |= hard
    sp_hole = cv2.dilate(sp_union, np.ones((9, 9), np.uint8))

    character = np.zeros(base.shape[:2], bool)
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

    blink = Blink(base)
    base_f = base.astype(np.float32)

    fig = cv2.dilate(protect.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
    open_mask = 1.0 - np.clip(cv2.GaussianBlur(fig, (0, 0), 1.5) * 1.3, 0, 1)
    shader = Shader(base.shape, open_mask)

    _debug_overlay(base, lock, girl, hair_w, gal_a, sp_union, star, out_dir / "debug" / "masks_overlay.png")

    def frame_out(f, t, ph):
        f = shader.apply(f, ph)
        f[protect] = base_f[protect]
        f = blink.apply(f, base_f, t)
        f = np.clip(f + 0.5, 0, 255).astype(np.uint8)
        name = f"{t:02d}"
        cv2.imwrite(str(out_dir / "frames_png" / f"{name}.png"), f)
        cv2.imwrite(str(out_dir / "frames_jpg" / f"{name}.jpg"), f,
                    [cv2.IMWRITE_JPEG_QUALITY, C.JPEG_QUALITY, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                     cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        print(f"frame {name} done", flush=True)

    def up(m, interp=cv2.INTER_LINEAR):
        return cv2.resize(m.astype(np.float32), (W * S, H * S), interpolation=interp)

    _scale_config(S)
    try:
        sp_hole_hi = (up(sp_hole, cv2.INTER_NEAREST) > 0).astype(np.uint8)
        plate_hi = cv2.inpaint(base_hi, sp_hole_hi, 5 * S, cv2.INPAINT_TELEA).astype(np.float32)
        excl_hi = (up(space_excl, cv2.INTER_NEAREST) > 0).astype(np.uint8)
        star_hi, ph_hi, fr_hi, _ = M.star_layer(base_hi, excl_hi)
        ph_lo, fr_lo = up(s_phase, cv2.INTER_NEAREST), up(s_freq, cv2.INTER_NEAREST)
        have = fr_lo > 0
        ph_hi = np.where(have, ph_lo, ph_hi)
        fr_hi = np.where(have, fr_lo, fr_hi)
        space_hi = up(space)
        neb_hi = cv2.GaussianBlur(base_hi.astype(np.float32), (0, 0), C.NEBULA_BLUR / 3)
        yy, xx = np.mgrid[0:H * S, 0:W * S].astype(np.float32)
        neb_phase_hi = 2 * np.pi * (0.7 * xx / (W * S) + 0.3 * yy / (H * S))
        galaxy = Galaxy(base_hi)
        sp_masks_hi = {k: (up(a), (up(h, cv2.INTER_NEAREST) > 0).astype(np.uint8))
                       for k, (a, h) in sp_masks.items()}
        sprites = Sprites(base_hi, sp_masks_hi)
        hair = Hair(up(hair_w))

        n = C.N_FRAMES
        for t in range(n):
            ph = 2 * np.pi * t / n
            f = plate_hi.copy()
            tw = C.STAR_TWINKLE_AMP * np.sin(fr_hi * ph + ph_hi)
            f += star_hi * tw[..., None]
            f += neb_hi * (C.NEBULA_GLOW_AMP * np.sin(ph + neb_phase_hi) * space_hi)[..., None]
            met = meteor_layer(t, f.shape)
            if met is not None:
                f += met * space_hi[..., None]
            g, ga = galaxy.frame(t, n)
            f = f * (1 - ga) + g * ga
            f = sprites.composite(f, t, n)
            f = hair.warp(f, t, n)
            f = cv2.resize(np.clip(f, 0, None), (W, H), interpolation=cv2.INTER_AREA)
            add_star_sparkles(f, sparkles, ph)
            frame_out(f, t, ph)
    finally:
        _scale_config(1 / S)

    np.save(out_dir / "debug" / "lock_mask.npy", protect)
    np.save(out_dir / "debug" / "eye_mask.npy", blink.interior)
    print(f"wrote {C.N_FRAMES} frames to {out_dir} (Supersampling {S}x)")


def _scale_config(k):
    C.WIDTH, C.HEIGHT = int(round(C.WIDTH * k)), int(round(C.HEIGHT * k))
    C.GALAXY_CENTER = tuple(v * k for v in C.GALAXY_CENTER)
    C.GALAXY_AXES = tuple(v * k for v in C.GALAXY_AXES)
    C.HAIR_SWAY_PX *= k
    C.HAIR_LIFT_PX *= k
    C.HAIR_WAVE_PER_PX /= k
    C.METEOR_START = tuple(v * k for v in C.METEOR_START)
    C.METEOR_END = tuple(v * k for v in C.METEOR_END)
    C.METEOR_TAIL_PX *= k
    C.METEOR_WIDTH *= k
    C.NEBULA_BLUR *= k
    C.STAR_TOPHAT_K = int(round((C.STAR_TOPHAT_K - 1) * k)) + 1
    for sp in C.SPRITES.values():
        sp["bbox"] = tuple(int(round(v * k)) for v in sp["bbox"])
        sp["amp"] = tuple(v * k for v in sp["amp"])


def _debug_overlay(base, lock, girl, hair_w, gal_a, sp_union, star, path):
    o = base.astype(np.float32) * 0.45
    o[lock.astype(bool)] = o[lock.astype(bool)] * 0.4 + np.array([0, 0, 255]) * 0.6
    o[girl.astype(bool)] = o[girl.astype(bool)] * 0.4 + np.array([255, 0, 255]) * 0.6
    o += hair_w[..., None] * np.array([0, 255, 0]) * 0.7
    o += (gal_a[..., None] * np.array([255, 180, 0]) * 0.35)
    edges = cv2.Canny(sp_union * 255, 50, 150) > 0
    o[edges] = (0, 255, 255)
    o += star * 1.5
    cv2.imwrite(str(path), np.clip(o, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(C.SRC_IMAGE))
    ap.add_argument("--out", default=str(C.OUT_DIR))
    a = ap.parse_args()
    build(a.src, a.out)
