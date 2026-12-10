#!/usr/bin/env python3
"""
Erzeugt eigene PS4-Theme-Icons im Juice-WRLD-Look (lila Galaxie, Neon-Glow, "999").

    python tools/make_icons.py [--out Image0/texture]

content_icon/*.png   512x512, deckend   (Kacheln im Inhaltsbereich)
function_icon/*.png  128x128, transparent (Funktionsleiste oben)
function_icon/*_glow.png 152x152, transparent (Hervorhebung bei Fokus)

Benötigt ImageMagick 7 (magick) mit RSVG.
"""
import argparse
import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Farben aus dem Hintergrundbild
SPACE_0, SPACE_1, SPACE_2 = "#05010d", "#1a0633", "#3d0f6b"
PURPLE, PINK, CYAN = "#b44bff", "#ff4fd8", "#4fe3ff"

# Glyphen im 100x100-Raster, weiße Linien (stroke) bzw. Flächen (class="f")
G = {
    "browser": """<circle cx="50" cy="50" r="32"/><ellipse cx="50" cy="50" rx="14" ry="32"/>
        <path d="M18 50H82M23 34H77M23 66H77"/>""",
    "disc": """<circle cx="50" cy="50" r="33"/><circle cx="50" cy="50" r="8"/>
        <path d="M50 27A23 23 0 0 1 73 50" stroke-width="4"/>""",
    "discoverlay": """<circle cx="50" cy="50" r="33"/><circle cx="50" cy="50" r="8"/>
        <path class="f" d="M64 60L64 84L84 72Z"/>""",
    "folder": """<path d="M16 30Q16 24 22 24H40L47 32H78Q84 32 84 38V72Q84 78 78 78H22Q16 78 16 72Z"/>
        <path d="M16 42H84"/>""",
    "gallery": """<rect x="16" y="22" width="68" height="56" rx="6"/>
        <path d="M18 70L38 48L52 62L62 52L82 72"/><circle cx="66" cy="36" r="6"/>""",
    "library": """<rect x="18" y="18" width="27" height="27" rx="5"/><rect x="55" y="18" width="27" height="27" rx="5"/>
        <rect x="18" y="55" width="27" height="27" rx="5"/>
        <path d="M58 56H80L69 69L80 82H58L69 69Z"/>""",  # unten rechts: Sanduhr
    "livefromps": """<circle class="f" cx="50" cy="50" r="7"/>
        <path d="M34 34A22 22 0 0 0 34 66M66 34A22 22 0 0 1 66 66M22 22A39 39 0 0 0 22 78M78 22A39 39 0 0 1 78 78"/>""",
    "shareplay": """<path d="M20 42Q20 32 30 32H70Q80 32 80 42L84 64Q86 76 74 74L64 62H36L26 74Q14 76 16 64Z"/>
        <path d="M32 44V54M27 49H37"/><circle class="f" cx="66" cy="45" r="3.5"/><circle class="f" cx="66" cy="54" r="3.5"/>""",
    "tvvideo": """<rect x="14" y="22" width="72" height="48" rx="6"/><path d="M38 82H62M50 70V82"/>
        <path class="f" d="M43 35L43 57L62 46Z"/>""",
    "usbmusic": """<path d="M40 70V26L74 18V62"/><ellipse cx="31" cy="70" rx="10" ry="8"/>
        <ellipse cx="65" cy="62" rx="10" ry="8"/><path d="M40 36L74 28"/>""",
    # Funktionsleiste
    "community": """<circle cx="50" cy="34" r="10"/><path d="M32 72Q32 52 50 52Q68 52 68 72"/>
        <circle cx="24" cy="42" r="7"/><path d="M10 72Q10 58 24 58"/><circle cx="76" cy="42" r="7"/><path d="M90 72Q90 58 76 58"/>""",
    "event": """<rect x="18" y="24" width="64" height="58" rx="6"/><path d="M18 40H82M34 16V30M66 16V30"/>
        <path class="f" d="M50 50L54 60L64 60L56 66L59 76L50 70L41 76L44 66L36 60L46 60Z"/>""",
    "friend": """<circle cx="40" cy="36" r="12"/><path d="M18 80Q18 56 40 56Q62 56 62 80"/>
        <circle cx="68" cy="40" r="9"/><path d="M66 58Q84 58 84 78"/>""",
    "message": """<path d="M18 30Q18 22 26 22H74Q82 22 82 30V60Q82 68 74 68H44L28 82V68H26Q18 68 18 60Z"/>
        <path d="M32 38H68M32 52H58"/>""",
    "notification": """<path d="M28 70V48Q28 26 50 26Q72 26 72 48V70L80 76H20Z"/><path d="M50 18V26M42 82Q50 90 58 82"/>""",
    "party": """<path d="M22 62V50Q22 22 50 22Q78 22 78 50V62"/><rect x="16" y="56" width="14" height="24" rx="5"/>
        <rect x="70" y="56" width="14" height="24" rx="5"/><path d="M77 80Q77 88 60 88"/>""",
    "power": """<path d="M50 16V48"/><path d="M33 28A28 28 0 1 0 67 28"/>""",
    "setting": None,  # wird unten generiert (Zahnrad)
    "trophy": """<path d="M32 20H68V40Q68 60 50 60Q32 60 32 40Z"/><path d="M32 28H20Q20 46 34 48M68 28H80Q80 46 66 48"/>
        <path d="M50 60V72M36 82H64L60 72H40Z"/>""",
}


def gear():
    pts = []
    for i in range(16):
        a = math.pi * 2 * i / 16
        r = 34 if i % 2 == 0 else 26
        for da in (-0.13, 0.13):
            pts.append(f"{50 + r * math.cos(a + da):.1f} {50 + r * math.sin(a + da):.1f}")
    return f'<path d="M{"L".join(pts)}Z"/><circle cx="50" cy="50" r="11"/>'


G["setting"] = gear()

CONTENT = ["browser", "disc", "discoverlay", "folder", "gallery", "library",
           "livefromps", "shareplay", "tvvideo", "usbmusic"]
FUNCTION = ["community", "event", "friend", "message", "notification",
            "party", "power", "setting", "trophy"]


def glyph_group(name, sw):
    return (f'<g fill="none" stroke="#fff" stroke-width="{sw}" stroke-linecap="round" '
            f'stroke-linejoin="round">{G[name]}</g>').replace('class="f"', 'fill="#fff" stroke="none"')


def stars(rng, n, w, h):
    out = []
    for _ in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.choice([0.8, 1, 1.2, 1.6, 2.2])
        c = rng.choice(["#ffffff", "#e8d8ff", "#cfe9ff", "#ffd6f5"])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{c}" opacity="{rng.uniform(.35, 1):.2f}"/>')
    # ein paar Vierstrahl-Funkeln
    for _ in range(4):
        x, y, s = rng.uniform(40, w - 40), rng.uniform(40, h - 40), rng.uniform(7, 13)
        out.append(f'<path d="M{x} {y - s}L{x + s / 5} {y - s / 5}L{x + s} {y}L{x + s / 5} {y + s / 5}L{x} {y + s}'
                   f'L{x - s / 5} {y + s / 5}L{x - s} {y}L{x - s / 5} {y - s / 5}Z" fill="#fff" opacity=".85"/>')
    return "".join(out)


def content_svg(name, seed):
    rng = random.Random(seed)
    accent = [PURPLE, PINK, CYAN][seed % 3]
    cx, cy = rng.uniform(150, 360), rng.uniform(150, 360)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
<defs>
 <radialGradient id="bg" cx="{cx / 512:.2f}" cy="{cy / 512:.2f}" r="0.85">
  <stop offset="0" stop-color="{SPACE_2}"/><stop offset=".55" stop-color="{SPACE_1}"/><stop offset="1" stop-color="{SPACE_0}"/></radialGradient>
 <radialGradient id="neb" cx=".5" cy=".5" r=".5">
  <stop offset="0" stop-color="{accent}" stop-opacity=".55"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
 <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{CYAN}"/><stop offset=".5" stop-color="{PURPLE}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
 <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="9"/></filter>
 <filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="22"/></filter>
</defs>
<rect width="512" height="512" fill="url(#bg)"/>
<ellipse cx="{rng.uniform(100, 412):.0f}" cy="{rng.uniform(100, 412):.0f}" rx="230" ry="140" fill="url(#neb)"
  transform="rotate({rng.uniform(-40, 40):.0f} 256 256)"/>
{stars(rng, 90, 512, 512)}
<circle cx="256" cy="246" r="150" fill="none" stroke="url(#ring)" stroke-width="10" filter="url(#soft)" opacity=".9"/>
<circle cx="256" cy="246" r="150" fill="none" stroke="url(#ring)" stroke-width="4" opacity=".95"/>
<g transform="translate(256 246) scale(2.5) translate(-50 -50)">
 <g filter="url(#glow)" opacity=".95">{glyph_group(name, 7).replace('#fff', PURPLE)}</g>
 {glyph_group(name, 5)}
</g>
<text x="488" y="490" text-anchor="end" font-family="Arial Black, Arial, sans-serif" font-weight="900"
  font-size="44" fill="{PINK}" filter="url(#glow)">999</text>
<text x="488" y="490" text-anchor="end" font-family="Arial Black, Arial, sans-serif" font-weight="900"
  font-size="44" fill="#fff">999</text>
</svg>"""


def function_svg(name):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3.5"/></filter></defs>
<g transform="translate(64 64) scale(1.05) translate(-50 -50)">
 <g filter="url(#glow)">{glyph_group(name, 9).replace('#fff', PURPLE)}</g>
 {glyph_group(name, 6)}
</g></svg>"""


def glow_svg():
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="152" height="152" viewBox="0 0 152 152">
<defs><radialGradient id="h" cx=".5" cy=".5" r=".5">
 <stop offset="0" stop-color="{PINK}" stop-opacity=".9"/><stop offset=".45" stop-color="{PURPLE}" stop-opacity=".7"/>
 <stop offset="1" stop-color="{PURPLE}" stop-opacity="0"/></radialGradient></defs>
<circle cx="76" cy="76" r="76" fill="url(#h)"/></svg>"""


def render(svg, dst, opaque):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg)
    cmd = ["magick", "-background", "none", f.name]
    cmd += ["-alpha", "off"] if opaque else []
    cmd += ["-define", "png:color-type=6", "-depth", "8", f"PNG32:{dst}"]
    subprocess.run(cmd, check=True)
    Path(f.name).unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "Image0" / "texture"))
    a = ap.parse_args()
    out = Path(a.out)
    (out / "content_icon").mkdir(parents=True, exist_ok=True)
    (out / "function_icon").mkdir(parents=True, exist_ok=True)

    backup = ROOT / "out" / "icons_backup"
    if not backup.exists():
        for sub in ("content_icon", "function_icon"):
            if (out / sub).exists():
                shutil.copytree(out / sub, backup / sub)
        print("Alte Icons gesichert in", backup)

    for i, n in enumerate(CONTENT):
        render(content_svg(n, i + 3), out / "content_icon" / f"{n}.png", True)
    for n in FUNCTION:
        render(function_svg(n), out / "function_icon" / f"{n}.png", False)
        render(glow_svg(), out / "function_icon" / f"{n}_glow.png", False)
    print("Fertig:", out)


if __name__ == "__main__":
    main()
