#!/usr/bin/env bash
# BIOS install harness (SeaBIOS, MBR partition table) for LesBin 0.15.
# No UEFI firmware is provided: the disk is booted by the QEMU BIOS, which is
# the only way to exercise the `limine bios-install` branch of
# void-target-setup. The working disk is a fresh qcow2, never a host disk.
#
# Usage: bios-install.sh <iso> <work-dir> [live|installed]
#   live       creates <dir>/bios.qcow2 (45 GiB) and boots the ISO in BIOS mode
#   installed  boots the installed disk, without live media
# Variables: BIOS_VM_PORT (default 22031), BIOS_VM_RAM (default 8192)
set -euo pipefail

iso=$(realpath -e -- "$1")
work=$(realpath -m -- "$2")
phase=${3:-live}
port=${BIOS_VM_PORT:-22031}
ram=${BIOS_VM_RAM:-8192}
[[ $port =~ ^[0-9]{4,5}$ && $ram =~ ^[0-9]{4,5}$ ]] || { echo "invalid port or RAM" >&2; exit 2; }
mkdir -p "$work"
disk=$work/bios.qcow2
media=()

case $phase in
    live)
        [[ ! -e $disk ]] || { echo "refused: $disk already exists, move the previous run" >&2; exit 1; }
        qemu-img create -f qcow2 "$disk" 45G >/dev/null
        media=(-drive "file=$iso,format=raw,if=none,id=live,readonly=on,media=disk"
               -device usb-ehci -device usb-storage,drive=live,bootindex=1)
        ;;
    installed)
        [[ -f $disk ]] || { echo "missing disk: $disk" >&2; exit 1; }
        ;;
    *)
        echo "unknown phase: $phase (live or installed)" >&2
        exit 2
        ;;
esac

printf '%s\t%s\t%s\n' "$(date -Ins)" "$phase" "$iso" >>"$work/demarrages.tsv"

cmd=(qemu-system-x86_64 -machine q35 -accel kvm -cpu host -smp 6 -m "$ram"
     -drive "file=$disk,if=virtio,format=qcow2"
     "${media[@]}"
     -smbios type=1,serial=lesbin-ssh-test -vga std -display none
     -nic "user,model=e1000,hostfwd=tcp:127.0.0.1:$port-:22"
     -qmp "unix:$work/qmp,server=on,wait=off" -serial "file:$work/serial.log")

# /dev/kvm belongs to the kvm group: sg avoids requiring a re-login.
if [[ -w /dev/kvm ]]; then
    exec "${cmd[@]}"
else
    exec sg kvm -c "$(printf '%q ' "${cmd[@]}")"
fi
