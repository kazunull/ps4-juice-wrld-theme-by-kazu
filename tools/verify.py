#!/usr/bin/env python3
"""
Sanity checks for the rendered loop.

    python3 tools/verify.py [--out out]

Checks
  * exactly 34 frames, named 00..33, all 1280x720
  * locked face/girl pixels: max difference vs frame 00 (PNG masters -> must be 0)
  * loop seam: |33 -> 00| difference compared to the average step between frames
  * DDS sizes (if out/dds exists): every file 460,928 bytes, total < 16 MB
  * writes out/debug/motion_heatmap.png (where anything moves over the loop)
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

LIMIT_BYTES = 16 * 1024 * 1024
DXT1_EXPECTED = 128 + (C.WIDTH * C.HEIGHT) // 2   # header + BC1 blocks, no mipmaps


def main(out):
    out = Path(out)
    ok = True
    png = sorted((out / "frames_png").glob("*.png"))
    names = [p.stem for p in png]
    want = [f"{i:02d}" for i in range(C.N_FRAMES)]
    if names != want:
        print(f"FAIL frame names: {names}")
        return 1
    frames = [cv2.imread(str(p)).astype(np.int16) for p in png]
    for p, f in zip(png, frames):
        if f.shape[:2] != (C.HEIGHT, C.WIDTH):
            print(f"FAIL {p.name} size {f.shape}")
            ok = False
    print(f"OK   {len(frames)} frames 00..{C.N_FRAMES - 1:02d} @ {C.WIDTH}x{C.HEIGHT}")

    lock = np.load(out / "debug" / "lock_mask.npy")
    eye_p = out / "debug" / "eye_mask.npy"
    eye = np.load(eye_p) if eye_p.exists() else np.zeros_like(lock)
    keep = lock & ~eye
    worst = max(int(np.abs(f[keep] - frames[0][keep]).max()) for f in frames)
    print(f"{'OK  ' if worst == 0 else 'FAIL'} locked face/girl pixels (outside eye) max change across loop: "
          f"{worst} ({keep.sum()} px locked)")
    ok &= worst == 0
    if eye.any():
        moving = [i for i, f in enumerate(frames) if np.abs(f[eye] - frames[0][eye]).max() > 0]
        want_b = sorted(t for t, c in C.BLINK_CLOSURE.items() if c > 0)
        b_ok = moving == want_b and eye.sum() < 0.1 * lock.sum()
        print(f"{'OK  ' if b_ok else 'FAIL'} blink confined to eye interior ({eye.sum()} px), "
              f"changes only on frames {moving} (expected {want_b})")
        ok &= b_ok

    steps = [np.abs(frames[(i + 1) % len(frames)] - frames[i]).mean() for i in range(len(frames))]
    seam = steps[-1]
    avg = float(np.mean(steps[:-1]))
    seam_ok = seam <= 1.5 * max(steps[:-1])
    print(f"{'OK  ' if seam_ok else 'FAIL'} loop seam 33->00 mean diff {seam:.3f} "
          f"vs normal steps avg {avg:.3f} / max {max(steps[:-1]):.3f}")
    ok &= seam_ok

    # where does motion happen?
    stack = np.stack(frames).astype(np.float32)
    rng = (stack.max(0) - stack.min(0)).max(-1)
    heat = cv2.applyColorMap(np.clip(rng * 3, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    cv2.imwrite(str(out / "debug" / "motion_heatmap.png"), heat)
    print("     wrote debug/motion_heatmap.png (black = static)")

    dds = sorted((out / "dds").glob("*.dds")) if (out / "dds").exists() else []
    if dds:
        sizes = [p.stat().st_size for p in dds]
        total = sum(sizes)
        bad = [p.name for p, s in zip(dds, sizes) if s != DXT1_EXPECTED]
        print(f"{'OK  ' if not bad and len(dds) == C.N_FRAMES else 'WARN'} {len(dds)} dds files, "
              f"each {DXT1_EXPECTED:,} B expected" + (f" (mismatch: {bad})" if bad else ""))
        print(f"{'OK  ' if total < LIMIT_BYTES else 'FAIL'} total DDS size {total:,} B "
              f"({total / 1048576:.2f} MiB) < 16 MiB")
        ok &= total < LIMIT_BYTES
    else:
        est = C.N_FRAMES * DXT1_EXPECTED
        print(f"INFO no dds yet; DXT1 estimate {C.N_FRAMES} x {DXT1_EXPECTED:,} = {est:,} B "
              f"({est / 1048576:.2f} MiB)")
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(C.OUT_DIR))
    sys.exit(main(ap.parse_args().out))
