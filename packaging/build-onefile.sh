#!/bin/sh
# Build Stillgreen as one file that runs without Python installed:
#
#   ./packaging/build-onefile.sh
#
# The result is dist/stillgreen. It only runs on the same kind of computer it
# was built on (for example, an Apple Silicon Mac, an Intel Mac or Linux x86),
# so build it once on each kind you want to support.
#
# Everything is installed into build/onefile-venv inside this folder: no
# system-wide install, no sudo.
set -eu

ROOT=$(CDPATH= cd -P -- "$(dirname -- "$0")/.." && pwd)
VENV=$ROOT/build/onefile-venv
PY=${PYTHON:-python3}

cd "$ROOT"
if [ ! -x "$VENV/bin/python" ]; then
    echo "Making a build environment in $VENV ..."
    "$PY" -I -m venv "$VENV"
fi
echo "Installing Stillgreen's packages and PyInstaller ..."
"$VENV/bin/python" -I -m pip install --disable-pip-version-check --quiet \
    --require-hashes -r requirements.lock
"$VENV/bin/python" -I -m pip install --disable-pip-version-check --quiet \
    -r packaging/build-requirements.txt

echo "Building dist/stillgreen ..."
"$VENV/bin/python" -I -m PyInstaller --noconfirm --clean --onefile \
    --name stillgreen \
    --distpath dist --workpath build/pyinstaller --specpath build \
    --paths "$ROOT" \
    --add-data "$ROOT/sg_local/static:sg_local/static" \
    --collect-submodules sg_local \
    --collect-submodules websockets \
    packaging/stillgreen_entry.py

echo
echo "Done: $ROOT/dist/stillgreen"
echo "Try it:  ./dist/stillgreen doctor"
