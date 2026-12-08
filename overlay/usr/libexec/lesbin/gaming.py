"""Profils gaming par lancement et Proton-GE géré dans les données LesBin."""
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
PROFILES = {'standard': (False, False), 'jeu': (True, False), 'fenêtré': (True, True)}


def user_directory():
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share') / 'lesbin-control'


def proton_directory():
    return user_directory() / 'proton'


def profile_file():
    return user_directory()/'gaming.json'


def settings(profile, gamemode, gamescope, width, height):
    if profile not in PROFILES or type(gamemode) is not bool or type(gamescope) is not bool:
        raise Error('Profil gaming invalide.')
    if any(type(value) is not int or not 320 <= value <= 7680 for value in (width, height)):
        raise Error('Résolution Gamescope invalide.')
    command = []
    if gamemode:
        if not shutil.which('gamemoderun'):
            raise Error('GameMode est introuvable.')
        command += ['gamemoderun']
    if gamescope:
        if not shutil.which('gamescope'):
            raise Error('Gamescope est introuvable.')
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
        raise Error('Une empreinte officielle SHA‑512 ou SHA‑256 est requise.')
    algorithm = 'sha512' if len(token) == 128 else 'sha256'
    source = Path(source)
    parts = proton_directory()
    parts.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.import-', dir=parts) as tmp:
        stage = Path(tmp)
        local = stage/'archive.tar.gz'
        with source.open('rb') as provided, local.open('xb') as copy:
            if source.stat().st_size > 4 * 1024**3:
                raise Error('Archive Proton trop grande.')
            shutil.copyfileobj(provided, copy)
        with local.open('rb') as data:
            if hashlib.file_digest(data, algorithm).hexdigest() != token:
                raise Error('Empreinte de la distribution Proton différente.')
        with tarfile.open(local, 'r:gz') as archive:
            members = archive.getmembers()
            names = {Path(member.name).parts[0] for member in members if Path(member.name).parts}
            if len(names) != 1 or not GE_VERSION.fullmatch(next(iter(names))):
                raise Error('Structure GE-Proton non reconnue.')
            if sum(member.size for member in members) > 12 * 1024**3:
                raise Error('Archive Proton décompressée trop grande.')
            version = names.pop()
            target = parts/version
            if target.exists() or target.is_symlink():
                raise Error('Cette version est déjà présente.')
            archive.extractall(stage, members=members, filter='data')
        candidate = stage/version
        if not (candidate/'proton').is_file() or not (candidate/'compatibilitytool.vdf').is_file():
            raise Error('Manifestes Proton-GE absents.')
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
        raise Error('Outil de diagnostic indisponible.')
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    return {'code': result.returncode, 'sortie': result.stdout, 'erreur': result.stderr}
