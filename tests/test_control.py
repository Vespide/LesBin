import hashlib
import io
import os
import tarfile
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
HELPERS = REPO/'overlay/usr/libexec/lesbin'
sys.path.insert(0, str(HELPERS))
import common
import dispatch
import gaming
import limine_control as limine
import savepoints
import system

CONFIG = '''timeout: 5
interface_branding: LesBin 0.15
wallpaper: boot():/lesbin/splash.png

/LesBin 0.15 libre
    protocol: linux
    path: guid(x):/lesbin/vmlinuz-X
    module_path: guid(x):/lesbin/initramfs-X.img
/Windows
    protocol: efi
    path: guid(y):/EFI/Microsoft/bootmgfw.efi
'''


class BootTests(unittest.TestCase):
    def test_release_identity_matches_candidate(self):
        data = (REPO/'lesbin-os-release').read_text().splitlines()
        self.assertIn('ID=void', data)
        self.assertIn('VARIANT_ID=lesbin', data)
        self.assertIn('VERSION_ID="0.15"', data)
        self.assertIn('PRETTY_NAME="LesBin 0.15"', data)

    def test_controls_preserve_entries(self):
        new = limine.render(CONFIG, {'timeout': 8, 'default_entry': 'Windows',
                                      'term_foreground': 'c0ffee', 'wallpaper_disabled': True})
        self.assertIn('default_entry: 2', new)
        self.assertIn('timeout: 8', new)
        self.assertNotIn('wallpaper:', new)
        self.assertEqual(new[new.index('/LesBin'):], CONFIG[CONFIG.index('/LesBin'):])
        self.assertEqual(limine.entry_names(new), ['LesBin 0.15 libre', 'Windows'])

    def test_invalid_key_and_injection(self):
        for options in ({'shell': 'sh'}, {'timeout': 0}, {'timeout': True},
                        {'term_foreground': 'ffffff\nprotocol: linux'},
                        {'interface_resolution': '0x1'}, {'wallpaper_disabled': 1}):
            with self.subTest(options=options), self.assertRaises(common.Error):
                limine.render(CONFIG, options)

    def test_cannot_remove_running_or_last_kernel(self):
        for name, boot, current in [('linux6.18',['6.18.6_1','6.12.3_1'],'6.18.6_1'),
                                    ('linux6.12',['6.12.3_1'],'6.18.6_1')]:
            with self.assertRaises(common.Error):
                system.kernel_guard(name, boot, current)
        system.kernel_guard('linux6.12',['6.12.3_1','6.18.6_1'],'6.18.6_1')


    def test_inventory_with_boot_files_reserved_for_root(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            status = folder/'boot-status.json'
            config = folder/'limine.conf'
            config.write_text(CONFIG)
            canonical = Path('/efi/lesbin/limine.conf')
            with (
                patch.object(limine, 'BOOT_STATUS', status),
                patch.object(limine, 'BACKUP', folder/'backup'),
                patch.object(limine, 'configured_path', return_value=canonical),
                patch.object(limine, 'bootable', return_value=['6.18.6_1']),
            ):
                limine.publish(config)
            self.assertEqual(status.stat().st_mode & 0o777, 0o644)
            with (
                patch.object(limine, 'BOOT_STATUS', status),
                patch.object(limine, 'config_path', side_effect=common.Error('Private read.')),
                patch.object(limine, 'mount', return_value={'fstype': 'vfat'}),
                patch.object(system, 'BOOT_STATUS', status),
                patch.object(system, 'mount', return_value={'fstype': 'vfat'}),
                patch.object(system.os, 'geteuid', return_value=1000),
                patch.object(system.os, 'access', return_value=False),
            ):
                self.assertEqual(limine.inventory()['entrées'], ['LesBin 0.15 libre', 'Windows'])
                self.assertEqual(limine.inventory()['chemin'], str(canonical))
                self.assertEqual(system.bootable(), ['6.18.6_1'])


class PermissionsTests(unittest.TestCase):
    def test_distinct_polkit_executables(self):
        policies = ET.parse(REPO/'overlay/usr/share/polkit-1/actions/org.lesbin.control.policy')
        seen = set()
        for rule in policies.getroot().findall('action'):
            annotate = rule.find('annotate')
            self.assertEqual(annotate.attrib['key'], 'org.freedesktop.policykit.exec.path')
            name = Path(annotate.text).name
            self.assertNotIn(name, seen)
            seen.add(name)
            lines = (HELPERS/name).read_text().splitlines()
            self.assertIn('python3 -I', lines[1])
            self.assertTrue(lines[1].endswith(name+' "$@"'))
            self.assertEqual(rule.findtext('defaults/allow_active'), 'auth_admin')
            self.assertEqual(rule.findtext('defaults/allow_any'), 'no')
        self.assertEqual(seen, set(dispatch.WRITERS))

    def test_driver_absent_and_active_removal(self):
        with patch.object(system, 'graphics', return_value=[]), self.assertRaises(common.Error):
            system.driver_plan('install','nvidia')
        with patch.object(system, 'graphics', return_value=[{'fabricant':'nvidia','pilote':'nvidia'}]):
            with self.assertRaises(common.Error):
                system.driver_plan('remove','nvidia')

    def test_nvidia_install_from_nouveau_and_full_removal(self):
        gpu = [{'fabricant': 'nvidia', 'pilote': 'nouveau'}]
        with patch.object(system, 'graphics', return_value=gpu), patch.object(system, 'installed', return_value=''), \
                patch.object(system, 'available', return_value='x'), patch.object(system, 'bootable', return_value=['6.18.1_1', '6.12.1_1']):
            command, packages = system.driver_plan('install', 'nvidia')
        self.assertEqual(command, system.XBPS_INSTALL)
        self.assertIn('nvidia580', packages)
        gpu = [{'fabricant': 'nvidia', 'pilote': None}]
        with patch.object(system, 'graphics', return_value=gpu), patch.object(system, 'installed', side_effect=lambda p: p):
            command, packages = system.driver_plan('remove', 'nvidia')
        self.assertIn('nvidia580-dkms', packages)

    def test_savepoint_space_scales_with_system(self):
        with tempfile.TemporaryDirectory() as work:
            (Path(work)/'big').write_bytes(b'x' * 4096)
            self.assertGreaterEqual(savepoints.system_size(Path(work)), 4096)
        with patch.object(savepoints.shutil, 'disk_usage', return_value=type('U', (), {'free': 10})()), \
                self.assertRaises(common.Error):
            savepoints.check_space(Path('/'), 11)

    def test_limine_restore_without_entries_is_an_error(self):
        with tempfile.TemporaryDirectory() as work:
            conf, backup = Path(work)/'limine.conf', Path(work)/'backup'
            conf.write_text('timeout: 5\n')
            backup.write_text('timeout: 9\n')
            with patch.object(limine, 'config_path', return_value=conf), \
                    patch.object(limine, 'BACKUP', backup), self.assertRaises(common.Error):
                limine.restore()

    def test_dry_run_and_savepoint_precede_xbps(self):
        events = []
        with patch.object(system, 'preview', side_effect=lambda *a: events.append('plan') or 'install'),              patch.object(savepoints, 'create', side_effect=lambda *a: events.append('savepoint')),              patch.object(system, 'perform', side_effect=lambda *a: events.append(a[0])):
            system.transact(system.XBPS_INSTALL, ['linux6.18'], 'kernel')
        self.assertEqual(events, ['plan','savepoint',system.XBPS_INSTALL])

    def test_declined_savepoint_stops_xbps(self):
        with patch.object(system, 'preview', return_value='install'),              patch.object(savepoints, 'create', side_effect=common.Error('test')),              patch.object(system, 'perform') as runner:
            with self.assertRaises(common.Error):
                system.transact(system.XBPS_INSTALL,['linux6.18'],'kernel')
            runner.assert_not_called()


class SavepointTests(unittest.TestCase):
    def test_boot_backup_does_not_collect_other_systems(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)
            expected = ('boot/vmlinuz-A', 'boot/initramfs-A.img', 'efi/lesbin/limine.efi',
                        'efi/lesbin/limine.conf', 'boot-fat/limine/limine.conf')
            unexpected = ('efi/EFI/Microsoft/bootmgfw.efi', 'boot-fat/mint/limine.conf')
            for path in expected + unexpected:
                item = target/path
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_bytes(b'local-fixture')
            self.assertEqual(set(savepoints.boot_files(target)), set(expected))

    def test_ext4_copy_and_restore_with_real_rsync(self):
        with tempfile.TemporaryDirectory(dir='/2tb/anasoft/LesBin/0.15/build') as work:
            folder = Path(work)
            target = folder/'system-test'
            points = folder/'points'
            catalog = folder/'catalogue.json'
            fixtures = {
                'etc/os-release': b'VARIANT_ID=lesbin\n',
                'etc/test.conf': b'initial-value',
                'var/db/xbps/pkgdb-0.38.plist': b'initial-packages',
                'boot/vmlinuz-X': b'initial-kernel',
                'boot/initramfs-X.img': b'initial-initramfs',
                'efi/lesbin/limine.conf': b'initial',
                'efi/EFI/Microsoft/bootmgfw.efi': b'other-system',
                'home/test/private': 'user-data'.encode(),
            }
            for name, value in fixtures.items():
                file = target/name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(value)

            def mounts(path, *, exact=False):
                if Path(path) == target:
                    return {'uuid': 'test-racine', 'fstype': 'ext4'}
                if Path(path) == Path('/'):
                    return {'uuid': 'live', 'fstype': 'overlay'}
                return {}

            with patch.object(savepoints, 'POINTS', points), patch.object(savepoints, 'CATALOG', catalog),                  patch.object(savepoints, 'mount', side_effect=mounts),                  patch.object(savepoints, 'guard_mounts'),                  patch.object(savepoints, 'boot_layout', return_value={'boot':'test-fat','efi':'test-esp'}):
                identifier = savepoints.create('ext4 check', target)
                self.assertEqual(savepoints.catalogue()[0]['id'], identifier)
                (target/'etc/test.conf').write_bytes(b'changed')
                (target/'boot/vmlinuz-X').write_bytes(b'new-kernel')
                (target/'boot/vmlinuz-Y').write_bytes('newer'.encode())
                (target/'home/test/private').write_bytes('personal-kept'.encode())
                (target/'efi/EFI/Microsoft/bootmgfw.efi').write_bytes('loader-kept'.encode())
                savepoints.restore(target, savepoints.point(identifier))
                self.assertEqual((target/'etc/test.conf').read_bytes(), fixtures['etc/test.conf'])
                self.assertEqual((target/'boot/vmlinuz-X').read_bytes(), fixtures['boot/vmlinuz-X'])
                self.assertFalse((target/'boot/vmlinuz-Y').exists())
                self.assertEqual((target/'home/test/private').read_bytes(), 'personal-kept'.encode())
                self.assertEqual((target/'efi/EFI/Microsoft/bootmgfw.efi').read_bytes(), 'loader-kept'.encode())
                savepoints.retain(1)
                savepoints.remove(identifier)
                self.assertEqual(savepoints.catalogue(), [])

    def test_unsafe_id_refused_before_lookup(self):
        for bad in ('..','../../etc', '/root', '20260101T222222Z-abcd123x'):
            with self.assertRaises(common.Error):
                savepoints.point(bad)


class GamingTests(unittest.TestCase):
    def test_profile_only_constructs_allowed_command(self):
        with patch.object(gaming.shutil, 'which', return_value='/usr/bin/tool'):
            self.assertEqual(gaming.settings('windowed',True,True,1280,720)['steam'],
                             'gamemoderun gamescope -W 1280 -H 720 -- %command%')
            self.assertEqual(gaming.settings('standard',False,False,1280,720)['steam'], '%command%')
        for bad in ('12;sh', 2, True):
            with self.assertRaises(common.Error):
                gaming.settings('game',False,False,bad,720)

    def test_import_official_sha512_format(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_DATA_HOME': folder}):
            src = Path(folder)/'archive.tar.gz'
            version = 'GE-Proton11-17-x86_64'
            with tarfile.open(src, 'w:gz') as archive:
                for name in ('compatibilitytool.vdf', 'proton'):
                    member = tarfile.TarInfo(f'{version}/{name}')
                    member.size = 3
                    archive.addfile(member, io.BytesIO(b'doc'))
            digest = hashlib.sha512(src.read_bytes()).hexdigest()
            self.assertEqual(gaming.import_proton(src, f'{digest} archive.tar.gz'), version)
            self.assertTrue((gaming.proton_directory()/version/'proton').is_file())
            with self.assertRaises(common.Error):
                gaming.import_proton(src, digest)

    def test_refuses_bad_proton_sha(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_DATA_HOME': folder}):
            src = Path(folder)/'archive.tar.gz'
            src.write_bytes(b'archive')
            with self.assertRaisesRegex(common.Error,'[Cc]hecksum'):
                gaming.import_proton(src,'0'*64)


if __name__ == '__main__':
    unittest.main()
