"""Points de restauration du système et des fichiers d'amorçage LesBin."""
import hashlib
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from common import CATALOG, PRIVATE, Error, atomic_json, event, json_file, mount, output, perform

POINTS = PRIVATE / 'points'
IDENTIFIER = re.compile(r'[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}\Z')
RSYNC = '/usr/bin/rsync'
# Le dossier personnel, les caches et les montages d'exécution n'appartiennent pas au point système.
EXCLUDED = ('/home/***', '/root/***', '/boot/***', '/efi/***', '/boot-fat/***', '/dev/***', '/proc/***',
            '/sys/***', '/run/***', '/tmp/***', '/mnt/***', '/media/***',
            '/var/lib/lesbin-control/***', '/var/cache/***')
BOOT_EFI = ('EFI/lesbin', 'EFI/limine', 'lesbin', 'limine')


def catalogue():
    return json_file(CATALOG, [])


def point(identifier):
    if not IDENTIFIER.fullmatch(identifier):
        raise Error('Identifiant de restauration invalide.')
    result = POINTS / identifier
    if not result.is_dir() or result.is_symlink() or not (result / 'point.json').is_file():
        raise Error('Point de restauration introuvable.')
    return result


def fsid(settings):
    value = settings.get('uuid')
    if not value:
        raise Error('Le volume doit avoir un UUID vérifiable.')
    return value


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def boot_layout(target):
    volumes = {}
    for location in ('boot', 'boot/efi', 'efi', 'boot-fat'):
        if (info := mount(target/location, exact=True)):
            if info.get('fstype') not in ('vfat', 'msdos'):
                raise Error(f'Le volume de démarrage {location} a un format inattendu.')
            volumes[location] = fsid(info)
    if 'boot' not in volumes:
        raise Error('Le volume /boot LesBin doit être monté séparément.')
    return volumes


def boot_files(target):
    found = {}
    boot = target / 'boot'
    for pattern in ('vmlinuz-*', 'initramfs-*.img', 'limine.conf'):
        found.update({str(f.relative_to(target)): f for f in boot.glob(pattern)
                      if f.is_file() and not f.is_symlink()})
    for base in (boot, boot/'efi', target/'efi', target/'boot-fat'):
        for sub in BOOT_EFI:
            for file in (base / sub).rglob('*'):
                if file.is_file() and not file.is_symlink():
                    found[str(file.relative_to(target))] = file
    return dict(sorted(found.items()))


def boot_fingerprint(target):
    return {rel: file_hash(file) for rel, file in boot_files(target).items()}


def package_db(target):
    paths = sorted((target / 'var/db/xbps').glob('pkgdb-*.plist'))
    if len(paths) != 1:
        raise Error('Base XBPS vérifiable introuvable.')
    return paths[0]


def check_space(path, minimum):
    if shutil.disk_usage(path).free < minimum:
        raise Error('Espace libre insuffisant pour le point de restauration.')


def guard_mounts(target):
    result = output('/usr/bin/findmnt', '-J', '-R', '-M', target, '-o', 'TARGET,UUID', check=False)
    if result.returncode:
        raise Error('Impossible de vérifier les montages du système.')
    node = json.loads(result.stdout)['filesystems'][0]
    for child in node.get('children', []):
        rel = Path(child['target']).relative_to(target)
        if rel.parts[0] not in ('home', 'root', 'boot', 'efi', 'boot-fat', 'dev', 'proc', 'sys', 'run', 'tmp', 'mnt', 'media'):
            raise Error(f'Montage système séparé hors périmètre : {rel}')


def create(label, target=Path('/')):
    if not 1 <= len(label) <= 80 or not label.isprintable():
        raise Error('Libellé invalide (1 à 80 caractères imprimables).')
    guard_mounts(target)
    root = mount(target, exact=True)
    root_uuid = fsid(root)
    fs = root.get('fstype')
    if fs not in ('ext4', 'btrfs'):
        raise Error('Système de fichiers non pris en charge.')
    volumes = boot_layout(target)
    before = boot_fingerprint(target)
    if not any(path.startswith('boot/vmlinuz-') for path in before):
        raise Error('Aucun noyau dans /boot.')
    pkg_hash = file_hash(package_db(target))
    POINTS.mkdir(mode=0o700, exist_ok=True)
    check_space(POINTS, 512 * 1024**2)
    if fs == 'btrfs' and mount(POINTS).get('uuid') != root_uuid:
        raise Error('Les snapshots doivent résider sur le même volume Btrfs que la racine.')
    now = datetime.now(timezone.utc)
    identifier = now.strftime('%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:8]
    directory = POINTS / identifier
    directory.mkdir(mode=0o700)
    try:
        if fs == 'btrfs':
            perform('/usr/bin/btrfs', 'subvolume', 'snapshot', '-r', target, directory/'root')
        else:
            (directory/'root').mkdir(mode=0o700)
            perform(RSYNC, '-aHAXx', '--numeric-ids', *[f'--exclude={item}' for item in EXCLUDED],
                    str(target).rstrip('/') + '/', str(directory/'root') + '/')
        for rel, file in boot_files(target).items():
            dest = directory / 'boot' / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
            if file_hash(dest) != before.get(rel):
                raise Error('Fichiers de démarrage modifiés pendant la sauvegarde.')
        if pkg_hash != file_hash(package_db(target)) or before != boot_fingerprint(target):
            raise Error('Démarrage ou base XBPS modifiés pendant la sauvegarde.')
        copied_db = directory/'root'/package_db(target).relative_to(target)
        if file_hash(copied_db) != pkg_hash:
            raise Error('Empreinte de la base XBPS incohérente dans la copie.')
        info = {'id': identifier, 'date': now.isoformat(), 'label': label, 'fs': fs,
                'root_uuid': root_uuid, 'volumes': volumes, 'boot': before, 'pkgdb': pkg_hash}
        atomic_json(directory/'point.json', info, 0o600)
        public = {key: info[key] for key in ('id', 'date', 'label', 'fs')}
        atomic_json(CATALOG, [public, *catalogue()])
    except Exception:
        if fs == 'btrfs' and (directory/'root').is_dir():
            result = output('/usr/bin/btrfs', 'subvolume', 'delete', directory/'root', check=False)
            if result.returncode:
                raise Error(f'Sauvegarde incomplète à vérifier : {identifier}')
        shutil.rmtree(directory)
        raise
    event(f'Point vérifié {identifier}')
    return identifier


def remove(identifier):
    directory = point(identifier)
    info = json_file(directory/'point.json', {})
    if info.get('fs') == 'btrfs':
        perform('/usr/bin/btrfs', 'subvolume', 'delete', directory/'root')
    shutil.rmtree(directory)
    atomic_json(CATALOG, [row for row in catalogue() if row['id'] != identifier])


def retain(number):
    if number not in range(1, 21):
        raise Error('Rétention : entre 1 et 20 points.')
    for entry in catalogue()[number:]:
        remove(entry['id'])


def restore(target, directory):
    """Restauration hors ligne depuis un système de secours et des volumes montés."""
    if target == Path('/') or not mount(target, exact=True):
        raise Error('Monter la racine de la cible hors ligne.')
    if 'VARIANT_ID=lesbin' not in (target/'etc/os-release').read_text():
        raise Error('Cible LesBin non identifiée.')
    guard_mounts(target)
    info = json_file(directory/'point.json', {})
    target_mount = mount(target, exact=True)
    if fsid(target_mount) != info.get('root_uuid') or target_mount.get('fstype') != info.get('fs'):
        raise Error('Le volume racine ne correspond pas au point.')
    if fsid(target_mount) == mount('/').get('uuid'):
        raise Error('La cible est le même volume que le système démarré.')
    if boot_layout(target) != info.get('volumes'):
        raise Error('Les volumes de démarrage montés ne correspondent pas au point.')
    snapshot = directory/'root'
    if file_hash(package_db(snapshot)) != info.get('pkgdb'):
        raise Error('Base de paquets de la sauvegarde altérée.')
    boot = info['boot']
    for rel, digest in boot.items():
        path = Path(rel)
        if path.is_absolute() or '..' in path.parts or file_hash(directory/'boot'/path) != digest:
            raise Error('Sauvegarde de démarrage altérée.')
    event('Restauration des fichiers système. Les fichiers personnels sont préservés.')
    perform(RSYNC, '-aHAXx', '--delete', '--numeric-ids',
            *[f'--exclude={item}' for item in EXCLUDED], str(snapshot) + '/', str(target) + '/')
    for rel in boot:
        file = target/rel
        file.parent.mkdir(parents=True, exist_ok=True)
        from common import atomic
        atomic(file, (directory/'boot'/rel).read_bytes())
    for rel, path in boot_files(target).items():
        if rel not in boot and (rel.startswith('boot/vmlinuz-') or rel.startswith('boot/initramfs-')):
            path.unlink()
    if any(file_hash(target/rel) != digest for rel, digest in boot.items()):
        raise Error('Échec de vérification des fichiers de démarrage restaurés.')
    if file_hash(package_db(target)) != info['pkgdb']:
        raise Error('Échec de vérification de la base XBPS restaurée.')
    event('Fichiers restaurés et vérifiés. Redémarrer la cible pour vérifier Limine.')
