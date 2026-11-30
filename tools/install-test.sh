#!/usr/bin/env bash
# Boot ISO + blank disk (phase=live) or the installed disk alone (phase=disk).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); D=$ROOT/work/vm; mkdir -p $D; rm -f $D/mon.sock
ISO=${ISO:-$(ls -t $ROOT/out/*.iso | head -1)}
[[ ${1:-live} != disk ]] && { rm -f $D/disk.qcow2; qemu-img create -f qcow2 $D/disk.qcow2 40G >/dev/null; cp /usr/share/OVMF/OVMF_VARS_4M.fd $D/vars.fd; }
EXTRA=(); [[ ${1:-live} == live ]] && EXTRA=(-cdrom "$ISO" -boot d)
# usb: the ISO as a writable-looking disk, like a dd-ed stick (installer must hide it)
[[ ${1:-live} == usb ]] && EXTRA=(-drive "file=$ISO,if=virtio,format=raw,readonly=on")
: > $D/serial.log
qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu Nehalem -smp 4 -m 8192 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file=$D/vars.fd \
  -drive file=$D/disk.qcow2,if=virtio,format=qcow2 "${EXTRA[@]}" \
  -device virtio-vga -display none -monitor unix:$D/mon.sock,server,nowait -serial file:$D/serial.log \
  -netdev user,id=n0 -device virtio-net,netdev=n0 &
echo $! > $D/qemu.pid
