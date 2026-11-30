#!/bin/bash
# Runs inside a throwaway Arch container as root: docker run --rm -v <repo>:/src monodot-builder bash /src/theme/focus/tests/run.sh
set -e
pacman -S --noconfirm --needed sudo python-anthropic python-lz4 python-evdev util-linux >/dev/null 2>&1
id player >/dev/null 2>&1 || useradd -m -G wheel player
echo '%wheel ALL=(ALL:ALL) NOPASSWD: ALL' > /etc/sudoers.d/10-wheel && chmod 440 /etc/sudoers.d/10-wheel
cd /src/theme/focus && python -I -W error::SyntaxWarning tests/test_focus.py 2>&1
