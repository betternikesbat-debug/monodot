#!/usr/bin/env bash
# Build monodot-theme into a local pacman repo (runs inside the builder container).
set -euo pipefail
cd /src
docker_user=builder
id $docker_user >/dev/null 2>&1 || useradd -m $docker_user
chown -R $docker_user /src/pkg
su $docker_user -c "cd /src/pkg/monodot-theme && PKGDEST=/src/pkg/out makepkg -f --nodeps --noconfirm"
# publish only the version just built: an older package left in pkg/out must not reach the repo
built=$(su $docker_user -c "cd /src/pkg/monodot-theme && PKGDEST=/src/pkg/out makepkg --packagelist")
mkdir -p /src/repo && rm -f /src/repo/monodot-theme-*.pkg.tar.zst /src/repo/monodot.{db,files}*
for f in $built; do [[ -f $f ]] && cp "$f" /src/repo/; done   # (lists a debug package that "any" never builds)
repo-add -q /src/repo/monodot.db.tar.gz /src/repo/monodot-theme-*.pkg.tar.zst
ls -la /src/repo
