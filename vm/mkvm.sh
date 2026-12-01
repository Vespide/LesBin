set -e
cd ~/void-build; . tools/env.sh
cat > fr.sh <<'F'
set -e
rm -rf rootfs; mkdir rootfs; tar xpf src/void-x86_64-ROOTFS-20250202.tar.xz -C rootfs
mkdir -p rootfs/usr/lib/modules; cp -a src/mods/modules/6.12.11_1 rootfs/usr/lib/modules/
cp -a src/work-mklive rootfs/root/mklive; cp -a src/work-ov rootfs/root/void-deb
chown -R 0:0 rootfs/root rootfs/usr/lib/modules; install -m755 vminit.sh rootfs/vminit
rm -f vm.raw; truncate -s 38G vm.raw; mkfs.ext4 -q -F -O ^orphan_file,^metadata_csum_seed -d rootfs vm.raw
F
fakeroot bash fr.sh; rm -rf rootfs
