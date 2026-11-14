#!/bin/bash
# Tests against a BUILT image: what the unit tests cannot see, because they run with the machine's
# own Python, not the image's (3.13 on Debian 13, the base image's own launcher and config builder).
#
#   ./tests/test-image.sh [image]        default arma-reforger-server-flux:local
#
# No Steam and no game: a stand-in server binary runs under the real supervisor and launcher.
# CI runs this BEFORE it publishes.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

image="${1:-arma-reforger-server-flux:local}"
docker run --rm --entrypoint bash -v "${PWD}/tests:/t:ro" "${image}" /t/image/in-container.sh
