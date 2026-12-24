#!/bin/bash
# Test the package in dist/ on a bare Debian 13, on which Raspberry Pi OS is based:
#
#   docker run --rm -v "$PWD:/kroup:ro" debian:trixie bash /kroup/tools/test_on_debian.sh
#
# On an ARM computer, "cortex-a72" as argument imitates the processor of a Raspberry
# Pi 4, and only tests the libraries that could have been built for a newer one.
set -euo pipefail

cpu=${1:-}
apt-get update -q
apt-get install -yq --no-install-recommends python3-venv libportaudio2 \
    libegl1 libgl1 libfontconfig1 libdbus-1-3 libxkbcommon0 libglib2.0-0t64 \
    ${cpu:+qemu-user} > /dev/null

python3 -m venv /tmp/venv
/tmp/venv/bin/pip install -q --only-binary :all: /kroup/dist/*.whl pytest
cp -r /kroup/tests /tmp
cd /tmp

python=(/tmp/venv/bin/python)
tests=(tests)
if [ -n "$cpu" ]; then
    python=(qemu-aarch64 -cpu "$cpu" "${python[@]}")
    # This is slow. One test for onnxruntime, then soxr, soundfile and Qt; all use numpy.
    tests=("tests/test_beats.py::test_the_model_finds_nothing_in_silence[400]"
           tests/test_stretcher.py::test_position_follows_speed_changes
           tests/test_loader.py tests/test_gui.py::test_open_play_seek)
fi
"${python[@]}" -c "import sounddevice; print(sounddevice.get_portaudio_version()[1])"
"${python[@]}" -X faulthandler -m pytest "${tests[@]}"
