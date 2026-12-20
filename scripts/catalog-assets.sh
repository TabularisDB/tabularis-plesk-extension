#!/usr/bin/env bash
# Export the existing, unmodified lab captures into Plesk's fixed PNG canvases.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p _meta/screenshots
number=0
for capture in plesk-database-action plesk-extension postgresql-editor; do
    number=$((number+1))
    magick "assets/screenshots/$capture.png" -resize 1024x768 -background '#f4f6fa' \
        -gravity center -extent 1024x768 -strip "_meta/screenshots/$number.png"
done
