#!/usr/bin/env python3
"""
Set the <case wait="..."> timings for frames 00..33 in scene/background.raf/index.xml.

UPDATE an existing file from your theme template (recommended; keeps the
template's exact schema, only the wait values change):

    python3 tools/make_index_xml.py --update path/to/scene/background.raf/index.xml --wait 0.083333

The script refuses to write if the file does not contain exactly 34 <case ...>
entries, because every frame needs exactly one entry and vice versa.

Without --update it writes out/index_cases_snippet.xml: 34 <case> lines to
merge into your template. Copy the child-element format your template already
uses inside <case> (this script only knows the wait attribute).

Per-frame waits:  --waits 2,2,2,...  (34 comma-separated values)

REMINDER: after ANY change to index.xml (or any theme file), give the theme a
NEW Content-ID in BOTH param.sfo AND the orbis-pub-gen project (.gp4) package
settings before rebuilding the .pkg. Otherwise the PS4 keeps the old cached theme.
"""
import argparse
import re
import sys
from pathlib import Path

N = 34
CASE_RE = re.compile(r"<case\b[^>]*>", re.IGNORECASE)
WAIT_RE = re.compile(r'(\bwait\s*=\s*)(["\'])[^"\']*\2', re.IGNORECASE)


def waits_from_args(a):
    if a.waits:
        w = [x.strip() for x in a.waits.split(",") if x.strip()]
        if len(w) != N:
            sys.exit(f"--waits needs exactly {N} values, got {len(w)}")
        return w
    return [str(a.wait)] * N


def update(path, waits):
    text = Path(path).read_text(encoding="utf-8")
    cases = list(CASE_RE.finditer(text))
    if len(cases) != N:
        sys.exit(f"{path}: found {len(cases)} <case> entries, need exactly {N} (frames 00..33). "
                 "Add/remove entries so they match the frame count, then rerun.")
    out, last = [], 0
    for m, w in zip(cases, waits):
        tag = m.group(0)
        if WAIT_RE.search(tag):
            tag = WAIT_RE.sub(lambda mm: f'{mm.group(1)}{mm.group(2)}{w}{mm.group(2)}', tag, count=1)
        else:
            tag = re.sub(r"<case\b", f'<case wait="{w}"', tag, count=1, flags=re.IGNORECASE)
        out.append(text[last:m.start()])
        out.append(tag)
        last = m.end()
    out.append(text[last:])
    Path(path).with_suffix(".xml.bak").write_text(text, encoding="utf-8")
    Path(path).write_text("".join(out), encoding="utf-8")
    print(f"updated {N} <case> wait values in {path} (backup: index.xml.bak)")


def snippet(dst, waits):
    lines = [f'<!-- frames 00..{N - 1:02d}: {N} cases, must match the {N} DDS files. -->',
             '<!-- Keep the child element your template uses inside each case. -->']
    for i, w in enumerate(waits):
        lines.append(f'<case wait="{w}"><!-- {i:02d}.dds --></case>')
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    Path(dst).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {dst}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", help="existing scene/background.raf/index.xml to edit in place")
    ap.add_argument("--wait", default="0.083333", help="same wait for every frame in seconds (default 0.083333)")
    ap.add_argument("--waits", help=f"{N} comma-separated per-frame waits")
    ap.add_argument("--snippet", default=str(Path(__file__).resolve().parent.parent / "out" / "index_cases_snippet.xml"))
    a = ap.parse_args()
    w = waits_from_args(a)
    update(a.update, w) if a.update else snippet(a.snippet, w)
    print("NOTE: any index.xml edit needs a NEW Content-ID in param.sfo AND the orbis-pub-gen project.")
