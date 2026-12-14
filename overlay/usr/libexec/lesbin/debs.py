"""Updates of the .deb applications installed by deb-install in the user's Ubuntu container (runs as the user, not root)."""
import json
import os
import shutil
import subprocess

from common import Error, event

BOX = 'ubuntu-deb'


def run(*command, **options):
    distrobox = shutil.which('distrobox')
    if not distrobox or subprocess.run(['podman', 'container', 'exists', BOX]).returncode:
        raise Error('No .deb container yet: install a .deb with deb-install first.')
    return subprocess.run([distrobox, 'enter', BOX, '--', *command], text=True, **options)


def check():
    result = run('sh', '-c', 'sudo apt-get update -qq >/dev/null && apt list --upgradable 2>/dev/null',
                 capture_output=True, timeout=600)
    if result.returncode:
        raise Error('apt could not refresh its lists (network?).')
    rows = []
    for line in result.stdout.splitlines():
        if '/' not in line or 'upgradable from:' not in line:
            continue
        name = line.split('/', 1)[0]
        new = line.split()[1]
        old = line.rsplit('upgradable from: ', 1)[1].rstrip(']')
        rows.append({'nom': name, 'version': new, 'ancienne': old, 'action': 'update',
                     'catégorie': 'deb', 'dépôt': BOX, 'taille': 0})
    return {'deb': True, 'mises_à_jour': rows}


def apply():
    event('apt-get upgrade in ' + BOX)
    process = subprocess.Popen([shutil.which('distrobox') or 'distrobox', 'enter', BOX, '--',
                                'sudo', 'apt-get', 'upgrade', '-y'], text=True, env=os.environ,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    with process.stdout:
        for line in process.stdout:
            event(line.rstrip())
    if process.wait():
        raise Error(f'apt-get : code {process.returncode}')
