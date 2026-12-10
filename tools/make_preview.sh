#!/usr/bin/env bash
# Render preview MP4s from the 34 frames, looped several times so the 33->00
# seam is easy to inspect.
#   tools/make_preview.sh [out_dir] [fps] [loops]
set -euo pipefail
OUT="${1:-$(dirname "$0")/../out}"
FPS="${2:-12}"       # ~ PS4 pacing guess; change freely, it does not affect the theme
LOOPS="${3:-6}"

ffmpeg -y -loglevel error -stream_loop $((LOOPS - 1)) -framerate "$FPS" \
  -i "$OUT/frames_png/%02d.png" \
  -c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -movflags +faststart \
  "$OUT/preview.mp4"

# 2x zoom on the boy's head + dreads, to judge head stability and hair sway
ffmpeg -y -loglevel error -stream_loop $((LOOPS - 1)) -framerate "$FPS" \
  -i "$OUT/frames_png/%02d.png" \
  -vf "crop=400:340:440:330,scale=800:680:flags=neighbor" \
  -c:v libx264 -preset slow -crf 12 -pix_fmt yuv420p -movflags +faststart \
  "$OUT/preview_head_zoom.mp4"

# galaxy close-up
ffmpeg -y -loglevel error -stream_loop $((LOOPS - 1)) -framerate "$FPS" \
  -i "$OUT/frames_png/%02d.png" \
  -vf "crop=480:240:800:480,scale=960:480:flags=lanczos" \
  -c:v libx264 -preset slow -crf 12 -pix_fmt yuv420p -movflags +faststart \
  "$OUT/preview_galaxy_zoom.mp4"

echo "wrote $OUT/preview.mp4, preview_head_zoom.mp4, preview_galaxy_zoom.mp4"
