set -e; cd ~/void-build/t7; rm -f dual.raw
truncate -s 45G dual.raw
/usr/sbin/sgdisk -n1:0:+100M -t1:ef00 -n2:0:+200M -t2:0700 -n3:0:+300M -t3:8300 dual.raw >/dev/null
/usr/sbin/sgdisk -p dual.raw
