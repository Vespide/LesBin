# boots the installed t8/disk.raw in UEFI, keeping vars.fd from the installation
cd ~/void-build; rm -f mon.sock ser.sock; . tools/env.sh
exec qemu-system-x86_64 -L tools/root/usr/share/qemu -L tools/root/usr/share/seabios -L tools/root/usr/lib/ipxe/qemu -enable-kvm -cpu host -smp 6 -m 8G -M q35 -drive file=t8/disk.raw,format=raw,if=none,id=t,discard=unmap -device virtio-blk-pci,drive=t,bootindex=1 -device qemu-xhci -device usb-tablet -qmp unix:qmp.sock,server,nowait -vga std -display none -nic user,model=e1000 -monitor unix:mon.sock,server,nowait -serial unix:ser.sock,server,nowait
