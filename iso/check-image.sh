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
    usr/share/monodot-sec/packages.txt var/lib/pacman/local root \
    usr/share/whatweb/Gemfile.lock usr/share/whatweb/.bundle \
    usr/share/cewl/Gemfile.lock usr/share/cewl/.bundle >/dev/null \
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
# build-only helpers must be gone
chk "build-time ruby helper removed"                     bash -c "! grep -qxF usr/local/bin/monodot-build-ruby-bundles '$L'"
chk "build-time pacman hooks removed"                    bash -c "! grep -q '^etc/pacman.d/hooks/.*monodot-ruby' '$L'"
# Ruby security tools: gems installed frozen from monodot's pinned, checksummed lockfiles
PINS=$(dirname "$(readlink -f "$0")")/ruby-gems
for t in whatweb cewl; do
  chk "$t has its Ruby gems bundled"                     has "usr/share/$t/vendor/bundle"
  chk "$t's Gemfile.lock is monodot's pinned one"        cmp -s "$A/usr/share/$t/Gemfile.lock" "$PINS/$t/Gemfile.lock"
  chk "$t's Bundler config is frozen"                    grep -q '^BUNDLE_FROZEN: "true"' "$A/usr/share/$t/.bundle/config"
done
chk "build-time gem pins removed"                        bash -c "! grep -q '^usr/local/share/monodot-build-gems' '$L'"
chk "no Bundler config or cache left in /root"           bash -c "! grep -qE '^root/\.(bundle|gem)(/|$)' '$L'"
chk "/root is private (750)"                             test "$(stat -c %a "$A/root" 2>/dev/null)" = 750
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
if ((fail)); then echo "check-image: FAILED"; exit 1; fi
echo "check-image: all checks passed"
