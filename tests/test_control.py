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
import debs
import dispatch
import extras
import gaming
import limine_control as limine
import savepoints
import system
import updates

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


class UpdatesTests(unittest.TestCase):
    ROWS = [{'nom': 'linux6.18', 'catégorie': 'kernel'}, {'nom': 'xbps', 'catégorie': 'xbps'}]

    def test_classification_and_parsing(self):
        for name, expected in (('xbps', 'xbps'), ('linux6.18', 'kernel'), ('linux6.18-headers', 'kernel'),
                               ('linux-firmware', 'system'), ('nvidia580-dkms', 'driver'), ('mesa-dri', 'driver')):
            self.assertEqual(updates.category(name), expected)
        plan = 'sqlite-3.55.0_1 update x86_64 https://r/current 3834739 1317775\n' \
               'newdep-1.0_1 install x86_64 https://r/current 10 5\nnoise line\n'
        installed = ' '.join(['ii', 'sqlite-3.54.0_1', 'desc'])
        results = [type('R', (), {'returncode': 0, 'stdout': plan, 'stderr': ''})(),
                   type('R', (), {'returncode': 0, 'stdout': installed, 'stderr': ''})()]
        with patch.object(updates, 'output', side_effect=results):
            rows = updates.pending()
        self.assertEqual([(r['nom'], r['ancienne'], r['version']) for r in rows],
                         [('sqlite', '3.54.0_1', '3.55.0_1'), ('newdep', '', '1.0_1')])

    def test_xbps_updates_first_with_one_savepoint(self):
        events = []
        with patch.object(updates, 'pending', return_value=self.ROWS), \
                patch.object(system, 'preview', side_effect=lambda *a: events.append(('plan', a)) or 'x'), \
                patch.object(savepoints, 'create', side_effect=lambda *a: events.append('savepoint')), \
                patch.object(system, 'perform', side_effect=lambda *a: events.append(a)), \
                patch.object(system, 'bootable', return_value=['6.18.1_1']), \
                patch.object(system, 'installed', return_value=''), \
                patch.object(updates, 'reboot_needed', return_value=False), \
                patch.object(updates, 'Path') as path:
            path.return_value.read_text.return_value = 'VARIANT_ID=lesbin'
            updates.apply()
        self.assertEqual(events.count('savepoint'), 1)
        self.assertEqual([e for e in events if isinstance(e, tuple) and e[0] != 'plan'],
                         [(system.XBPS_INSTALL, '-y', '-u', 'xbps'), (system.XBPS_INSTALL, '-y', '-u')])

    def test_lost_identity_or_kernel_is_an_error(self):
        for text, boots in (('VARIANT_ID=other', ['6.18.1_1']), ('VARIANT_ID=lesbin', [])):
            with patch.object(updates, 'pending', return_value=self.ROWS[:1]), \
                    patch.object(system, 'transact'), patch.object(system, 'bootable', return_value=boots), \
                    patch.object(updates, 'Path') as path:
                path.return_value.read_text.return_value = text
                with self.assertRaises(common.Error):
                    updates.apply()


class LocalAndDebTests(unittest.TestCase):
    def test_extras_offer_only_newer_versions(self):
        with tempfile.TemporaryDirectory() as work:
            state = Path(work)/'extras.json'
            with patch.object(extras, 'STATE_FILE', state), patch.object(extras, 'installed_version', return_value='6.7.9_1'), \
                    patch.object(extras, 'fetch_json', side_effect=[{'tag_name': '6.7.10'}, [{'sha': 'e718518' + '0' * 33, 'commit': {'committer': {'date': '2025-07-16T21:24:41Z'}}}]]):
                self.assertEqual(extras.check(), [{'nom': 'waterfox', 'version': '6.7.10', 'action': 'update'}])
                self.assertEqual(extras.load()[0]['ancienne'], '6.7.9_1')
            with patch.object(extras, 'STATE_FILE', state), patch.object(extras, 'installed_version', return_value='6.7.10_1'):
                self.assertEqual(extras.load(), [])

    def test_extras_refuse_a_bad_version_before_any_download(self):
        with patch.object(extras.urllib.request, 'urlopen') as opener:
            with self.assertRaises(common.Error):
                extras.waterfox('6.7/../x', True)
            opener.assert_not_called()

    def test_deb_upgradable_parsing(self):
        out = 'Listing...\ncurl/noble-updates 8.5.0-2ubuntu10.7 amd64 [upgradable from: 8.5.0-2ubuntu10.6]\n'
        with patch.object(debs, 'run', return_value=type('R', (), {'returncode': 0, 'stdout': out})()):
            rows = debs.check()['mises_à_jour']
        self.assertEqual([(r['nom'], r['ancienne'], r['version']) for r in rows],
                         [('curl', '8.5.0-2ubuntu10.6', '8.5.0-2ubuntu10.7')])

    def test_only_one_savepoint_when_local_follows_xbps(self):
        local = [{'nom': 'waterfox', 'version': '6.7.10', 'action': 'update', 'catégorie': 'local'}]
        calls = []
        with patch.object(updates, 'pending', return_value=[{'nom': 'sqlite', 'catégorie': 'system'}]), \
                patch.object(updates.extras, 'load', return_value=local), \
                patch.object(updates.extras, 'update', side_effect=lambda row, saved: calls.append(saved)), \
                patch.object(system, 'transact'), patch.object(system, 'bootable', return_value=['6.18.1_1']), \
                patch.object(system, 'installed', return_value=''), patch.object(updates, 'reboot_needed', return_value=False), \
                patch.object(updates, 'Path') as path:
            path.return_value.read_text.return_value = 'VARIANT_ID=lesbin'
            updates.apply()
        self.assertEqual(calls, [True])


class ConkyUpdateTests(unittest.TestCase):
    HEAD = [{'sha': 'abcdef1' + '0' * 33, 'commit': {'committer': {'date': '2026-01-02T10:00:00Z'}}}]

    def test_new_commit_is_offered_with_a_dated_version_then_cleared(self):
        with tempfile.TemporaryDirectory() as work:
            state, built = Path(work)/'extras.json', Path(work)/'installed.json'
            with patch.object(extras, 'STATE_FILE', state), patch.object(extras, 'INSTALLED', built), \
                    patch.object(extras, 'installed_version', side_effect=lambda n: '2.7_1' if n == 'conky-manager2' else ''), \
                    patch.object(extras, 'fetch_json', return_value=self.HEAD):
                row = extras.check()[0]
                self.assertEqual((row['nom'], row['version'], row['action']), ('conky-manager2', '2.7.20260102', 'update'))
                self.assertEqual(len(extras.load()), 1)
                built.write_text('{"conky-manager2": "abcdef1"}')
                self.assertEqual(extras.load(), [])

    def test_bad_commit_refused_before_any_download(self):
        with patch.object(extras.urllib.request, 'urlopen') as opener, patch.object(extras, 'output'):
            with self.assertRaises(common.Error):
                extras.conky({'commit': '../x', 'version': '2.7.20260102'}, True)
            opener.assert_not_called()

    def test_build_tools_are_installed_once_with_a_savepoint(self):
        events = []
        with patch.object(system, 'installed', side_effect=lambda p: '' if p == 'vala' else p), \
                patch.object(system, 'available', return_value='x'), \
                patch.object(system, 'preview'), patch.object(savepoints, 'create', side_effect=lambda *a: events.append('sp')), \
                patch.object(system, 'perform', side_effect=lambda *a: events.append(a)):
            self.assertTrue(extras.install_missing(extras.BUILD_DEPS, False))
        self.assertEqual(events, ['sp', (system.XBPS_INSTALL, '-y', 'vala')])
