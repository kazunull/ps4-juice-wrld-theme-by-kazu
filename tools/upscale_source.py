#!/usr/bin/env python3
"""
Hochskalierung des Ausgangsbilds (Real-ESRGAN, 4x) als Hybrid:

* Figur (Junge + Haare + Mädchen): Modell realesrgan-x4plus-anime -> saubere Comic-Konturen
* Weltraum (Sterne, Nebel, Galaxie, Planeten): Modell realesrgan-x4plus -> behält feine Sterne

    python tools/upscale_source.py [--src src/input.jpg] [--out src/input_x4.png]

Das Ergebnis liest render_frames.py über config.SRC_IMAGE.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import masks as M   # noqa: E402

EXE = C.ROOT / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"

# Figur-Bereich in Ausgabe-Koordinaten (1280x720), aus HAIR_BBOX / GIRL_POLY / Gesicht abgeleitet
CHARACTER_POLY = [(470, 360), (560, 330), (700, 300), (770, 330), (820, 420), (820, 560),
                  (780, 720), (500, 720), (470, 600)]
GROW_PX = 6       # Figurmaske um so viele Ausgabe-Pixel erweitern
FEATHER_PX = 3    # weicher Übergang (Ausgabe-Pixel)
STAR_K = 17       # Tophat-Kernel (Quellpixel x4) für Sterne
STAR_RESTORE = 0.85


def esrgan(src, dst, model):
    subprocess.run([str(EXE), "-i", str(src), "-o", str(dst), "-n", model, "-f", "png"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    img = cv2.imread(str(dst), cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"Real-ESRGAN ({model}) hat kein Bild erzeugt")
    return img.astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(C.ROOT / "src" / "input.jpg"))
    ap.add_argument("--out", default=str(C.SRC_IMAGE))
    a = ap.parse_args()
    out = Path(a.out)
    tmp_anime = out.with_name(out.stem + "_anime.png")
    tmp_gen = out.with_name(out.stem + "_general.png")

    anime = esrgan(a.src, tmp_anime, "realesrgan-x4plus-anime")
    general = esrgan(a.src, tmp_gen, "realesrgan-x4plus")
    H, W = general.shape[:2]
    sx, sy = W / C.WIDTH, H / C.HEIGHT

    # exakte Figurform (Gesicht/Hals/Shirt + Mädchen + Dreads) aus masks.py, auf 1280x720 bestimmt
    small = cv2.resize(np.clip(general, 0, 255).astype(np.uint8), (C.WIDTH, C.HEIGHT), interpolation=cv2.INTER_AREA)
    lock, girl = M.lock_mask(small)
    hair = M.hair_weight(small, lock, girl) > 0
    fig = ((lock > 0) | (girl > 0) | hair).astype(np.uint8)
    # Haaransatz/Umriss großzügig mitnehmen, aber nur innerhalb des Figur-Polygons
    poly_m = np.zeros((C.HEIGHT, C.WIDTH), np.uint8)
    cv2.fillPoly(poly_m, [np.array(CHARACTER_POLY, np.int32)], 1)
    fig = cv2.dilate(fig, np.ones((2 * GROW_PX + 1, 2 * GROW_PX + 1), np.uint8)) & poly_m
    mask = cv2.resize(fig.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
    mask = cv2.GaussianBlur(mask, (0, 0), FEATHER_PX * sx)[..., None]

    hybrid = anime * mask + general * (1 - mask)

    # Sterne, die beim Hochskalieren gedimmt/entfernt wurden, aus dem Original zurückholen (nur im Weltraum)
    lanczos = cv2.resize(cv2.imread(str(a.src)), (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (STAR_K, STAR_K))
    th_l = cv2.morphologyEx(lanczos, cv2.MORPH_TOPHAT, k)
    th_h = cv2.morphologyEx(hybrid, cv2.MORPH_TOPHAT, k)
    hybrid += np.clip(th_l - th_h, 0, None) * STAR_RESTORE * (1 - mask)
    cv2.imwrite(str(out), np.clip(hybrid + 0.5, 0, 255).astype(np.uint8))
    print(f"OK: {out} ({W}x{H})  Figur=anime, Weltraum=x4plus")


if __name__ == "__main__":
    main()
