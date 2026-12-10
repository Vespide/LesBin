# boot.sh bios|uefi : boots the ISO; QMP-less monitor on mon.sock, serial on ser.sock
cd ~/void-build; . tools/env.sh; F=""
[ "$1" = uefi ] && { cp tools/root/usr/share/OVMF/OVMF_VARS_4M.fd vars.fd; F="-drive if=pflash,format=raw,readonly=on,file=tools/root/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd"; }
exec qemu-system-x86_64 -L tools/root/usr/share/qemu -L tools/root/usr/share/seabios -L tools/root/usr/lib/ipxe/qemu -enable-kvm -cpu host -smp 6 -m 10G -M q35 $F $X \
 -drive file=${ISO:-out.iso},format=raw,if=none,id=c,readonly=on,media=disk -device usb-ehci -device usb-storage,drive=c,bootindex=1 \
 -smbios type=1,serial=lesbin-ssh-test -vga std -display none -nic user,model=e1000 -monitor unix:mon.sock,server,nowait -serial unix:ser.sock,server,nowait
