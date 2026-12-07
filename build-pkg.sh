#!/usr/bin/env bash
# Build every monodot package (pkg/*/PKGBUILD) into the local pacman repo (runs inside the
# builder container). Sources are downloaded here, at build time, and makepkg checks each one
# (git commit pins, sha256 for every gem); the packages themselves never touch the network.
#   build-pkg.sh [package-dir ...]     (default: all)
set -euo pipefail
cd /src
docker_user=builder
id $docker_user >/dev/null 2>&1 || useradd -m $docker_user
chown -R $docker_user /src/pkg
mkdir -p /src/repo
# each Ruby package carries a copy of the shared bundling helper (makepkg needs local sources
# in the package directory); refuse to build if a copy has drifted from the original
for c in /src/pkg/*/vendored-bundle.sh; do
  [[ $c == */monodot-ruby-common/* ]] || cmp -s "$c" /src/pkg/monodot-ruby-common/vendored-bundle.sh \
    || { echo "build-pkg: $c differs from pkg/monodot-ruby-common/vendored-bundle.sh" >&2; exit 1; }
done
mapfile -t dirs < <(if (($#)); then printf '%s\n' "$@"; else ls -d /src/pkg/*/ | xargs -n1 basename; fi)
for d in "${dirs[@]}"; do
  [[ -f /src/pkg/$d/PKGBUILD ]] || continue          # helper directories have no PKGBUILD
  echo "==> building $d"
  # SRCDEST keeps downloads out of the package directory; --cleanbuild starts from a clean src/
  su $docker_user -c "cd /src/pkg/$d && SRCDEST=/src/pkg/sources PKGDEST=/src/pkg/out makepkg -f --cleanbuild --nodeps --noconfirm"
  # publish only the version just built: an older package left in pkg/out must not reach the repo
  built=$(su $docker_user -c "cd /src/pkg/$d && PKGDEST=/src/pkg/out makepkg --packagelist")
  name=$(su $docker_user -c "cd /src/pkg/$d && makepkg --printsrcinfo" | sed -n 's/^pkgname = //p' | head -1)
  rm -f /src/repo/"$name"-[0-9]*.pkg.tar.zst
  for f in $built; do [[ -f $f ]] && cp "$f" /src/repo/; done   # (skips debug packages never built)
done
rm -f /src/repo/monodot.{db,files}*
repo-add -q /src/repo/monodot.db.tar.gz /src/repo/*.pkg.tar.zst
ls -la /src/repo
