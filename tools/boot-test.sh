#!/usr/bin/env bash
# Boot the ISO in QEMU (UEFI), take screenshots via the monitor socket.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); D=$ROOT/work/vm; mkdir -p $D; rm -f $D/*.ppm $D/mon.sock
ISO=${ISO:-$(ls -t $ROOT/out/*.iso | head -1)}
cp /usr/share/OVMF/OVMF_VARS_4M.fd $D/vars.fd; : > $D/serial.log
qemu-system-x86_64 -machine q35 -accel tcg,thread=multi -cpu ${QCPU:-Nehalem} -smp 4 -m 8192 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd \
  -drive if=pflash,format=raw,file=$D/vars.fd \
  -cdrom "$ISO" -boot d -device virtio-vga -display none \
  -monitor unix:$D/mon.sock,server,nowait -serial file:$D/serial.log \
  -netdev user,id=n0 -device virtio-net,netdev=n0 &
echo $! > $D/qemu.pid
