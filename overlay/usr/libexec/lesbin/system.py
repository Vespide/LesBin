"""Inventaire et transactions XBPS pour les noyaux et les GPU."""
import json
import os
import re
from pathlib import Path

from common import BOOT_STATUS, Error, LINUX, event, json_file, mount, output, perform
import savepoints

XBPS_QUERY = '/usr/bin/xbps-query'
XBPS_INSTALL = '/usr/bin/xbps-install'
XBPS_REMOVE = '/usr/bin/xbps-remove'

DRIVERS = {
    'amd': ('mesa-dri', 'mesa-vulkan-radeon', 'mesa-dri-32bit', 'mesa-vulkan-radeon-32bit'),
    'intel': ('mesa-dri', 'mesa-vulkan-intel', 'mesa-dri-32bit', 'mesa-vulkan-intel-32bit'),
    'nvidia': ('nvidia580', 'nvidia580-libs-32bit'),
}
VENDOR = {'0x1002': 'amd', '0x8086': 'intel', '0x10de': 'nvidia'}


def available(name):
    result = output(XBPS_QUERY, '-R', '-p', 'pkgver', name, check=False)
    return result.stdout.strip() if result.returncode == 0 else ''


def installed(name):
    result = output(XBPS_QUERY, '-p', 'pkgver', name, check=False)
    return result.stdout.strip() if result.returncode == 0 else ''


def family(release):
    match = re.match(r'^([0-9]+\.[0-9]+)\.', release)
    return f'linux{match[1]}' if match else ''


def bootable(boot=Path('/boot')):
    if os.geteuid() and not os.access(boot, os.R_OK | os.X_OK):
        if not mount(boot, exact=True):
            return []
        return json_file(BOOT_STATUS, {}).get('amorçables', [])
    found = []
    for path in boot.glob('vmlinuz-*'):
        release = path.name.removeprefix('vmlinuz-')
        if path.is_file() and path.stat().st_size and (boot/f'initramfs-{release}.img').is_file():
            if (boot/f'initramfs-{release}.img').stat().st_size and (Path('/usr/lib/modules')/release).is_dir():
                found.append(release)
    return sorted(found)


def kernel_inventory():
    local = output(XBPS_QUERY, '-l').stdout.splitlines()
    remote = output(XBPS_QUERY, '-R', '--regex', '-s', r'^linux[0-9]+\.[0-9]+-[0-9]', check=False)
    names = {family(os.uname().release)} | {family(release) for release in bootable()}
    for line in [*local, *remote.stdout.splitlines()]:
        fields = line.split()
        if len(fields) >= 2:
            name = fields[1].split('-', 1)[0]
            if LINUX.fullmatch(name):
                names.add(name)
    return {'actif': os.uname().release, 'amorçables': bootable(),
            'noyaux': [{'nom': name, 'installé': installed(name), 'disponible': available(name),
                        'headers': installed(name+'-headers')} for name in sorted(names) if name]}


def preview(command, *args):
    result = output(command, '-n', *args, check=False)
    if result.returncode:
        raise Error((result.stderr or result.stdout).strip() or 'XBPS a refusé la transaction.')
    if result.stdout.strip():
        event(result.stdout.strip())
    return result.stdout


def transact(command, packages, description):
    plan = preview(command, *packages)
    if not plan.strip():
        event('Aucun changement prévu.')
        return
    savepoints.create(description)
    perform(command, '-y', *packages)


def kernel_guard(name, releases, active):
    running = family(active)
    if name == running:
        raise Error('Le noyau actif est protégé.')
    if not set(family(item) for item in releases) - {name}:
        raise Error('Dernier noyau amorçable protégé.')


def kernel(action, name, headers=False):
    if not LINUX.fullmatch(name):
        raise Error('Sélectionner un paquet de noyau versionné.')
    if action == 'install':
        if not available(name):
            raise Error('Noyau indisponible dans les dépôts XBPS actifs.')
        packages = [name]
        if headers or any(installed(p) for p in ('nvidia580-dkms', 'dkms')):
            if not available(name+'-headers'):
                raise Error('Headers introuvables dans les dépôts actifs.')
            packages.append(name+'-headers')
        transact(XBPS_INSTALL, packages, 'Avant installation ' + name)
        verified = [x for x in bootable() if family(x) == name]
        if not verified:
            raise Error('XBPS a terminé mais le couple noyau/initramfs doit être vérifié.')
        if installed('nvidia580-dkms'):
            status = output('/usr/bin/dkms', 'status', check=False)
            if not any(release in line and 'nvidia' in line and 'installed' in line
                       for release in verified for line in status.stdout.splitlines()):
                raise Error('NVIDIA DKMS non vérifié pour ce noyau. Démarrer avec le noyau de secours.')
        event('Noyau et initramfs présents : ' + ', '.join(verified))
    elif action == 'remove':
        kernel_guard(name, bootable(), os.uname().release)
        if not installed(name):
            raise Error('Ce noyau est absent.')
        packages = [name]
        if installed(name+'-headers'):
            packages.append(name+'-headers')
        transact(XBPS_REMOVE, packages, 'Avant suppression ' + name)
    else:
        raise Error('Opération noyau inconnue.')


def graphics():
    devices = []
    for device in sorted(Path('/sys/bus/pci/devices').glob('*')):
        try:
            if not (device/'class').read_text().strip().startswith('0x03'):
                continue
            vendor = (device/'vendor').read_text().strip()
            driver = (device/'driver').resolve().name if (device/'driver').is_symlink() else None
            devices.append({'pci': device.name, 'fabricant': VENDOR.get(vendor, vendor),
                            'id': (device/'device').read_text().strip(), 'pilote': driver})
        except (FileNotFoundError, PermissionError):
            continue
    return devices


def driver_inventory():
    devices = graphics()
    return {'périphériques': devices, 'pilotes': {vendor: [
        {'paquet': pkg, 'installé': installed(pkg), 'disponible': available(pkg)}
        for pkg in packages] for vendor, packages in DRIVERS.items()
        if any(device['fabricant'] == vendor for device in devices)},
        'dkms': output('/usr/bin/dkms', 'status', check=False).stdout if Path('/usr/bin/dkms').exists() else '',
        'icd': sorted(p.name for p in Path('/usr/share/vulkan/icd.d').glob('*.json')),
        'chargeurs': {p: installed(p) for p in ('vulkan-loader','vulkan-loader-32bit','libglvnd','libglvnd-32bit')},
        'noyaux_amorçables': bootable()}


def driver_plan(action, vendor):
    if vendor not in DRIVERS or not any(gpu['fabricant'] == vendor for gpu in graphics()):
        raise Error('Le matériel PCI correspondant est absent.')
    packages = list(DRIVERS[vendor])
    if action == 'remove':
        if vendor != 'nvidia':
            raise Error('Les bibliothèques Mesa partagées sont protégées.')
        if any(gpu['pilote'] == 'nvidia' for gpu in graphics()):
            raise Error('Le pilote NVIDIA actif est protégé. Démarrer d’abord en mode de secours.')
        return XBPS_REMOVE, [p for p in packages if installed(p)]
    if action != 'install':
        raise Error('Opération pilote inconnue.')
    if vendor == 'nvidia':
        for branch in ('nvidia470', 'nvidia390', 'nvidia580-open', 'nvidia', 'nvidia-open'):
            if installed(branch):
                raise Error(f'Pilote concurrent installé : {branch}.')
        if not any(gpu['pilote'] == 'nvidia' for gpu in graphics()):
            raise Error('Compatibilité NVIDIA 580 à confirmer sur ce PCI avant remplacement.')
        if len(bootable()) < 2:
            raise Error('Conserver un deuxième noyau amorçable avant de mettre à jour le pilote.')
        packages.extend(family(release)+'-headers' for release in bootable())
    packages = list(dict.fromkeys(packages))
    if any(not available(pkg) for pkg in packages):
        raise Error('Certains paquets du pilote sont indisponibles dans les dépôts actifs.')
    return XBPS_INSTALL, packages


def driver(action, vendor):
    command, packages = driver_plan(action, vendor)
    if packages:
        transact(command, packages, 'Avant modification du pilote ' + vendor)
    event(json.dumps(driver_inventory(), ensure_ascii=False))
