#!/bin/bash
# Runs void-installer's real menu_install on /dev/vda (VM only), answering dialogs.
set +e
[ -b /dev/vda ] && [ "$(blockdev --getsize64 /dev/vda)" = 32212254720 ] || { echo "no VM disk"; exit 1; }
printf 'label: gpt\nsize=512M, type=U\ntype=L\n' | sfdisk -q /dev/vda || exit 1; udevadm settle
sed '/^# main()/,$d' /usr/bin/void-installer > /tmp/inst.lib
export LOG=/tmp/inst.log; rm -f /tmp/.void-installer.conf
. /tmp/inst.lib </dev/null
LOG=/dev/ttyS0; LOG=/tmp/inst.log
INFOBOX() { echo "INFO: $1"; }
DIALOG() { case "$*" in *progressbox*) cat | tail -1;; *programbox*) tail -2;; *checklist*) return 1;; *"reboot the system"*) echo "INSTALL_SUCCESS"; return 1;; *yesno*) return 0;; *) echo "MSG: $*";; esac; }
cat > $CONF_FILE <<C
KEYMAP fr
LOCALE fr_FR.UTF-8
TIMEZONE Europe/Paris
HOSTNAME voidtest
ROOTPASSWORD voidlinux
USERLOGIN test
USERNAME Test
USERPASSWORD voidlinux
USERGROUPS wheel,audio,video,input,storage,network
BOOTLOADER /dev/vda
TEXTCONSOLE 0
SOURCE local
MOUNTPOINT /dev/vda1 vfat 512M /boot/efi 1
MOUNTPOINT /dev/vda2 ext4 29G / 1
C
echo "EFI=$EFI_SYSTEM $EFI_TARGET"
menu_install
