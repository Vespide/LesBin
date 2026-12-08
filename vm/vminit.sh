#!/bin/bash
# PID 1 of the build VM
export PATH=/usr/bin:/usr/sbin:/bin:/sbin HOME=/root LANG=C
mount -t proc p /proc; mount -t sysfs s /sys; mount -t devtmpfs d /dev 2>/dev/null; mkdir -p /dev/pts /dev/shm; mount -t devpts d /dev/pts; mount -t tmpfs t /dev/shm; mount -t tmpfs t /run; mount -t tmpfs -o size=4G t /tmp
mount -o remount,rw /
modprobe -a e1000 loop vfat ext4 squashfs
exec >/dev/ttyS0 2>&1 </dev/null
ip link set lo up; IF=$(ls /sys/class/net | grep -v lo | head -1); ip link set $IF up; ip addr add 10.0.2.15/24 dev $IF; ip route add default via 10.0.2.2; echo nameserver 10.0.2.3 > /etc/resolv.conf
(
set -e
xbps-install -Syu xbps; xbps-install -Syu
xbps-install -Sy bash git dosfstools e2fsprogs util-linux kmod
sh /root/void-deb/build-in-void.sh /root/mklive /root
) ; echo "VMBUILD_EXIT=$?"
ls -l /root/*.iso; sync; mount -o remount,ro / ; echo o > /proc/sysrq-trigger; sleep 20
