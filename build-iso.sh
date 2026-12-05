#!/usr/bin/env bash
# Full build: package -> profile -> ISO. Run on a host with Docker:  ./build-iso.sh
set -euo pipefail
cd "$(dirname "$0")"
P=(--network host -e HTTPS_PROXY="${HTTPS_PROXY:-}" -e https_proxy="${HTTPS_PROXY:-}" -e HTTP_PROXY="${HTTPS_PROXY:-}" -e http_proxy="${HTTPS_PROXY:-}")
docker run --rm -v "$PWD":/src monodot-builder bash /src/build-pkg.sh
docker run --rm -v "$PWD":/src monodot-builder bash /src/iso/make-profile.sh
rm -rf work/build out/*.iso; mkdir -p work/pkgcache
docker run --rm --privileged "${P[@]}" -v "$PWD":/src -v "$PWD/work/pkgcache":/var/cache/pacman/pkg monodot-builder \
  mkarchiso -v -w /src/work/build -o /src/out /src/work/profile
docker run --rm -v "$PWD":/src monodot-builder bash /src/iso/check-image.sh /src/work/build/x86_64/airootfs
ls -lh out/
