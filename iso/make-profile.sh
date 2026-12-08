#!/usr/bin/env bash
# Assemble the archiso profile at /src/work/profile (runs inside the builder container).
set -euo pipefail
R=/usr/share/archiso/configs/releng
P=/src/work/profile
rm -rf "$P"; mkdir -p "$P"
cp -r "$R/efiboot" "$R/syslinux" "$R/grub" "$R/bootstrap_packages" "$P/"
rm -f "$P"/efiboot/loader/entries/02-archiso-speech-linux.conf "$P"/efiboot/loader/entries/03-archiso-memtest86+{IA32,LOONGARCH64,AA64}.conf
cp /src/iso/packages.x86_64 "$P/"

# ---------- profiledef ----------
cat > "$P/profiledef.sh" <<'EOF'
#!/usr/bin/env bash
iso_name="monodot"
iso_label="MONODOT_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="Monodot"
iso_application="Monodot Live"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
buildmodes=('iso')
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '15' '-b' '1M')
file_permissions=(
  ["/etc/sudoers.d"]="0:0:750"
  ["/etc/sudoers.d/10-live"]="0:0:440"
  ["/usr/local/bin/monodot-live-setup"]="0:0:755"
)
EOF

# ---------- build-time pacman.conf (has the local repo) ----------
cat > "$P/pacman.conf" <<'EOF'
[options]
HoldPkg     = pacman glibc
Architecture = auto
ParallelDownloads = 8
SigLevel    = Required DatabaseOptional
LocalFileSigLevel = Optional

[monodot]
SigLevel = Optional TrustAll
Server = file:///src/repo

[core]
Include = /etc/pacman.d/mirrorlist
[extra]
Include = /etc/pacman.d/mirrorlist
[multilib]
Include = /etc/pacman.d/mirrorlist

[blackarch]
SigLevel = Required DatabaseOptional
Server = https://mirror.cyberbits.eu/blackarch/$repo/os/$arch
EOF

# ---------- boot menus ----------
sed -i 's/^timeout.*/timeout 5/; /^beep/d' "$P/efiboot/loader/loader.conf"
cat > "$P/efiboot/loader/entries/01-archiso-linux.conf" <<'EOF'
title    monodot
sort-key 01
linux    /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
initrd   /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
options  archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nouveau quiet splash loglevel=3
EOF
cat > "$P/efiboot/loader/entries/02-archiso-safe.conf" <<'EOF'
title    monodot (safe graphics)
sort-key 02
linux    /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
initrd   /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
options  archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nouveau nomodeset
EOF
cat > "$P/efiboot/loader/entries/03-archiso-legacy-nvidia.conf" <<'EOF'
title    monodot (older NVIDIA: GTX 10 and earlier)
sort-key 015
linux    /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
initrd   /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
options  archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nvidia,nvidia_drm,nvidia_modeset,nvidia_uvm quiet splash loglevel=3
EOF
cat > "$P/syslinux/archiso_sys-linux.cfg" <<'EOF'
LABEL monodot
TEXT HELP
Boot the monodot live system (BIOS).
ENDTEXT
MENU LABEL monodot
LINUX /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
INITRD /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
APPEND archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nouveau quiet splash loglevel=3

LABEL monodotlegacynv
TEXT HELP
For NVIDIA GTX 10-series and older: uses the open nouveau driver.
ENDTEXT
MENU LABEL monodot (older NVIDIA: GTX 10 and earlier)
LINUX /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
INITRD /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
APPEND archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nvidia,nvidia_drm,nvidia_modeset,nvidia_uvm quiet splash loglevel=3

LABEL monodotsafe
TEXT HELP
Boot without kernel modesetting (for problem GPUs).
ENDTEXT
MENU LABEL monodot (safe graphics)
LINUX /%INSTALL_DIR%/boot/%ARCH%/vmlinuz-linux
INITRD /%INSTALL_DIR%/boot/%ARCH%/initramfs-linux.img
APPEND archisobasedir=%INSTALL_DIR% archisosearchuuid=%ARCHISO_UUID% cow_spacesize=4G copytoram=n module_blacklist=nouveau nomodeset
EOF
sed -i 's/Arch Linux/monodot/g' "$P"/syslinux/*.cfg "$P"/grub/*.cfg
python3 - "$P/syslinux/splash.png" <<'EOF'
import sys
from PIL import Image, ImageDraw, ImageFont
im = Image.new("RGB", (640, 480), (0, 0, 0)); d = ImageDraw.Draw(im)
for y in range(8, 480, 16):
    for x in range(8, 640, 16): d.ellipse([x-1, y-1, x+1, y+1], fill=(24, 24, 24))
f = ImageFont.truetype("/src/theme/fonts/DotoRounded-900.ttf", 56)
d.text((48, 40), "monodot", font=f, fill=(244, 244, 241))
d.ellipse([600, 52, 612, 64], fill=(228, 32, 44))
im.save(sys.argv[1])
EOF

# ---------- airootfs ----------
A="$P/airootfs"
mkdir -p "$A"/etc/{pacman.d/hooks,sddm.conf.d,sudoers.d,mkinitcpio.conf.d,plymouth,systemd/system/multi-user.target.wants,systemd/system/bluetooth.target.wants,systemd/system/network-online.target.wants} "$A/usr/local/bin" "$A/var/lib"
echo monodot > "$A/etc/hostname"
install -Dm644 /src/theme/sec/motd "$A/etc/motd"
echo 'LANG=en_US.UTF-8' > "$A/etc/locale.conf"
ln -sf /usr/share/zoneinfo/UTC "$A/etc/localtime"
cat > "$A/etc/pacman.d/mirrorlist" <<'EOF'
Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch
Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch
EOF
# target pacman.conf (multilib on, no build repo)
sed -n '1,6p' "$P/pacman.conf" > "$A/etc/pacman.conf"
printf '\n[core]\nInclude = /etc/pacman.d/mirrorlist\n[extra]\nInclude = /etc/pacman.d/mirrorlist\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n' >> "$A/etc/pacman.conf"
printf '\n[blackarch]\nSigLevel = Required DatabaseOptional\nServer = https://mirror.cyberbits.eu/blackarch/$repo/os/$arch\n' >> "$A/etc/pacman.conf"
# Behind a proxy, only pacman's own downloads use it (XferCommand; this makes them serial).
# It is never put in mkarchiso's environment, which every package install script inherits.
# Added only now, after the target pacman.conf above was copied from this file, so the build
# host's proxy never ships (check-image.sh checks that too).
if [[ -n ${MONODOT_PROXY:-} ]]; then
  [[ $MONODOT_PROXY == *://* ]] || MONODOT_PROXY="http://$MONODOT_PROXY"   # curl's default too
  # one word, nothing the sed text, pacman's word split or its '#' comments could misread
  [[ $MONODOT_PROXY =~ ^(https?|socks4a?|socks5h?)://[^[:space:]\\\"\'\`\$\;\&\|#]+$ ]] \
    || { echo "make-profile: proxy URL not understood" >&2; exit 1; }
  sed -i "/^\[options\]/a XferCommand = /usr/bin/curl --proxy $MONODOT_PROXY -fL -C - --retry 3 -o %o %u" "$P/pacman.conf"
fi
cp "$R/airootfs/etc/pacman.d/hooks/zzzz99-remove-custom-hooks-from-airootfs.hook" "$A/etc/pacman.d/hooks/"
cat > "$A/etc/pacman.d/hooks/40-locale-gen.hook" <<'EOF'
# remove from airootfs!
[Trigger]
Operation = Install
Type = Package
Target = glibc

[Action]
Description = Generating en_US.UTF-8 locale...
When = PostTransaction
Depends = glibc
Depends = sed
Exec = /bin/sh -c "sed -i 's/^#\(en_US.UTF-8 UTF-8\)/\1/' /etc/locale.gen && locale-gen"
EOF
# Install scripts run as root during the build and can leave files in /root/.cache, which would
# ship on every installed system (wpscan's tries `wpscan --update`: offline it still leaves a
# cookie jar and an empty database). Users keep their own cache in their home.
cat > "$A/etc/pacman.d/hooks/zzzz98-monodot-root-cache.hook" <<'EOF'
# remove from airootfs!
[Trigger]
Operation = Install
Type = Package
Target = *

[Action]
Description = Removing what install scripts left in /root/.cache...
When = PostTransaction
Exec = /usr/bin/rm -rf /root/.cache
EOF

# Network for install scripts during the build: no DNS and no proxy. /etc/resolv.conf is the
# stock, empty file from the start and build-iso.sh passes mkarchiso no proxy variables. Not a
# sandbox: the container shares the host network (pacman downloads with it), so a script could
# still reach a raw IP, or a DNS server the host runs on 127.0.0.1 (glibc's fallback with an
# empty file). The release build on GitHub has neither (wpscan's update fails there). What a
# script must never do is fetch code: whatweb, cewl, evil-winrm and certipy used to fetch
# gems/pip packages from theirs; monodot now builds them itself with every dependency pinned and
# checksummed (see pkg/README.md), and check-image.sh fails the build on any install script that
# downloads code or runs an unreviewed self-updater. NetworkManager writes the real servers
# into this file at boot.
printf '# Resolver configuration file.\n# See resolv.conf(5) for details.\n' > "$A/etc/resolv.conf"
chmod 644 "$A/etc/resolv.conf"
cat > "$A/etc/mkinitcpio.conf.d/archiso.conf" <<'EOF'
HOOKS=(base udev plymouth microcode modconf kms memdisk archiso archiso_loop_mnt block filesystems keyboard)
COMPRESSION="zstd"
EOF
printf '[Daemon]\nTheme=monodot\nShowDelay=0\n' > "$A/etc/plymouth/plymouthd.conf"
# GPU driver choice: replaces nvidia-utils' global nouveau blacklist. Which driver loads is
# decided per boot entry with the kernel-enforced module_blacklist= (nouveau OR nvidia).
mkdir -p "$A/etc/modprobe.d"
cat > "$A/etc/modprobe.d/nvidia-utils.conf" <<'EOF'
# monodot override of /usr/lib/modprobe.d/nvidia-utils.conf: nouveau is NOT blacklisted here.
# Boot entries pass module_blacklist=nouveau (RTX 20 / GTX 16 and newer) or
# module_blacklist=nvidia,... ("older NVIDIA" entry) instead.
blacklist nova_core
blacklist nova_drm
softdep nvidia post: nvidia-uvm nvidia-drm
options nvidia NVreg_TemporaryFilePath=/var/tmp
EOF
cat > "$A/etc/sddm.conf.d/zz-live-autologin.conf" <<'EOF'
[Autologin]
User=live
Session=plasma
Relogin=false
EOF
echo 'live ALL=(ALL:ALL) NOPASSWD: ALL' > "$A/etc/sudoers.d/10-live"

cat > "$A/usr/local/bin/monodot-live-setup" <<'EOF'
#!/bin/sh
# Create the passwordless live user (live ISO only; removed by the installer).
id live >/dev/null 2>&1 && exit 0
G=$(for g in wheel gamemode audio video input; do getent group $g >/dev/null && printf "%s," $g; done)
useradd -m -G "${G%,}" -s /bin/bash live
passwd -d live
mkdir -p /home/live/Desktop /home/live/.config
# a live session has no password to protect: never lock or blank the screen
printf '[Daemon]\nAutolock=false\nLockOnResume=false\n' > /home/live/.config/kscreenlockerrc
printf '[AC][Display]\nTurnOffDisplayWhenIdle=false\nDimDisplayWhenIdle=false\n' > /home/live/.config/powerdevilrc
cp /usr/share/applications/monodot-install.desktop /home/live/Desktop/
chmod +x /home/live/Desktop/monodot-install.desktop
chown -R live:live /home/live
EOF
cat > "$A/etc/systemd/system/monodot-live-setup.service" <<'EOF'
[Unit]
Description=Monodot live user
Before=display-manager.service systemd-user-sessions.service
After=systemd-sysusers.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/monodot-live-setup
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF
S=/usr/lib/systemd/system
ln -sf /etc/systemd/system/monodot-live-setup.service "$A/etc/systemd/system/multi-user.target.wants/monodot-live-setup.service"
ln -sf $S/sddm.service "$A/etc/systemd/system/display-manager.service"
ln -sf $S/NetworkManager.service "$A/etc/systemd/system/multi-user.target.wants/NetworkManager.service"
ln -sf $S/NetworkManager-dispatcher.service "$A/etc/systemd/system/dbus-org.freedesktop.nm-dispatcher.service"
ln -sf $S/NetworkManager-wait-online.service "$A/etc/systemd/system/network-online.target.wants/NetworkManager-wait-online.service"
ln -sf $S/bluetooth.service "$A/etc/systemd/system/bluetooth.target.wants/bluetooth.service"
ln -sf $S/bluetooth.service "$A/etc/systemd/system/dbus-org.bluez.service"
ln -sf $S/systemd-timesyncd.service "$A/etc/systemd/system/multi-user.target.wants/systemd-timesyncd.service"
mkdir -p "$A/etc/systemd/system/NetworkManager.service.wants"
ln -sf $S/monodot-dns-heal.service "$A/etc/systemd/system/NetworkManager.service.wants/monodot-dns-heal.service"

# initialise the pacman keyring (archlinux + blackarch) on the live system, once
cat > "$A/etc/systemd/system/monodot-pacman-init.service" <<'EOF'
[Unit]
Description=Initialise the pacman keyring (live)
After=time-sync.target
ConditionPathExists=!/etc/pacman.d/gnupg/trustdb.gpg

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/pacman-key --init
ExecStart=/usr/bin/pacman-key --populate

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/monodot-pacman-init.service "$A/etc/systemd/system/multi-user.target.wants/monodot-pacman-init.service"
# focus mode: root daemon, independent expiry guard, per-session agent
mkdir -p "$A/etc/systemd/system/timers.target.wants" "$A/etc/systemd/user/graphical-session.target.wants"
ln -sf $S/monodot-focusd.service "$A/etc/systemd/system/multi-user.target.wants/monodot-focusd.service"
ln -sf $S/monodot-focus-guard.timer "$A/etc/systemd/system/timers.target.wants/monodot-focus-guard.timer"
ln -sf /usr/lib/systemd/user/monodot-focus-agent.service "$A/etc/systemd/user/graphical-session.target.wants/monodot-focus-agent.service"

# preinstalled Flatpaks (Heroic → GOG/Epic/Amazon)
if [ -d /src/work/flatpak/repo ]; then cp -al /src/work/flatpak "$A/var/lib/flatpak"; fi   # hard links: no extra disk
echo "profile ready at $P"
