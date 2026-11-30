FROM archlinux:latest
# Optional: drop extra CA certificates (*.crt) next to this Dockerfile for TLS-intercepting proxies.
COPY Dockerfile *.crt /tmp/certs/
RUN cp /tmp/certs/*.crt /etc/ca-certificates/trust-source/anchors/ 2>/dev/null || true; trust extract-compat
RUN sed -i 's/^#\[multilib\]/[multilib]/; /^\[multilib\]/{n;s/^#Include/Include/}' /etc/pacman.conf && \
    echo 'Server = https://fastly.mirror.pkgbuild.com/$repo/os/$arch' > /etc/pacman.d/mirrorlist && \
    pacman -Syu --noconfirm --needed archiso flatpak base-devel git python-pillow squashfs-tools libisoburn dosfstools mtools && \
    pacman -Scc --noconfirm
