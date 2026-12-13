#!/usr/bin/env bash
# Checks that this host can run the VM harnesses (bios-install.sh, uefi-install.sh). Changes nothing.
ok=0
need() { command -v "$1" >/dev/null && echo "ok      $1" || { echo "MISSING $1"; ok=1; }; }
need qemu-system-x86_64; need qemu-img; need ssh
for f in /usr/share/edk2/x64/OVMF_CODE.4m.fd /usr/share/edk2/x64/OVMF_VARS.4m.fd; do
    [[ -f $f ]] && echo "ok      $f" || { echo "MISSING $f"; ok=1; }
done
if id -nG | tr ' ' '\n' | grep -qx kvm || [[ -w /dev/kvm ]]; then echo "ok      /dev/kvm"; else echo "MISSING kvm group (log out and in after adding)"; ok=1; fi
if ((ok)); then cat <<'M'

Fix, in a terminal (each line asks for the administrator password):
  sudo xbps-install -S qemu-system-amd64 qemu-tools edk2-ovmf
  sudo usermod -aG kvm "$USER"      # then log out and in; bios-install.sh also works through `sg kvm`
M
fi
exit $ok
