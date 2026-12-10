#!/usr/bin/env python3
"""
Image0-Ordner für orbis-pub-gen zusammenstellen und prüfen.

    python3 tools/assemble_image0.py --image0 Image0 [--template <Image0 eines funktionierenden Themes>]
                                     [--wait 0.083333] [--dds out/dds]

* kopiert 00.dds–33.dds BIT-GENAU nach Image0/scene/background.raf/ (SHA-256-Vergleich,
  keine Neukodierung, keine Skalierung)
* übernimmt aus --template alle Dateien, die in Image0 noch fehlen (theme.xml,
  index.xml, sce_sys/param.sfo …); vorhandene Dateien werden nie überschrieben
* setzt in scene/background.raf/index.xml alle 34 <case wait="..."> (über make_index_xml.py)
* prüft Pflichtdateien, PNG-Größen, Frame-Anzahl und das 16-MB-Limit
"""
import argparse
import hashlib
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

N = 34
LIMIT = 16 * 1024 * 1024
HERE = Path(__file__).resolve().parent

PNG_CHECKS = {                       # Pfad relativ zu Image0 -> (Breite, Höhe)
    "sce_sys/icon0.png": (512, 512),
    "texture/preview.png": (1920, 1080),
}
ICON_DIRS = {"texture/content_icon": (512, 512), "texture/function_icon": (128, 128)}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def png_size(p):
    b = Path(p).read_bytes()[:24]
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", b[16:24])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image0", required=True)
    ap.add_argument("--template")
    ap.add_argument("--dds", default=str(HERE.parent / "out" / "dds"))
    ap.add_argument("--wait", default="0.083333")
    a = ap.parse_args()

    img0 = Path(a.image0)
    raf = img0 / "scene" / "background.raf"
    for d in ("sce_sys", "scene/background.raf", "texture", "sound"):  # Struktur wie im Sample
        (img0 / d).mkdir(parents=True, exist_ok=True)

    # 1) Vorlage übernehmen (nur fehlende Dateien, Vorlagen-Frames ausgenommen)
    if a.template:
        t = Path(a.template)
        for f in t.rglob("*"):
            rel = f.relative_to(t)
            if (f.is_dir() or rel.as_posix().lower() == "readme.md" or
                    (rel.parent == Path("scene/background.raf") and f.suffix.lower() == ".dds")):
                continue
            dst = img0 / rel
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)

    # 2) Frames bit-genau kopieren
    errors, warns = [], []
    old = sorted(p.name for p in raf.glob("*.dds"))
    want = [f"{i:02d}.dds" for i in range(N)]
    extra = [n for n in old if n not in want]
    if extra:
        warns.append(f"fremde DDS in background.raf (bitte entfernen): {extra}")
    for name in want:
        src = Path(a.dds) / name
        if not src.exists():
            errors.append(f"fehlt: {src}")
            continue
        shutil.copyfile(src, raf / name)
        if sha(src) != sha(raf / name):
            errors.append(f"Kopie nicht identisch: {name}")
    total = sum((raf / n).stat().st_size for n in want if (raf / n).exists())

    # 3) index.xml
    idx = raf / "index.xml"
    if idx.exists():
        r = subprocess.run([sys.executable, str(HERE / "make_index_xml.py"), "--update", str(idx),
                            "--wait", a.wait], capture_output=True, text=True)
        (errors if r.returncode else []).append(r.stdout + r.stderr)
        bak = idx.with_suffix(".xml.bak")
        if bak.exists():
            bak.unlink()   # Backup nicht mit ins Paket packen
        print(r.stdout.strip())
    else:
        errors.append("scene/background.raf/index.xml fehlt (aus deiner Theme-Vorlage übernehmen, "
                      "dann Skript erneut starten)")

    # 4) Pflichtdateien & Bildgrößen
    for rel in ("theme.xml", "sce_sys/param.sfo"):
        if not (img0 / rel).exists():
            errors.append(f"fehlt: {rel}")
    for rel, size in PNG_CHECKS.items():
        p = img0 / rel
        if not p.exists():
            errors.append(f"fehlt: {rel} ({size[0]}x{size[1]} PNG)")
        elif png_size(p) != size:
            errors.append(f"{rel}: {png_size(p)} statt {size} (oder kein echtes PNG)")
    for rel, size in ICON_DIRS.items():
        d = img0 / rel
        pngs = sorted(d.glob("*.png")) if d.is_dir() else []
        if not pngs:
            errors.append(f"{rel}/ fehlt oder ist leer (PNG {size[0]}x{size[1]}, aus dem Sample übernehmen)")
        for p in pngs:
            expected = (152, 152) if rel == "texture/function_icon" and p.stem.endswith("_glow") else size
            if png_size(p) != expected:
                errors.append(f"{p.relative_to(img0)}: {png_size(p)} statt {expected}")
    for p in img0.rglob("*.dds"):
        if p.parent != raf:
            continue
        if p.read_bytes()[84:88] not in (b"DXT1",):
            warns.append(f"{p.name}: kein DXT1/dxt1a-Format")
    bgm_source = HERE.parent / "src" / "bgm_home.at9"
    bgm = img0 / "sound" / "bgm_home.at9"
    if bgm_source.exists():
        bgm.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(bgm_source, bgm)
        print(f"added theme music: {bgm_source.name}")
    theme_xml = img0 / "theme.xml"
    if bgm.exists() and theme_xml.exists():
        text = theme_xml.read_text(encoding="utf-8-sig")
        pattern = re.compile(r"(<\s*homebgm-enable\b[^>]*>)(.*?)(</\s*homebgm-enable\s*>)", re.IGNORECASE | re.DOTALL)
        if pattern.search(text):
            theme_xml.write_text(pattern.sub(r"\g<1>True\g<3>", text, count=1), encoding="utf-8")
            print("theme.xml: custom background music enabled")
        else:
            errors.append("sound/bgm_home.at9 exists, but theme.xml has no <homebgm-enable> tag to enable it")
    if not bgm.exists():
        warns.append("sound/bgm_home.at9 fehlt – mit <homebgm-enable>False</homebgm-enable> in theme.xml "
                     "wird die Standardmusik genutzt")
    for w in list(img0.rglob("*.wav")):
        warns.append(f"{w.relative_to(img0)}: WAV gehört nicht ins Paket (vorher mit at9tool/vag2conw "
                     "in .at9/.vag umwandeln, 48000 Hz)")
    top = sorted(p.name for p in img0.iterdir())
    allowed = {"sce_sys", "scene", "sound", "texture", "theme.xml"}
    if set(top) - allowed:
        errors.append(f"Image0 darf laut Anleitung nur {sorted(allowed)} enthalten, gefunden zusätzlich: "
                      f"{sorted(set(top) - allowed)}")
    junk = [p for p in img0.rglob("*") if p.name in (".DS_Store", "Thumbs.db") or p.suffix == ".bak"]
    if junk:
        warns.append(f"Systemmüll entfernen: {[str(p.relative_to(img0)) for p in junk]}")

    print(f"Frames: {sum((raf / n).exists() for n in want)}/{N}, DDS gesamt {total:,} B "
          f"({'OK' if total < LIMIT else 'ZU GROSS'} < 16 MiB)")
    for w in warns:
        print("HINWEIS:", w)
    for e in errors:
        if e.strip():
            print("FEHLER: ", e.strip())
    print("Image0 bereit." if not any(e.strip() for e in errors) else "Image0 noch nicht vollständig.")
    print("Danach: NEUE Content-ID in param.sfo UND im orbis-pub-gen-Projekt, dann orbis-pub-chk.")


if __name__ == "__main__":
    main()
