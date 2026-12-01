cd ~/void-build; . tools/env.sh
exec qemu-system-x86_64 -L tools/root/usr/share/qemu -L tools/root/usr/share/seabios -L tools/root/usr/lib/ipxe/qemu -enable-kvm -cpu host -smp 10 -m 12G -M q35 -nographic -no-reboot \
 -kernel src/iso/boot/vmlinuz -initrd src/iso/boot/initrd -append "root=/dev/sda rootfstype=ext4 ro init=/vminit console=ttyS0 rd.luks=0 rd.md=0 rd.dm=0 rd.lvm=0" \
 -drive file=vm.raw,format=raw,if=none,id=d,cache=unsafe,discard=unmap -device ide-hd,drive=d -nic user,model=e1000 > build.log 2>&1 </dev/null
