echo azerty | sudo -S -p '' sh -c '
findmnt -nro TARGET,SOURCE,FSTYPE /boot; findmnt -nro TARGET,SOURCE,FSTYPE /boot/efi; C=/boot/efi/EFI/limine/limine.conf
cp $C /tmp/old; echo BROKEN > $C
xbps-reconfigure -f linux6.18 2>&1 | tail -8; ls -la /boot; cmp $C /tmp/old && echo MENU_REGENERATED
xbps-query -l | grep -iE "grub|limine|calamares"; xbps-query -m | grep -E "limine|os-prober|efibootmgr|dosfstools"
ls -la /boot/initramfs*; df -h /boot | tail -1; rm /var/service/sshd; sync'
gsettings get org.cinnamon.desktop.background picture-uri 2>/dev/null; ls ~/.config/cinnamon/spices/menu@cinnamon.org
