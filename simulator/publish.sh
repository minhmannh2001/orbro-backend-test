#!/usr/bin/env bash
# Publishes CAMERA_COUNT looping RTSP streams. Camera i uses file (i-1) mod n of the videos sorted by name.
set -euo pipefail

VIDEO_DIR=${VIDEO_DIR:-/videos}
CAMERA_COUNT=${CAMERA_COUNT:-4}
RTSP_BASE=${RTSP_BASE:-rtsp://mediamtx:8554}

die() { echo "publisher: $*" >&2; exit 1; }

if [ -n "${VIDEO_FILES:-}" ]; then  # comma-separated file names inside VIDEO_DIR
  IFS=, read -ra files <<< "$VIDEO_FILES"
  for f in "${files[@]}"; do
    [ -f "$VIDEO_DIR/$f" ] || die "VIDEO_FILES lists $f but $VIDEO_DIR/$f does not exist (host: data/b1_streaming/$f)."
  done
else
  mapfile -t files < <(cd "$VIDEO_DIR" && ls -1 -- *.mp4 2>/dev/null | LC_ALL=C sort)
fi
[ ${#files[@]} -gt 0 ] || die "no .mp4 files in $VIDEO_DIR. Unzip Video_BE.zip so the videos are in data/b1_streaming/ on the host."

STATE_DIR=${STATE_DIR:-/run/cams}  # camctl talks to the loops through files here
mkdir -p "$STATE_DIR"

publish() {  # $1 = path name, $2 = file. Restarts ffmpeg if it exits, idles while "$1.stopped" exists.
  while true; do
    if [ -e "$STATE_DIR/$1.stopped" ]; then sleep 0.5; continue; fi
    ffmpeg -hide_banner -loglevel warning -re -stream_loop -1 -i "$VIDEO_DIR/$2" \
      -an -c copy -f rtsp -rtsp_transport tcp "$RTSP_BASE/$1" &
    echo $! > "$STATE_DIR/$1.pid"
    wait $! || true
    sleep 1
  done
}

for i in $(seq 1 "$CAMERA_COUNT"); do
  name=$(printf 'cam%02d' "$i")
  file=${files[$(( (i - 1) % ${#files[@]} ))]}
  echo "$name <- $file"
  publish "$name" "$file" &
done
wait
