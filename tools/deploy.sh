#!/bin/sh
# Copy the CircuitPython libs to the board and set an example as code.py.
#   tools/deploy.sh lean_angle      (hello, lean_angle, nav, slideshow, video, display_test)
# The board restarts the new code.py by itself.
set -e
cd "$(dirname "$0")/.."
DRIVE=${CIRCUITPY:-/Volumes/CIRCUITPY}
EX=${1:-hello}
[ -d "$DRIVE" ] || { echo "CIRCUITPY drive not found at $DRIVE"; exit 1; }
[ -f "circuitpython/examples/$EX.py" ] || { echo "no example circuitpython/examples/$EX.py"; exit 1; }
mkdir -p "$DRIVE/lib"
for f in circuitpython/lib/*.py; do cp -X "$f" "$DRIVE/lib/"; done
if ! cmp -s circuitpython/boot.py "$DRIVE/boot.py"; then
  cp -X circuitpython/boot.py "$DRIVE/boot.py"
  echo "boot.py changed: press RESET on the board (or unplug/replug) once for it to take effect"
fi
for f in circuitpython/assets/*; do [ -f "$f" ] && cp -X "$f" "$DRIVE/"; done
cp -X "circuitpython/examples/$EX.py" "$DRIVE/code.py"
sync
echo "deployed $EX -> $DRIVE/code.py"
