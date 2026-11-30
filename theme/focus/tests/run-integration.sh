#!/bin/bash
set -e
pacman -S --noconfirm --needed sudo python-anthropic python-lz4 python-evdev util-linux >/dev/null 2>&1
id player >/dev/null 2>&1 || useradd -m player
cd /src/theme/focus && python -I tests/integration.py
