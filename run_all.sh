#!/usr/bin/env bash
# Full pipeline: frames -> DDS -> index.xml snippet -> previews -> checks
set -euo pipefail
cd "$(dirname "$0")"
python3 tools/render_frames.py
tools/convert_dds.sh out imagemagick
python3 tools/make_index_xml.py --wait 0.083333
tools/make_preview.sh out 12 6
python3 tools/verify.py
