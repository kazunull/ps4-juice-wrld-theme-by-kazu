#!/usr/bin/env python3
"""
Baut aus einem Image0-Ordner eine Theme-PKG (orbis-pub-cmd 3.87), wie im
PS4DynamicThemeSample beschrieben, aber reproduzierbar per Kommandozeile.

    python tools/build_pkg.py --image0 Image0 --cid UP9000-CUSA00000_00-KAZUJUICETHEME01 \
        --title "Juice Wrld Theme by Kazu" --provider Kazu --out out/build_A [--no-bgm] [--sample-dds-header]

* kopiert Image0 in einen Staging-Ordner (das Original bleibt unverändert)
* setzt CONTENT_ID / TITLE_ID / TITLE in param.sfo (Layout bleibt gleich)
* --no-bgm: entfernt sound/bgm_home.at9 und setzt <homebgm-enable>False
* --sample-dds-header: ersetzt den 128-Byte-DDS-Header jedes Frames durch den
  Header aus dem funktionierenden Sample (gleiches Format: 1280x720 DXT1, ohne Mipmaps)
* schreibt eine pkg_ps4_theme-.gp4 und ruft orbis-pub-cmd img_create auf
"""
import argparse
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools" / "PS4-Fake-PKG-Tools-3.87" / "PS4-Fake-PKG-Tools-3.87-main"
SAMPLE = ROOT / "tools" / "PS4DynamicThemeSample" / "PS4DynamicThemeSample-main"
CID_RE = re.compile(r"^[A-Z]{2}\d{4}-([A-Z]{4}\d{5})_00-[A-Z0-9]{16}$")


def sfo_set(path, values):
    b = bytearray(path.read_bytes())
    magic, ver, kt, dt, n = struct.unpack("<4sIIII", b[:20])
    assert magic == b"\0PSF", "keine param.sfo"
    seen = set()
    for i in range(n):
        o = 20 + i * 16
        ko, fmt, ln, mx, do = struct.unpack("<HHIII", b[o:o + 16])
        key = b[kt + ko:b.index(b"\0", kt + ko)].decode()
        if key in values:
            raw = values[key].encode("utf-8") + b"\0"
            if len(raw) > mx:
                sys.exit(f"{key}: Wert zu lang ({len(raw)} > {mx})")
            b[dt + do:dt + do + mx] = raw + b"\0" * (mx - len(raw))
            struct.pack_into("<I", b, o + 4, len(raw))
            seen.add(key)
    missing = set(values) - seen
    if missing:
        sys.exit(f"param.sfo: Schlüssel fehlen: {missing}")
    path.write_bytes(bytes(b))


def write_gp4(stage, cid, gp4):
    files = sorted(p for p in stage.rglob("*") if p.is_file())
    dirs = sorted({p.parent.relative_to(stage) for p in files} - {Path(".")})

    def tree(parent, indent):
        out = []
        kids = sorted(d for d in dirs if d.parent == parent)
        for d in kids:
            sub = tree(d, indent + 2)
            pad = " " * indent
            if sub:
                out.append(f'{pad}<dir targ_name="{d.name}">')
                out += sub
                out.append(f"{pad}</dir>")
            else:
                out.append(f'{pad}<dir targ_name="{d.name}"/>')
        return out

    lines = [
        '<?xml version="1.0" encoding="utf-8" standalone="yes"?>',
        '<psproject fmt="gp4" version="1000">',
        "  <volume>",
        "    <volume_type>pkg_ps4_theme</volume_type>",
        "    <volume_id></volume_id>",
        "    <volume_ts>2026-12-10 12:00:00</volume_ts>",
        f'    <package content_id="{cid}" passcode="00000000000000000000000000000000"/>',
        "  </volume>",
        '  <files img_no="0">',
    ]
    for f in files:
        rel = f.relative_to(stage).as_posix()
        lines.append(f'    <file targ_path="{rel}" orig_path="{f}"/>')
    lines += ["  </files>", "  <rootdir>"] + tree(Path("."), 4) + ["  </rootdir>", "</psproject>", ""]
    gp4.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image0", required=True)
    ap.add_argument("--cid", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--provider", help="Theme-Anbieter (in den Theme-Infos sichtbar)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-bgm", action="store_true")
    ap.add_argument("--sample-dds-header", action="store_true")
    a = ap.parse_args()

    m = CID_RE.match(a.cid)
    if not m:
        sys.exit("Content-ID-Format: XX0000-ABCD12345_00-XXXXXXXXXXXXXXXX (16 Zeichen am Ende)")
    out = Path(a.out).resolve()
    stage = out / "Image0"
    if stage.exists():
        shutil.rmtree(stage)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.pkg"):
        old.unlink()
    shutil.copytree(Path(a.image0), stage, ignore=shutil.ignore_patterns("README.md", "*.txt"))

    values = {"CONTENT_ID": a.cid, "TITLE_ID": m.group(1), "TITLE": a.title, "TITLE_00": a.title}
    if a.provider:
        values.update(PROVIDER=a.provider, PROVIDER_00=a.provider)
    sfo_set(stage / "sce_sys" / "param.sfo", values)

    theme = stage / "theme.xml"
    if a.no_bgm:
        (stage / "sound" / "bgm_home.at9").unlink(missing_ok=True)
        t = theme.read_text(encoding="utf-8")
        t = re.sub(r"<homebgm-enable>\w+</homebgm-enable>", "<homebgm-enable>False</homebgm-enable>", t)
        theme.write_text(t, encoding="utf-8")

    if a.sample_dds_header:
        hdr = (SAMPLE / "scene" / "background.raf" / "00.dds").read_bytes()[:128]
        for d in sorted((stage / "scene" / "background.raf").glob("*.dds")):
            b = d.read_bytes()
            if b[:4] != b"DDS " or b[12:20] != hdr[12:20] or b[84:88] != hdr[84:88]:
                sys.exit(f"{d.name}: anderes Format/Größe als das Sample, Header nicht ersetzbar")
            d.write_bytes(hdr + b[128:])

    gp4 = out / f"{a.cid}.gp4"
    write_gp4(stage, a.cid, gp4)
    cmd = [str(TOOLS / "orbis-pub-cmd.exe"), "img_create", "--oformat", "pkg", str(gp4), str(out)]
    print(" ".join(cmd))
    r = subprocess.run(cmd, cwd=TOOLS)
    pkgs = sorted(out.glob(f"{a.cid}-*.pkg"))
    if r.returncode or not pkgs:
        sys.exit(f"orbis-pub-cmd fehlgeschlagen (Code {r.returncode}); Inhalt von {out}: {[p.name for p in out.iterdir()]}")
    pkg = pkgs[-1]
    print("OK:", pkg, pkg.stat().st_size, "Bytes")


if __name__ == "__main__":
    main()
