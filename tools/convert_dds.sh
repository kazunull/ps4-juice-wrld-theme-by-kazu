#!/usr/bin/env bash
# Convert frames 00..33 to DXT1 (BC1) DDS with NO mipmaps for
# scene/background.raf/.  Each file = 128 B header + 460,800 B = 460,928 B;
# 34 files = 15,671,552 B (< 16 MiB).
#
#   tools/convert_dds.sh [out_dir] [imagemagick|nvcompress|texconv]
#
# Source = lossless PNG masters (out/frames_png) to avoid a second lossy step;
# falls back to out/frames_jpg/NN.jpg if PNGs are missing.
set -euo pipefail
OUT="${1:-$(dirname "$0")/../out}"
TOOL="${2:-imagemagick}"
mkdir -p "$OUT/dds"

for i in $(seq -w 0 33); do
  src="$OUT/frames_png/$i.png"; [ -f "$src" ] || src="$OUT/frames_jpg/$i.jpg"
  dst="$OUT/dds/$i.dds"
  case "$TOOL" in
    imagemagick)
      # opaque image -> DXT1 (dxt1a and dxt1 are identical when there is no alpha)
      convert "$src" -alpha off \
        -define dds:compression=dxt1 -define dds:mipmaps=0 -define dds:cluster-fit=true \
        "DDS:$dst" ;;
    nvcompress)
      # NVIDIA Texture Tools: -bc1a = DXT1 with 1-bit alpha ("dxt1a")
      nvcompress -bc1a -nomips -production "$src" "$dst" >/dev/null ;;
    texconv)
      # DirectXTex (Windows): BC1_UNORM, single mip level
      texconv -f BC1_UNORM -m 1 -y -o "$OUT/dds" "$src" >/dev/null ;;
    *) echo "unknown tool $TOOL"; exit 1 ;;
  esac
done

ls -l "$OUT/dds" | tail -n +2 | awk '{s+=$5} END {printf "%d files, %d bytes (%.2f MiB)\n", NR, s, s/1048576}'
