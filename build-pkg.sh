#!/usr/bin/env bash
# Build monodot-theme into a local pacman repo (runs inside the builder container).
set -euo pipefail
cd /src
docker_user=builder
id $docker_user >/dev/null 2>&1 || useradd -m $docker_user
chown -R $docker_user /src/pkg
su $docker_user -c "cd /src/pkg/monodot-theme && PKGDEST=/src/pkg/out makepkg -f --nodeps --noconfirm"
mkdir -p /src/repo && rm -f /src/repo/monodot-theme-*.pkg.tar.zst
cp /src/pkg/out/monodot-theme-*.pkg.tar.zst /src/repo/
repo-add -q /src/repo/monodot.db.tar.gz /src/repo/monodot-theme-*.pkg.tar.zst
ls -la /src/repo
