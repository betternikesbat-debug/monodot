#!/usr/bin/env bash
# Post-build checks on the image that ships. Fails the build for regressions that boot fine
# in a VM but break on real machines.
#   usage: check-image.sh <airootfs.sfs | airootfs-dir>
# Give it the squashfs (work/build/iso/arch/x86_64/airootfs.sfs): that is exactly what goes
# into the ISO, and it is still there after mkarchiso has cleaned up its pacstrap directory.
# Only file listings and a few small files are read, so it needs little disk.
set -uo pipefail
SRC=${1:?usage: check-image.sh <airootfs.sfs | airootfs-dir>}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
L=$T/list                                   # every path in the image, relative, one per line

if [[ -d $SRC ]]; then
  [[ -d $SRC/usr ]] || { echo "check-image: $SRC is not a root filesystem" >&2; exit 2; }
  A=$SRC
  (cd "$A" && find . -mindepth 1 -printf '%P\n') > "$L"
elif [[ -f $SRC ]]; then
  command -v unsquashfs >/dev/null || { echo "check-image: needs unsquashfs (squashfs-tools)" >&2; exit 2; }
  unsquashfs -l "$SRC" | sed -n 's#^squashfs-root/##p' > "$L" \
    || { echo "check-image: cannot read $SRC" >&2; exit 2; }
  A=$T/root
  unsquashfs -q -f -d "$A" "$SRC" etc usr/lib/NetworkManager usr/share/monodot-sec/index.json \
    usr/share/monodot-sec/packages.txt var/lib/pacman/local usr/lib/monodot/claude >/dev/null \
    || { echo "check-image: cannot extract from $SRC" >&2; exit 2; }
else
  echo "check-image: $SRC not found" >&2; exit 2
fi

fail=0
ok()  { printf '  ok    %s\n' "$*"; }
bad() { printf '  FAIL  %s\n' "$*"; fail=1; }
chk() { local what=$1; shift; if "$@"; then ok "$what"; else bad "$what"; fi; }
has() { grep -qxF -- "$1" "$L"; }           # path exists in the image (file, dir or link)

echo "check-image: $SRC"
# DNS: a plain stock resolv.conf that NetworkManager fills in at boot
R=$A/etc/resolv.conf
chk "/etc/resolv.conf is a regular file (not missing, not a link)" test -f "$R" -a ! -L "$R"
chk "/etc/resolv.conf is not the build-time temporary"  bash -c "! grep -q 'monodot-build-temp' '$R' 2>/dev/null"
chk "/etc/resolv.conf has no hard-coded nameserver"      bash -c "! grep -q '^nameserver' '$R' 2>/dev/null"
chk "NetworkManager writes resolv.conf (rc-manager=file)" grep -q '^rc-manager=file' "$A/usr/lib/NetworkManager/conf.d/10-monodot-dns.conf"
chk "monodot-dns-heal is installed"                      has usr/lib/monodot/monodot-dns-heal
chk "monodot-dns-heal runs before NetworkManager" \
  bash -c "grep -qxF -e etc/systemd/system/NetworkManager.service.wants/monodot-dns-heal.service \
                     -e usr/lib/systemd/system/NetworkManager.service.wants/monodot-dns-heal.service '$L'"
chk "NetworkManager is enabled"                          has etc/systemd/system/multi-user.target.wants/NetworkManager.service
# build-only pacman hooks must be gone (archiso's zzzz99 hook removes them)
chk "build-time pacman hooks removed"                    bash -c "! grep -qE '^etc/pacman.d/hooks/(40-locale-gen|.*monodot)' '$L'"
# Supply chain: no installed package may fetch code from the network in its install script
# (BlackArch's whatweb/cewl/evil-winrm/certipy did, as root; monodot builds those itself).
# Such a script runs again on every upgrade of an installed system, unpinned.
netfetch=$(grep -lE 'bundle install|gem install|pip3? install|npm (install|ci)|yarn (install|add)|cargo install|go (get|install)|composer install|git clone|curl |wget ' \
             "$A"/var/lib/pacman/local/*/install 2>/dev/null | sed 's#.*/local/##; s#/install##' | tr '\n' ' ')
chk "no package install script downloads code${netfetch:+ (offenders: $netfetch)}" test -z "$netfetch"
for t in whatweb cewl evil-winrm certipy; do
  chk "$t is monodot's pinned build (monodot-$t)"        test -n "$(ls -d "$A"/var/lib/pacman/local/monodot-$t-[0-9]* 2>/dev/null)"
done
# nothing that root-run install scripts wrote while building (only wpscan's is cleared, by a hook)
chk "nothing left in /root by install scripts (.cache, .bundle, .gem, .npm)" \
  bash -c "! grep -qE '^root/\.(bundle|gem|cache|npm)(/|$)' '$L'"
# security guides (plain text) and per-tool pages
S=$A/usr/share/monodot-sec
chk "monodot-sec index present"                          test -s "$S/index.json"
if [[ -s $S/index.json ]]; then
  read -r nt ntool < <(python3 -c 'import json,sys; i=json.load(open(sys.argv[1])); print(len(i["topics"]), len(i["tools"]))' "$S/index.json")
  chk "one .txt guide per topic ($nt)"   test "$(grep -c '^usr/share/monodot-sec/guides/[^/]*\.txt$' "$L")" -eq "$nt"
  chk "one .txt page per tool ($ntool)"  test "$(grep -c '^usr/share/monodot-sec/tools/[^/]*\.txt$' "$L")" -eq "$ntool"
  # exact names from pacman's local database (versions may start with a letter, e.g. v1.5)
  # (a crash in either python check must FAIL the build, never pass it)
  missing=$(python3 -c '
import glob, sys
names = set()
for d in glob.glob(sys.argv[1] + "/*/desc"):
    lines = open(d).read().split("\n")
    names.add(lines[lines.index("%NAME%") + 1])
want = [l.strip() for l in open(sys.argv[2]) if l.strip() and not l.startswith("#")]
print(" ".join(p for p in want if p not in names))
' "$A/var/lib/pacman/local" "$S/packages.txt") || missing="(check crashed)"
  chk "every documented tool's package is installed${missing:+ (missing: $(echo $missing))}" test -z "$missing"
  # each tool page's "run it:" command must exist, or users type a command that is not there
  norun=$(python3 -c '
import json, sys
# /usr/bin plus the perl dirs Arch puts on PATH (exiftool lives in vendor_perl)
bins = set()
for l in open(sys.argv[2]):
    l = l.rstrip("\n")
    for d in ("usr/bin/", "usr/bin/vendor_perl/", "usr/bin/core_perl/", "usr/bin/site_perl/"):
        if l.startswith(d) and "/" not in l[len(d):]:
            bins.add(l[len(d):])
idx = json.load(open(sys.argv[1]))
out = []
for n, t in idx["tools"].items():
    cmd = t.get("run", n).split()[0]
    if cmd not in bins:
        out.append(n + ":" + cmd)
print(" ".join(out))
' "$S/index.json" "$L") || norun="(check crashed)"
  chk "every tool page's 'run it' command exists${norun:+ (missing: $norun)}" test -z "$norun"
fi
chk "Security Guides folder in /etc/skel/Desktop"       has "etc/skel/Desktop/Security Guides"
# anonymous mode: everything installed, and off until someone turns it on
for f in usr/bin/monodot-anon usr/bin/monodot-anon-ui usr/lib/monodot/anon/anon.nft usr/lib/monodot/anon/torrc \
         usr/lib/monodot/anon/90-monodot-anon.conf usr/lib/systemd/system/monodot-anon-tor.service \
         usr/share/polkit-1/actions/org.monodot.anon.policy usr/share/applications/monodot-anon.desktop \
         usr/bin/tor usr/bin/nft; do
  chk "anonymous mode: $f"                               has "$f"
done
chk "anonymous mode is off at boot (its Tor is not enabled)" \
  bash -c "! grep -qE '\.wants/(monodot-anon-tor|tor)\.service$' '$L'"
# apps: Spotify's launcher, the Claude Desktop installer, Plasma's Flatpak settings
for f in usr/bin/spotify-launcher usr/share/applications/monodot-claude.desktop usr/bin/monodot-claude \
         usr/bin/monodot-get-claude usr/share/polkit-1/actions/org.monodot.claude.policy usr/bin/torbrowser-launcher \
         usr/bin/qemu-system-x86_64 usr/lib/virtiofsd usr/bin/bwrap \
         usr/share/edk2/x64/OVMF_CODE.4m.fd usr/share/edk2/OVMF_CODE_4M.fd usr/libexec/virtiofsd; do
  chk "app: $f"                                          has "$f"
done
# the installer trusts exactly Anthropic's Claude Desktop signing key (code.claude.com/docs/en/desktop-linux)
chk "Claude Desktop installer trusts only Anthropic's key (31DD DE24 ... 1A7E CACE)" bash -c \
  "[[ \$(gpg --homedir \$(mktemp -d) --show-keys --with-colons '$A/usr/lib/monodot/claude/claude-desktop-archive-keyring.gpg' 2>/dev/null | awk -F: '/^fpr/{print \$10}') == 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE ]]"
chk "Claude Desktop itself is not in the image (downloaded from Anthropic on first use)" \
  bash -c "! grep -qE '^(opt/claude-desktop|usr/lib/claude-desktop)(/|$)' '$L'"
# racing wheels: kernel drivers, and the switch out of Xbox mode for the Logitech G920 / G923 Xbox
# (DKMS moves the stock hid-logitech-hidpp aside when it installs the fixed one)
for m in hid-logitech-hidpp hid-logitech hid-universal-pidff hid-thrustmaster; do
  chk "wheels: kernel module $m"                         grep -qE "^usr/lib/modules/[^/]+/(kernel/drivers/hid|updates/dkms)/$m\.ko" "$L"
done
for f in usr/bin/usb_modeswitch usr/bin/usb_modeswitch_dispatcher usr/lib/udev/rules.d/40-usb_modeswitch.rules \
         usr/share/usb_modeswitch/046d:c261 usr/share/usb_modeswitch/046d:c26d usr/bin/fftest; do
  chk "wheels: $f"                                       has "$f"
done
for f in usr/bin/monodot-gamepad-awake usr/lib/systemd/user/monodot-gamepad-awake.service \
         usr/lib/systemd/user/graphical-session.target.wants/monodot-gamepad-awake.service; do
  chk "controllers keep the screen on: $f"               has "$f"
done
# Thrustmaster drivers: DKMS must have built every module for the kernel in the image
kver=$(sed -n 's#^usr/lib/modules/\([^/]*\)/vmlinuz$#\1#p' "$L")
for m in hid-tmff-new hid-tminit-new usb-tminit-new hid-t150; do
  chk "wheels: DKMS built $m for ${kver:-?}"             has "usr/lib/modules/$kver/updates/dkms/$m.ko.zst"
done
case $kver in 7.3.*|7.4.*)
  chk "wheels: G920 force-feedback fix built for $kver"  has "usr/lib/modules/$kver/updates/dkms/hid-logitech-hidpp.ko.zst" ;;
esac
chk "no DKMS signing key in the image (each system makes its own)" \
  bash -c "! grep -qE '^var/lib/dkms/mok\.' '$L'"
chk "Flatpak permissions page in System Settings (flatpak-kcm)" \
  bash -c "grep -q '^usr/lib/qt6/plugins/plasma/kcms/systemsettings/kcm_app-permissions.so$' '$L'"
if ((fail)); then echo "check-image: FAILED"; exit 1; fi
echo "check-image: all checks passed"
