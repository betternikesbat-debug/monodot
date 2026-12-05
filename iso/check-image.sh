#!/usr/bin/env bash
# Post-build checks on the assembled root filesystem (mkarchiso's work/.../airootfs).
# Fails the build for regressions that boot fine in a VM but break on real machines.
#   usage: check-image.sh <airootfs-dir>
set -uo pipefail
A=${1:?usage: check-image.sh <airootfs-dir>}
[[ -d $A/usr ]] || { echo "check-image: $A is not a root filesystem" >&2; exit 2; }
fail=0
ok()  { printf '  ok    %s\n' "$*"; }
bad() { printf '  FAIL  %s\n' "$*"; fail=1; }
chk() { local what=$1; shift; if "$@"; then ok "$what"; else bad "$what"; fi; }

echo "check-image: $A"
# DNS: a plain stock resolv.conf that NetworkManager fills in at boot
chk "/etc/resolv.conf is a regular file (not missing, not a link)" test -f "$A/etc/resolv.conf" -a ! -L "$A/etc/resolv.conf"
chk "/etc/resolv.conf is not the build-time temporary"  bash -c "! grep -q 'monodot-build-temp' '$A/etc/resolv.conf' 2>/dev/null"
chk "/etc/resolv.conf has no hard-coded nameserver"      bash -c "! grep -q '^nameserver' '$A/etc/resolv.conf' 2>/dev/null"
chk "NetworkManager writes resolv.conf (rc-manager=file)" grep -q '^rc-manager=file' "$A/usr/lib/NetworkManager/conf.d/10-monodot-dns.conf"
chk "monodot-dns-heal runs before NetworkManager"        test -L "$A/etc/systemd/system/NetworkManager.service.wants/monodot-dns-heal.service"
chk "NetworkManager is enabled"                          test -L "$A/etc/systemd/system/multi-user.target.wants/NetworkManager.service"
# build-only helpers must be gone
chk "build-time ruby helper removed"                     test ! -e "$A/usr/local/bin/monodot-build-ruby-bundles"
chk "build-time pacman hooks removed"                    bash -c "! ls '$A/etc/pacman.d/hooks/' 2>/dev/null | grep -q monodot-ruby"
# Ruby security tools have their gems
for t in whatweb cewl; do
  chk "$t has its Ruby gems bundled"                     test -d "$A/usr/share/$t/vendor/bundle"
done
# security guides (plain text) and per-tool pages
S=$A/usr/share/monodot-sec
chk "monodot-sec index present"                          test -s "$S/index.json"
if [[ -s $S/index.json ]]; then
  read -r nt ntool < <(python3 -c 'import json,sys; i=json.load(open(sys.argv[1])); print(len(i["topics"]), len(i["tools"]))' "$S/index.json")
  chk "one .txt guide per topic ($nt)"                   test "$(ls "$S"/guides/*.txt 2>/dev/null | wc -l)" -eq "$nt"
  chk "one .txt page per tool ($ntool)"                  test "$(ls "$S"/tools/*.txt 2>/dev/null | wc -l)" -eq "$ntool"
  # exact names from pacman's local database (versions may start with a letter, e.g. v1.5)
  missing=$(python3 -c '
import glob, sys
names = set()
for d in glob.glob(sys.argv[1] + "/*/desc"):
    lines = open(d).read().split("\n")
    names.add(lines[lines.index("%NAME%") + 1])
want = [l.strip() for l in open(sys.argv[2]) if l.strip() and not l.startswith("#")]
print(" ".join(p for p in want if p not in names))
' "$A/var/lib/pacman/local" "$S/packages.txt")
  chk "every documented tool's package is installed${missing:+ (missing: $(echo $missing))}" test -z "$missing"
fi
chk "Security Guides shortcut in /etc/skel/Desktop"     test -e "$A/etc/skel/Desktop/Security Guides"
if ((fail)); then echo "check-image: FAILED"; exit 1; fi
echo "check-image: all checks passed"
