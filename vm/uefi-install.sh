#!/usr/bin/env bash
# UEFI install harness (OVMF, GPT) for LesBin 0.15, same contract as bios-install.sh.
# The working disk is a fresh qcow2 in <work-dir>, never a host disk.
#
# Usage: uefi-install.sh <iso> <work-dir> [live|installed]
# Variables: UEFI_VM_PORT (default 22021), UEFI_VM_RAM (default 8192)
set -euo pipefail

iso=$(realpath -e -- "$1")
work=$(realpath -m -- "$2")
phase=${3:-live}
port=${UEFI_VM_PORT:-22021}
ram=${UEFI_VM_RAM:-8192}
code=/usr/share/edk2/x64/OVMF_CODE.4m.fd
vars_src=/usr/share/edk2/x64/OVMF_VARS.4m.fd
[[ $port =~ ^[0-9]{4,5}$ && $ram =~ ^[0-9]{4,5}$ ]] || { echo "invalid port or RAM" >&2; exit 2; }
[[ -f $code && -f $vars_src ]] || { echo "OVMF missing: run vm/check-env.sh" >&2; exit 1; }
mkdir -p "$work"
disk=$work/uefi.qcow2
vars=$work/OVMF_VARS.fd
media=()

case $phase in
    live)
        [[ ! -e $disk ]] || { echo "refused: $disk already exists, move the previous run" >&2; exit 1; }
        qemu-img create -f qcow2 "$disk" 45G >/dev/null
        cp "$vars_src" "$vars"
        media=(-drive "file=$iso,format=raw,if=none,id=live,readonly=on,media=disk"
               -device usb-ehci -device usb-storage,drive=live,bootindex=1)
        ;;
    installed)
        [[ -f $disk && -f $vars ]] || { echo "missing disk or vars in $work" >&2; exit 1; }
        ;;
    *)
        echo "unknown phase: $phase (live or installed)" >&2
        exit 2
        ;;
esac

printf '%s\t%s\t%s\n' "$(date -Ins)" "$phase" "$iso" >>"$work/demarrages.tsv"

cmd=(qemu-system-x86_64 -machine q35 -accel kvm -cpu host -smp 6 -m "$ram"
     -drive "if=pflash,format=raw,readonly=on,file=$code"
     -drive "if=pflash,format=raw,file=$vars"
     -drive "file=$disk,if=virtio,format=qcow2"
     "${media[@]}"
     -smbios type=1,serial=lesbin-ssh-test -vga std -display none
     -nic "user,model=e1000,hostfwd=tcp:127.0.0.1:$port-:22"
     -qmp "unix:$work/qmp,server=on,wait=off" -serial "file:$work/serial.log")

if [[ -w /dev/kvm ]]; then
    exec "${cmd[@]}"
else
    exec sg kvm -c "$(printf '%q ' "${cmd[@]}")"
fi
