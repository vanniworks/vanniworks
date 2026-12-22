#!/bin/bash
# frames -> an animated AVIF, and a lighter WebP for browsers without it.  studio/encode.sh <frames> <art/name> <crf> <webp quality>
set -e
ffmpeg -v error -y -framerate 30 -i "$1/%03d.png" -c:v libsvtav1 -crf "$3" -preset 4 -svtav1-params fast-decode=1 -pix_fmt yuv420p -g 300 -loop 0 -f avif "$2.avif" </dev/null
img2webp -loop 0 -lossy -q "$4" -m 3 -d 67 $(ls "$1"/*.png | awk 'NR%2==1') -o "$2.webp" >/dev/null
