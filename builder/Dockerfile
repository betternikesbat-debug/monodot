FROM archlinux:latest
# Optional: drop extra CA certificates (*.crt) next to this Dockerfile for TLS-intercepting proxies.
COPY Dockerfile *.crt /tmp/certs/
RUN cp /tmp/certs/*.crt /etc/ca-certificates/trust-source/anchors/ 2>/dev/null || true; trust extract-compat
RUN sed -i 's/^#\[multilib\]/[multilib]/; /^\[multilib\]/{n;s/^#Include/Include/}' /etc/pacman.conf && \
    echo 'Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch' > /etc/pacman.d/mirrorlist && \
    pacman -Syu --noconfirm --needed archiso flatpak base-devel git python-pillow squashfs-tools libisoburn dosfstools mtools && \
    pacman -Scc --noconfirm
# BlackArch repo (keyring + repo) so mkarchiso's pacstrap can install signed BlackArch
# packages. Added explicitly (no piped remote script): fetch keyring from the repo dir,
# install it, populate the trust DB, append the repo, refresh.
ARG BA=https://blackarch.org/blackarch/blackarch/os/x86_64
RUN set -eux; \
    pacman-key --init; \
    kr=$(curl -fsSL "$BA/" | grep -oiE 'blackarch-keyring[^"]*\.pkg\.tar\.zst' | sort -u | tail -1); \
    curl -fsSL "$BA/$kr" -o /tmp/ba-keyring.pkg.tar.zst; \
    pacman -U --noconfirm /tmp/ba-keyring.pkg.tar.zst; \
    pacman-key --populate blackarch; \
    printf '\n[blackarch]\nSigLevel = Required DatabaseOptional\nServer = %s\n' \
        'https://mirror.cyberbits.eu/blackarch/$repo/os/$arch' >> /etc/pacman.conf; \
    pacman -Sy --noconfirm; \
    rm -f /tmp/ba-keyring.pkg.tar.zst
# Build and smoke-test the monodot-packaged security tools (pkg/monodot-*): Ruby/Bundler and
# compilers for the vendored gems' native extensions, Python build tools, and Certipy's
# runtime dependencies (taken from Arch's signed repos, not PyPI).
RUN pacman -Syu --noconfirm --needed ruby ruby-bundler ruby-erb readline \
        python-build python-installer python-setuptools python-wheel \
        python-asn1crypto python-cryptography impacket python-ldap3 python-pyasn1 python-dnspython \
        python-requests python-pycryptodome python-beautifulsoup4 python-httpx python-argcomplete && \
    pacman -Scc --noconfirm
