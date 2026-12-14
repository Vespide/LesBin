"""Update Manager: list, refresh and apply XBPS updates behind a savepoint."""
import os
import re
from pathlib import Path

from common import Error, event, output
import extras
import system

# shortcut: no per-package selection; Void does not support partial upgrades, so it is all or nothing.
KERNEL = re.compile(r'linux([0-9]+\.[0-9]+)?(-headers|-dbg)?\Z')


def split(pkgver):
    name, _, version = pkgver.rpartition('-')
    return name, version


def category(name):
    if name == 'xbps':
        return 'xbps'
    if KERNEL.fullmatch(name):
        return 'kernel'
    if name.startswith(('nvidia', 'mesa', 'vulkan')):
        return 'driver'
    return 'system'


def pending():
    """Updates and new dependencies of `xbps-install -un`, from the last synchronised repositories."""
    result = output(system.XBPS_INSTALL, '-un', check=False)
    if result.returncode:
        raise Error((result.stderr or result.stdout).strip() or 'XBPS cannot compute the update.')
    old = {}
    for line in output(system.XBPS_QUERY, '-l').stdout.splitlines():
        fields = line.split()
        if len(fields) >= 2:
            name, version = split(fields[1])
            old[name] = version
    rows = []
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) < 6 or fields[1] not in ('update', 'install'):
            continue
        name, version = split(fields[0])
        rows.append({'nom': name, 'version': version, 'ancienne': old.get(name, ''),
                     'action': fields[1], 'catégorie': category(name), 'dépôt': fields[3],
                     'taille': int(fields[5])})
    return rows


def last_sync():
    stamps = [p.stat().st_mtime for p in Path('/var/db/xbps').glob('*/*-repodata')]
    return int(max(stamps)) if stamps else 0


def reboot_needed():
    return not (Path('/usr/lib/modules')/os.uname().release).is_dir()


def inventory():
    rows = pending() + extras.load()
    return {'mises_à_jour': rows, 'total': len(rows), 'téléchargement': sum(r['taille'] for r in rows),
            'synchronisé': last_sync(), 'noyau_actif': os.uname().release, 'redémarrage': reboot_needed()}


def refresh():
    system.perform(system.XBPS_INSTALL, '-S')
    event('Repositories synchronised.')
    try:
        extras.check()
        event('Local packages checked.')
    except (Error, OSError, ValueError, KeyError, IndexError) as exc:  # offline or API limit must not fail the refresh
        event(f'Warning: local packages not checked ({exc}).')


def apply():
    rows = pending()
    local = extras.load()
    if not rows and not local:
        event('The system is up to date.')
        return
    description = f'Before updating {len(rows)} packages'
    if not rows:
        pass
    elif any(r['nom'] == 'xbps' for r in rows):
        # XBPS refuses a full upgrade until it has updated itself; one savepoint covers both steps.
        system.transact(system.XBPS_INSTALL, ['-u', 'xbps'], description)
        system.preview(system.XBPS_INSTALL, '-u')
        system.perform(system.XBPS_INSTALL, '-y', '-u')
    else:
        system.transact(system.XBPS_INSTALL, ['-u'], description)
    saved = bool(rows)  # one savepoint per run
    for row in local:
        extras.update(row, saved)
        saved = True
    if 'VARIANT_ID=lesbin' not in Path('/etc/os-release').read_text():
        raise Error('The LesBin identity was overwritten by the update. Restore the savepoint.')
    if not system.bootable():
        raise Error('No bootable kernel after the update. Restore the savepoint.')
    if system.installed('nvidia580-dkms'):
        status = output('/usr/bin/dkms', 'status', check=False).stdout
        for release in system.bootable():
            if not any(release in line and 'nvidia' in line and 'installed' in line for line in status.splitlines()):
                event(f'Warning: NVIDIA DKMS not verified for kernel {release}.')
    if reboot_needed() or any(r['catégorie'] == 'kernel' for r in rows):
        event('Reboot recommended to use the new kernel.')
