"""Per-launch gaming profiles and Proton-GE managed inside LesBin data."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from common import Error, atomic_json
from system import available, driver_inventory, installed

GE_VERSION = re.compile(r'GE-Proton[0-9]+-[0-9]+(?:-[a-zA-Z0-9._-]+)?\Z')
PROFILES = {'standard': (False, False), 'game': (True, False), 'windowed': (True, True)}


def user_directory():
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share') / 'lesbin-control'


def proton_directory():
    return user_directory() / 'proton'


def profile_file():
    return user_directory()/'gaming.json'


def settings(profile, gamemode, gamescope, width, height):
    if profile not in PROFILES or type(gamemode) is not bool or type(gamescope) is not bool:
        raise Error('Invalid gaming profile.')
    if any(type(value) is not int or not 320 <= value <= 7680 for value in (width, height)):
        raise Error('Invalid Gamescope resolution.')
    command = []
    if gamemode:
        if not shutil.which('gamemoderun'):
            raise Error('GameMode was not found.')
        command += ['gamemoderun']
    if gamescope:
        if not shutil.which('gamescope'):
            raise Error('Gamescope was not found.')
        command.extend(['gamescope', '-W', str(width), '-H', str(height), '--'])
    return {'profil': profile, 'gamemode': gamemode, 'gamescope': gamescope,
            'width': width, 'height': height, 'steam': ' '.join([*command, '%command%'])}


def configure(profile, gamemode, gamescope, width, height):
    result = settings(profile, gamemode, gamescope, width, height)
    user_directory().mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_json(profile_file(), result, 0o600)
    return result


def import_proton(source, expected):
    fields = expected.strip().split(maxsplit=1)
    token = fields[0].lower() if fields else ''
    if not re.fullmatch(r'(?:[0-9a-f]{64}|[0-9a-f]{128})', token):
        raise Error('An official SHA‑512 or SHA‑256 checksum is required.')
    algorithm = 'sha512' if len(token) == 128 else 'sha256'
    source = Path(source)
    parts = proton_directory()
    parts.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.import-', dir=parts) as tmp:
        stage = Path(tmp)
        local = stage/'archive.tar.gz'
        with source.open('rb') as provided, local.open('xb') as copy:
            if source.stat().st_size > 4 * 1024**3:
                raise Error('Proton archive too large.')
            shutil.copyfileobj(provided, copy)
        with local.open('rb') as data:
            if hashlib.file_digest(data, algorithm).hexdigest() != token:
                raise Error('Proton distribution checksum mismatch.')
        with tarfile.open(local, 'r:gz') as archive:
            members = archive.getmembers()
            names = {Path(member.name).parts[0] for member in members if Path(member.name).parts}
            if len(names) != 1 or not GE_VERSION.fullmatch(next(iter(names))):
                raise Error('Unrecognised GE-Proton structure.')
            if sum(member.size for member in members) > 12 * 1024**3:
                raise Error('Unpacked Proton archive too large.')
            version = names.pop()
            target = parts/version
            if target.exists() or target.is_symlink():
                raise Error('This version is already present.')
            archive.extractall(stage, members=members, filter='data')
        candidate = stage/version
        if not (candidate/'proton').is_file() or not (candidate/'compatibilitytool.vdf').is_file():
            raise Error('Proton-GE manifests missing.')
        candidate.rename(target)
    return target.name


def inventory():
    from common import json_file
    candidates = ('steam', 'gamemoderun', 'gamescope', 'minihud', 'minihud-settings', 'vulkaninfo', 'glxinfo')
    return {'commandes': {tool: shutil.which(tool) for tool in candidates},
            'paquets': {name: {'installé': installed(name), 'disponible': available(name)}
                        for name in ('steam', 'gamemode', 'gamescope', 'vulkan-loader-32bit')},
            'proton_ge': sorted(item.name for item in proton_directory().glob('GE-Proton*') if item.is_dir()),
            'proton_chemin': str(proton_directory()),
            'profil': json_file(profile_file(), {}),
            'vulkan': driver_inventory()['icd']}


def diagnostic(mode):
    tools = {'opengl': ('glxinfo', '-B'), 'vulkan': ('vulkaninfo', '--summary'),
             'gamemode': ('gamemoded', '-t')}
    command = tools.get(mode)
    if not command or not shutil.which(command[0]):
        raise Error('Diagnostic tool unavailable.')
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    return {'code': result.returncode, 'sortie': result.stdout, 'erreur': result.stderr}
