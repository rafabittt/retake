#!/bin/sh
# Makes a small demo project (fake test videos) in ./demo so you can try Retake without real footage.
#   scripts/make-demo.sh && bin/retake new "Demo" demo
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)/demo"
mkdir -p "$DIR/shorts"
mk() { # out, size, rate, hue shift (each version looks different), tone
  ffmpeg -nostdin -v error -y -f lavfi -i "testsrc=size=$2:rate=$3:duration=8" \
    -f lavfi -i "sine=frequency=$5:duration=8" -vf "hue=h=$4" \
    -c:v libx264 -pix_fmt yuv420p -preset veryfast -c:a aac -shortest -movflags +faststart "$1"
}
mk "$DIR/Launch film_v1.mp4" 1280x720 30 0 330
mk "$DIR/Launch film_v2.mp4" 1280x720 30 120 440
mk "$DIR/shorts/teaser_v1.mp4" 720x1280 30000/1001 0 550
mk "$DIR/shorts/teaser_v2.mp4" 720x1280 30000/1001 90 660
mk "$DIR/shorts/teaser_v3.mp4" 720x1280 30000/1001 200 770
echo "Demo videos in $DIR"
