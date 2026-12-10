#!/usr/bin/env bash
set -euo pipefail
OUT="${1:-$(dirname "$0")/../out}"
TOOL="${2:-imagemagick}"
mkdir -p "$OUT/dds"

for i in $(seq -w 0 33); do
  src="$OUT/frames_png/$i.png"; [ -f "$src" ] || src="$OUT/frames_jpg/$i.jpg"
  dst="$OUT/dds/$i.dds"
  case "$TOOL" in
    imagemagick)
      convert "$src" -alpha off \
        -define dds:compression=dxt1 -define dds:mipmaps=0 -define dds:cluster-fit=true \
        "DDS:$dst" ;;
    nvcompress)
      nvcompress -bc1a -nomips -production "$src" "$dst" >/dev/null ;;
    texconv)
      texconv -f BC1_UNORM -m 1 -y -o "$OUT/dds" "$src" >/dev/null ;;
    *) echo "unknown tool $TOOL"; exit 1 ;;
  esac
done

ls -l "$OUT/dds" | tail -n +2 | awk '{s+=$5} END {printf "%d files, %d bytes (%.2f MiB)\n", NR, s, s/1048576}'
