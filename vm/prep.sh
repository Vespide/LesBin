mkfs.vfat -F32 /dev/vda1 >/dev/null; mkfs.vfat /dev/vda2 >/dev/null; mkfs.ext4 -qF /dev/vda3
mkdir -p /tmp/a /tmp/b; mount /dev/vda1 /tmp/a; mount /dev/vda3 /tmp/b
mkdir -p /tmp/a/EFI/Microsoft/Boot /tmp/a/EFI/ubuntu /tmp/a/EFI/boot /tmp/b/etc /tmp/b/boot
for f in ubuntu/shimx64.efi boot/bootx64.efi; do head -c 300000 /dev/urandom > /tmp/a/EFI/$f; done
cp /usr/share/limine/BOOTX64.EFI /tmp/a/EFI/Microsoft/Boot/bootmgfw.efi
# witness menu: proves the chainload really ran this file
printf 'timeout: no\ninterface_branding: FAUX WINDOWS OK\n\n/temoin\n    protocol: efi\n    path: boot():/x\n' > /tmp/a/EFI/Microsoft/Boot/limine.conf
printf 'NAME="Linux Mint"\nPRETTY_NAME="Linux Mint 22"\nID=linuxmint\n' > /tmp/b/etc/os-release
head -c 100000000 /dev/urandom > /tmp/b/data; (cd /tmp/a; find . -type f | sort | xargs sha256sum); umount /tmp/a /tmp/b; sync; sha256sum /dev/vda2 /dev/vda3
