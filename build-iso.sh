#!/usr/bin/env bash
# Full build: package -> profile -> ISO. Run on a host with Docker:  ./build-iso.sh
# The ISO is built into work/iso-staging and only moved to out/ once check-image.sh passes,
# so a rejected image is never left where a release or test step would pick it up.
set -euo pipefail
cd "$(dirname "$0")"
P=(--network host -e HTTPS_PROXY="${HTTPS_PROXY:-}" -e https_proxy="${HTTPS_PROXY:-}" -e HTTP_PROXY="${HTTPS_PROXY:-}" -e http_proxy="${HTTPS_PROXY:-}")
# build-pkg downloads the pinned sources (git commits, checksummed gems)
docker run --rm "${P[@]}" -v "$PWD":/src monodot-builder bash /src/build-pkg.sh
docker run --rm -v "$PWD":/src monodot-builder bash /src/iso/make-profile.sh
rm -rf work/build work/iso-staging out/*.iso; mkdir -p work/pkgcache work/iso-staging out
docker run --rm --privileged "${P[@]}" -v "$PWD":/src -v "$PWD/work/pkgcache":/var/cache/pacman/pkg monodot-builder \
  mkarchiso -v -w /src/work/build -o /src/work/iso-staging /src/work/profile
if ! docker run --rm -v "$PWD":/src monodot-builder bash /src/iso/check-image.sh /src/work/build/iso/arch/x86_64/airootfs.sfs; then
  echo "build-iso: image rejected by check-image.sh; deleting it (nothing written to out/)" >&2
  rm -f work/iso-staging/*.iso
  exit 1
fi
mv work/iso-staging/*.iso out/
ls -lh out/
