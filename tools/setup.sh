#!/bin/sh
# Rebuild the asset tools' Python environments outside the repository: sh tools/setup.sh DIR   (about 2.5 GB, 3 minutes, Python 3.13)
#   DIR/bl/bin/python tools/props_home.py | props_city.py | characters.py     with MPFB_DATA=DIR/anny/anny/data/mpfb2
#   DIR/au/bin/python tools/audio_fx.py | audio_music.py | textures.py        (needs ffmpeg)
set -e
D=${1:?usage: sh tools/setup.sh DIR}
mkdir -p "$D/anny"
python3 -m venv "$D/bl" && "$D/bl/bin/pip" -q install bpy==5.3.1 numpy scipy pillow
python3 -m venv "$D/au" && "$D/au/bin/pip" -q install numpy scipy numba soundfile pyworld pillow 'setuptools<81'
"$D/bl/bin/pip" -q download anny==0.6.2 --no-deps -d "$D"
python3 -m zipfile -e "$D"/anny-0.6.2-*.whl "$D/anny"      # MakeHuman base mesh, targets, rig (CC0)
"$D/bl/bin/python" -c 'import bpy, scipy; print("blender", bpy.app.version_string)'
"$D/au/bin/python" -c 'import numba, scipy, soundfile, pyworld; print("audio ok")'
