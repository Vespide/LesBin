#!/usr/bin/env bash
# Harnais d'installation BIOS (SeaBIOS, table de partition MBR) pour LesBin 0.15.
# Aucun firmware UEFI n'est fourni : le disque est amorcé par le BIOS de QEMU,
# ce qui est le seul moyen de vérifier la branche `limine bios-install` de
# void-target-setup. Le disque de travail est un qcow2 neuf, jamais un disque hôte.
#
# Usage : bios-install.sh <iso> <dossier-de-travail> [live|installed]
#   live       crée <dossier>/bios.qcow2 (45 Gio) et amorce l'ISO en BIOS
#   installed  amorce le disque installé, sans média live
# Variables : BIOS_VM_PORT (défaut 22031), BIOS_VM_RAM (défaut 8192)
set -euo pipefail

iso=$(realpath -e -- "$1")
work=$(realpath -m -- "$2")
phase=${3:-live}
port=${BIOS_VM_PORT:-22031}
ram=${BIOS_VM_RAM:-8192}
[[ $port =~ ^[0-9]{4,5}$ && $ram =~ ^[0-9]{4,5}$ ]] || { echo "port ou RAM invalide" >&2; exit 2; }
mkdir -p "$work"
disk=$work/bios.qcow2
media=()

case $phase in
    live)
        [[ ! -e $disk ]] || { echo "refus : $disk existe déjà, déplacer l'essai précédent" >&2; exit 1; }
        qemu-img create -f qcow2 "$disk" 45G >/dev/null
        media=(-drive "file=$iso,format=raw,if=none,id=live,readonly=on,media=disk"
               -device usb-ehci -device usb-storage,drive=live,bootindex=1)
        ;;
    installed)
        [[ -f $disk ]] || { echo "disque absent : $disk" >&2; exit 1; }
        ;;
    *)
        echo "phase inconnue : $phase (live ou installed)" >&2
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

# /dev/kvm appartient au groupe kvm : sg évite d'exiger une reconnexion.
if [[ -w /dev/kvm ]]; then
    exec "${cmd[@]}"
else
    exec sg kvm -c "$(printf '%q ' "${cmd[@]}")"
fi
