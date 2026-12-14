"""Local packages that no repository updates: Waterfox (rebuilt from the vendor archive) and Conky Manager 2."""
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

from common import ENV, PRIVATE, STATE, Error, atomic_json, event, json_file, output
import savepoints
import system

STATE_FILE = STATE / 'extras.json'
LOCAL_REPO = STATE / 'localrepo'
VERSION = re.compile(r'[0-9]+(\.[0-9]+){1,3}\Z')
HASH = re.compile(r'[0-9a-f]{7}\Z')
CONKY_PINNED = 'e718518'  # commit built by build-extras.sh
INSTALLED = STATE / 'extras-installed.json'  # upstream commit of what we built ourselves
BUILD_DEPS = ('vala', 'pkg-config', 'gcc', 'gettext', 'glib-devel', 'gtk+3-devel', 'libgee-devel', 'json-glib-devel')
VALAC_FILES = ('AboutWindow.vala', 'GeneratePreviewWindow.vala', 'Main.vala', 'MainWindow.vala', 'SettingsWindow.vala',
               'DonationWindow.vala', 'EditThemeWindow.vala', 'Utility.vala', 'EditWidgetWindow.vala')
# shortcut: Waterfox publishes no checksum, so trust is HTTPS to its CDN plus the SHA-512 shown in the log; upgrade if a digest appears.


def fetch_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'lesbin-update-manager'})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def number(version):
    return tuple(int(x) for x in version.split('_')[0].split('.'))


def installed_version(name):
    pkgver = system.installed(name)
    return pkgver.rpartition('-')[2] if pkgver else ''


def conky_commit():
    return json_file(INSTALLED, {}).get('conky-manager2', CONKY_PINNED)


def check():
    """Ask the upstream projects for their latest version (network); returns the rows to offer."""
    rows = []
    if installed_version('waterfox'):
        tag = fetch_json('https://api.github.com/repos/BrowserWorks/Waterfox/releases/latest')['tag_name'].lstrip('v')
        if not VERSION.fullmatch(tag):
            raise Error('Unexpected Waterfox version: ' + tag)
        rows.append({'nom': 'waterfox', 'version': tag, 'action': 'update'})
    if installed_version('conky-manager2'):
        head = fetch_json('https://api.github.com/repos/zcot/conky-manager2/commits?per_page=1')[0]
        sha, day = head['sha'], head['commit']['committer']['date'][:10].replace('-', '')
        if re.fullmatch(r'[0-9a-f]{40}', sha) and day.isdigit() and sha[:7] != conky_commit():
            rows.append({'nom': 'conky-manager2', 'version': '2.7.' + day, 'commit': sha, 'action': 'update'})
    atomic_json(STATE_FILE, {'date': int(time.time()), 'rows': rows})
    return rows


def load():
    """Rows from the last check, minus what is already up to date."""
    rows = []
    for row in json_file(STATE_FILE, {}).get('rows', []):
        old = installed_version(row['nom'])
        if not old:
            continue
        if row['nom'] == 'conky-manager2':
            if row.get('commit', '')[:7] == conky_commit():
                continue
        elif row['action'] == 'update' and number(old) >= number(row['version']):
            continue
        rows.append({**row, 'ancienne': old, 'catégorie': 'local', 'dépôt': 'upstream', 'taille': 0})
    return rows


def waterfox(version, saved):
    if not VERSION.fullmatch(version):
        raise Error('Invalid Waterfox version.')
    depends = system.output(system.XBPS_QUERY, '-p', 'run_depends', 'waterfox').stdout.split()
    desktop = Path('/usr/share/applications/waterfox.desktop')
    if not depends or not desktop.is_file():
        raise Error('The installed Waterfox package is incomplete.')
    url = f'https://cdn.waterfox.com/waterfox/releases/{version}/Linux_x86_64/waterfox-{version}.tar.bz2'
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRIVATE) as work:
        work = Path(work)
        digest = hashlib.sha512()
        event('Downloading ' + url)
        with urllib.request.urlopen(url, timeout=60) as source, (work/'w.tar.bz2').open('wb') as target:
            for chunk in iter(lambda: source.read(1 << 20), b''):
                digest.update(chunk)
                target.write(chunk)
        event('SHA-512 ' + digest.hexdigest())
        root = work/'wf'
        (root/'usr/lib').mkdir(parents=True)
        with tarfile.open(work/'w.tar.bz2') as archive:
            archive.extractall(root/'usr/lib', filter='data')
        binary = root/'usr/lib/waterfox/waterfox'
        if not binary.is_file():
            raise Error('The Waterfox archive has an unexpected layout.')
        (root/'usr/bin').mkdir()
        (root/'usr/bin/waterfox').symlink_to('../lib/waterfox/waterfox')
        (root/'usr/share/applications').mkdir(parents=True)
        shutil.copy2(desktop, root/'usr/share/applications')
        for size in (16, 32, 48, 64, 128):
            icon = root/f'usr/lib/waterfox/browser/chrome/icons/default/default{size}.png'
            if icon.is_file():
                target = root/f'usr/share/icons/hicolor/{size}x{size}/apps/waterfox.png'
                target.parent.mkdir(parents=True)
                shutil.copy2(icon, target)
        output('/usr/bin/chmod', '-R', 'u=rwX,go=rX', root)
        shutil.rmtree(LOCAL_REPO, ignore_errors=True)
        LOCAL_REPO.mkdir(mode=0o755)
        subprocess.run(['/usr/bin/xbps-create', '-A', 'x86_64', '-n', f'waterfox-{version}_1',
                        '-s', 'Waterfox web browser (local package)', '-m', 'local build', '-l', 'MPL-2.0',
                        '-H', 'https://www.waterfox.com', '-D', ' '.join(depends), root],
                       cwd=LOCAL_REPO, env=ENV, check=True, capture_output=True, text=True)
    output('/usr/bin/xbps-rindex', '-a', *LOCAL_REPO.glob('*.xbps'))
    args = ['-R', LOCAL_REPO, '-u', 'waterfox']
    system.preview(system.XBPS_INSTALL, *args)
    if not saved:
        savepoints.create('Before updating waterfox')
    system.perform(system.XBPS_INSTALL, '-y', *args)
    event('Waterfox updated. Restart it to use the new version.')


def install_missing(packages, saved):
    """Install build tools on demand; the savepoint is taken first when none exists yet."""
    missing = [p for p in packages if not system.installed(p)]
    if not missing:
        return saved
    if any(not system.available(p) for p in missing):
        raise Error('Build tools unavailable in the active repositories: ' + ' '.join(missing))
    system.preview(system.XBPS_INSTALL, *missing)
    if not saved:
        savepoints.create('Before building conky-manager2')
    system.perform(system.XBPS_INSTALL, '-y', *missing)
    return True


def conky(row, saved):
    sha, version = row['commit'], row['version']
    if not re.fullmatch(r'[0-9a-f]{40}', sha) or not VERSION.fullmatch(version):
        raise Error('Invalid Conky Manager 2 version.')
    depends = output(system.XBPS_QUERY, '-p', 'run_depends', 'conky-manager2').stdout.split()
    if not depends:
        raise Error('The installed Conky Manager 2 package is incomplete.')
    saved = install_missing(BUILD_DEPS, saved)
    url = f'https://codeload.github.com/zcot/conky-manager2/tar.gz/{sha}'
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PRIVATE) as work:
        work = Path(work)
        digest = hashlib.sha256()
        event('Downloading ' + url)
        with urllib.request.urlopen(url, timeout=60) as source, (work/'c.tar.gz').open('wb') as target:
            for chunk in iter(lambda: source.read(1 << 20), b''):
                digest.update(chunk)
                target.write(chunk)
        event('SHA-256 ' + digest.hexdigest())
        with tarfile.open(work/'c.tar.gz') as archive:
            archive.extractall(work/'src', filter='data')
        top = [p for p in (work/'src').iterdir() if p.is_dir()]
        if len(top) != 1 or not (top[0]/'src/Main.vala').is_file():
            raise Error('The Conky Manager 2 archive has an unexpected layout.')
        top = top[0]
        build = subprocess.run(['/usr/bin/valac', '-X', '-w', '-X', '-std=gnu11', '-X', '-fpermissive',
                                '-X', '-DGETTEXT_PACKAGE="conky-manager2"', '-X', '-lm', *VALAC_FILES,
                                '-o', 'conky-manager2', '--pkg', 'glib-2.0', '--pkg', 'gio-unix-2.0', '--pkg', 'posix',
                                '--pkg', 'gtk+-3.0', '--pkg', 'gee-0.8', '--pkg', 'json-glib-1.0'],
                               cwd=top/'src', env=ENV, capture_output=True, text=True, timeout=1800)
        if build.returncode:
            raise Error('valac failed: ' + (build.stderr or build.stdout).strip()[-600:])
        root = work/'cm'
        (root/'usr/bin').mkdir(parents=True)
        shutil.copy2(top/'src/conky-manager2', root/'usr/bin/conky-manager2')
        for source, target in (('src/conky-manager2.desktop', 'usr/share/applications'), ('COPYING', 'usr/share/licenses/conky-manager2')):
            (root/target).mkdir(parents=True, exist_ok=True)
            shutil.copy2(top/source, root/target)
        (root/'usr/bin/7za').symlink_to('7zip')  # Void names it 7zip
        if (top/'src/share').is_dir():
            shutil.copytree(top/'src/share', root/'usr/share', dirs_exist_ok=True)
        for po in sorted((top/'po').glob('*.po')):
            folder = root/f'usr/share/locale/{po.stem}/LC_MESSAGES'
            folder.mkdir(parents=True)
            if subprocess.run(['/usr/bin/msgfmt', '-o', str(folder/'conky-manager2.mo'), str(po)], env=ENV).returncode:
                shutil.rmtree(folder.parent)
        output('/usr/bin/chmod', '-R', 'u=rwX,go=rX', root)
        shutil.rmtree(LOCAL_REPO, ignore_errors=True)
        LOCAL_REPO.mkdir(mode=0o755)
        subprocess.run(['/usr/bin/xbps-create', '-A', 'x86_64', '-n', f'conky-manager2-{version}_1',
                        '-s', 'Conky theme manager (local build)', '-m', 'local build', '-l', 'GPL-3.0-only',
                        '-H', 'https://github.com/zcot/conky-manager2', '-D', ' '.join(depends), root],
                       cwd=LOCAL_REPO, env=ENV, check=True, capture_output=True, text=True)
    output('/usr/bin/xbps-rindex', '-a', *LOCAL_REPO.glob('*.xbps'))
    args = ['-R', LOCAL_REPO, '-u', 'conky-manager2']
    system.preview(system.XBPS_INSTALL, *args)
    if not saved:
        savepoints.create('Before updating conky-manager2')
    system.perform(system.XBPS_INSTALL, '-y', *args)
    atomic_json(INSTALLED, {**json_file(INSTALLED, {}), 'conky-manager2': sha[:7]})
    event('Conky Manager 2 updated.')


def update(row, saved):
    if row['nom'] == 'waterfox':
        waterfox(row['version'], saved)
    elif row['nom'] == 'conky-manager2':
        conky(row, saved)
    else:
        raise Error('No automatic update for ' + row['nom'])
