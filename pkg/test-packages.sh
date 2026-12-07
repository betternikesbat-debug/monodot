#!/usr/bin/env bash
# Install the monodot-* tool packages on a clean Arch container, then run every tool OFFLINE as a
# normal user from their home directory. Catches what a build-container check cannot: missing
# runtime dependencies, install scripts, network access at install or run time, and wrappers
# that write into /usr/share.        usage: pkg/test-packages.sh   (after ./build-pkg.sh)
set -euo pipefail
cd "$(dirname "$0")/.."
NET=(--network host -e HTTPS_PROXY="${HTTPS_PROXY:-}" -e https_proxy="${HTTPS_PROXY:-}"
     -e HTTP_PROXY="${HTTPS_PROXY:-}" -e http_proxy="${HTTPS_PROXY:-}")
CA=(); [[ -f builder/ca-bundle.crt ]] && CA=(-v "$PWD/builder/ca-bundle.crt:/ca.crt:ro")
PKGS='monodot-whatweb monodot-cewl monodot-evil-winrm monodot-certipy'

docker rm -f monodot-pkgtest >/dev/null 2>&1 || true
docker run -i --name monodot-pkgtest "${NET[@]}" "${CA[@]}" -v "$PWD/repo:/repo:ro" archlinux:latest bash -s "$PKGS" <<'EOF'
set -euo pipefail
[[ -f /ca.crt ]] && { cp /ca.crt /etc/ca-certificates/trust-source/anchors/; trust extract-compat; }
echo 'Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch' > /etc/pacman.d/mirrorlist
pacman -Syu --noconfirm --needed python openssl >/dev/null
for n in $1; do
  p=$(ls /repo/$n-[0-9]*.pkg.tar.zst)
  if bsdtar -tf "$p" | grep -qx .INSTALL; then echo "FAIL $n has an install script"; exit 1; fi
  echo "ok    $n: no install script"
  pkgs+=("$p")
done
pacman -U --noconfirm "${pkgs[@]}" >/dev/null
echo "ok    installed with their declared dependencies"
useradd -m tester
EOF
docker commit monodot-pkgtest monodot-pkgtest >/dev/null; docker rm monodot-pkgtest >/dev/null

docker run -i --rm --network none monodot-pkgtest su - tester -c 'bash -s' <<'EOF'
set -uo pipefail
fail=0; ok() { echo "ok    $*"; }; bad() { echo "FAIL  $*"; fail=1; }
cd ~ && mkdir site
printf '<html><head><title>Lab</title><meta name="generator" content="WordPress 6.1"></head><body>alpha bravo charlie delta</body></html>' > site/index.html
(cd site && exec python -m http.server 8000 >/dev/null 2>&1) & sleep 2

whatweb --color=never --log-json=ww.json http://127.0.0.1:8000/ | grep -q 'WordPress\[6.1\]' && [[ -s ww.json ]] \
  && ok "whatweb fingerprints a site offline, report written to the user's directory" || bad whatweb
cewl -d 0 -w words.txt http://127.0.0.1:8000/ >/dev/null 2>&1; grep -qx charlie words.txt \
  && ok "cewl builds a wordlist offline, in the user's directory" || bad cewl
cewl-fab --help >/dev/null 2>&1 && ok "cewl-fab runs" || bad cewl-fab
evil-winrm --version 2>&1 | grep -q 'v4' && ok "evil-winrm starts" || { bad "evil-winrm --version"; evil-winrm --version 2>&1 | tail -3; }
out=$(timeout 60 evil-winrm -i 127.0.0.1 -u lab -p lab 2>&1); grep -qiE 'refused|connection' <<<"$out" \
  && ok "evil-winrm reaches its connection code (refused by a closed port, as expected)" || { bad "evil-winrm connect"; tail -3 <<<"$out"; }
OPENSSL_CONF=/usr/share/evil-winrm/openssl.cnf ruby -ropenssl -e 'OpenSSL::Digest.new("MD4")' 2>/dev/null \
  && ok "MD4 (needed for NTLM) available through evil-winrm's OpenSSL config" || bad "MD4 / openssl.cnf"
certipy -h >/dev/null && ok "certipy starts" || bad "certipy -h"
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -days 30 -subj /CN=LAB-CA \
  -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign 2>/dev/null
openssl pkcs12 -export -inkey ca.key -in ca.crt -out ca.pfx -passout pass: 2>/dev/null
certipy forge -ca-pfx ca.pfx -upn administrator@lab.local -out forged.pfx >/dev/null 2>&1 \
  && certipy cert -pfx forged.pfx -nokey -out forged.crt >/dev/null 2>&1 \
  && openssl x509 -in forged.crt -noout -ext subjectAltName | grep -q administrator@lab.local \
  && ok "certipy forges and exports a certificate offline (exercises the crypto stack)" || bad "certipy forge"
kill %1 2>/dev/null
((fail)) && { echo "test-packages: FAILED"; exit 1; }; echo "test-packages: all passed"
EOF
