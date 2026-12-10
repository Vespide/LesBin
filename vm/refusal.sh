ls -d /sys/firmware/efi 2>&1; c=/usr/local/libexec/void-boot-check; t=/tmp/t; mkdir -p $t
lay() { umount -R $t 2>/dev/null; wipefs -qa /dev/vda?* /dev/vda 2>/dev/null; printf "$1" | sfdisk -q /dev/vda; udevadm settle; mkfs.vfat -F32 /dev/vda1 >/dev/null; mkfs.ext4 -qF /dev/vda2; mount /dev/vda2 $t; mkdir $t/boot; }
echo "1 no /boot:"; lay 'label:dos\n,2G,c\n,20G\n'; $c $t; echo "rc=$?"
echo "2 /boot ext4:"; lay 'label:dos\n,2G,c\n,20G\n,2G\n'; mkfs.ext4 -qF /dev/vda3; mount /dev/vda3 $t/boot; $c $t; echo "rc=$?"
echo "3 GPT in BIOS mode:"; lay 'label:gpt\n,2G\n,20G\n'; mount /dev/vda1 $t/boot; $c $t; echo "rc=$?"
echo "4 too small:"; lay 'label:dos\n,200M,c\n,20G\n'; mount /dev/vda1 $t/boot; $c $t; echo "rc=$?"
echo "5 other Linux:"; lay 'label:dos\n,2G,c\n,20G\n,2G\n'; mkfs.ext4 -qF /dev/vda3; mkdir /tmp/m; mount /dev/vda3 /tmp/m; mkdir -p /tmp/m/etc /tmp/m/boot /tmp/m/lib /tmp/m/usr/lib; printf 'NAME="Linux Mint"\nPRETTY_NAME="Linux Mint 22"\nID=linuxmint\n' > /tmp/m/etc/os-release; cp /tmp/m/etc/os-release /tmp/m/usr/lib/; : > /tmp/m/lib/ld-linux.so.2; umount /tmp/m; mount /dev/vda1 $t/boot; os-prober; $c $t; echo "rc=$?"
echo "6 valid (rc 0 expected):"; lay 'label:dos\n,2G,c\n,20G\n'; mount /dev/vda1 $t/boot; $c $t; echo "rc=$?"
umount -R $t; wipefs -qa /dev/vda1 /dev/vda2 /dev/vda; sync
