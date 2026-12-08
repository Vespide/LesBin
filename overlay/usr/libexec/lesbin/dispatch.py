"""CLI surface fixe pour Polkit et l'interface Cinnamon."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaming
import limine_control
import savepoints
import system
from common import Error, audit, event, installed, mount, privileged

WRITERS = ('savepoints', 'kernel', 'limine', 'driver', 'gaming')


def read(feature):
    if feature == 'savepoints':
        boot = {'root': mount('/'), 'boot': mount('/boot', exact=True), 'efi': mount('/boot/efi', exact=True)}
        return {'installation': installed(), 'volumes': boot, 'points': savepoints.catalogue()}
    if feature == 'kernel':
        return system.kernel_inventory()
    if feature == 'driver':
        return system.driver_inventory()
    if feature == 'gaming':
        return gaming.inventory()
    if feature == 'limine':
        try:
            path = limine_control.config_path()
            return {'chemin': str(path), 'entrées': limine_control.entry_names(path.read_text()),
                    'sauvegarde': limine_control.BACKUP.exists()}
        except Error as exc:
            return {'diagnostic': str(exc)}
    raise Error('Module inconnu.')


def parse_action(feature, argv):
    parser = argparse.ArgumentParser(prog=f'lesbin-{feature}')
    sub = parser.add_subparsers(dest='operation', required=True)
    if feature == 'savepoints':
        sub.add_parser('create').add_argument('label')
        sub.add_parser('remove').add_argument('id')
        sub.add_parser('retain').add_argument('number', type=int)
    elif feature == 'limine':
        sub.add_parser('save').add_argument('options')
        sub.add_parser('restore')
    elif feature == 'kernel':
        install = sub.add_parser('install')
        install.add_argument('package')
        install.add_argument('--headers', action='store_true')
        sub.add_parser('remove').add_argument('package')
    elif feature == 'driver':
        for name in ('install', 'remove'):
            sub.add_parser(name).add_argument('vendor', choices=tuple(system.DRIVERS))
    elif feature == 'gaming':
        sub.add_parser('install').add_argument('package', choices=('gamemode', 'gamescope'))
    else:
        raise Error('Module inconnu.')
    return parser.parse_args(argv)


def write(feature, argv):
    args = parse_action(feature, argv)
    action = args.operation
    identifier = feature+'/'+action
    entered = False
    try:
        with privileged():
            entered = True
            audit(identifier, 'début')
            if feature == 'savepoints':
                if action == 'create':
                    savepoints.create(args.label)
                elif action == 'remove':
                    savepoints.remove(args.id)
                else:
                    savepoints.retain(args.number)
            elif feature == 'limine':
                if action == 'save':
                    limine_control.save(json.loads(args.options))
                else:
                    limine_control.restore()
            elif feature == 'kernel':
                system.kernel(action, args.package, getattr(args, 'headers', False))
            elif feature == 'driver':
                system.driver(action, args.vendor)
            elif feature == 'gaming':
                if not system.available(args.package):
                    raise Error('Paquet indisponible dans les dépôts actifs.')
                system.transact(system.XBPS_INSTALL, [args.package], 'Avant installation ' + args.package)
            audit(identifier, 'succès')
    except (Error, OSError, ValueError, subprocess.SubprocessError) as exc:
        if entered:
            audit(identifier, 'échec')
        event(f'Erreur : {exc}')
        return 1
    return 0


def user(argv):
    if len(argv) == 1 and argv[0] in WRITERS:
        print(json.dumps(read(argv[0]), ensure_ascii=False))
    elif len(argv) == 4 and argv[0] == 'preview':
        feature, action, target = argv[1:]
        if feature == 'driver':
            command, packages = system.driver_plan(action, target)
        elif feature == 'kernel' and system.LINUX.fullmatch(target) and action in ('install', 'remove'):
            command = system.XBPS_INSTALL if action == 'install' else system.XBPS_REMOVE
            packages = [target]
            if action == 'remove':
                system.kernel_guard(target, system.bootable(), system.os.uname().release)
            if (action == 'install' and system.available(target+'-headers')) or (
                action == 'remove' and system.installed(target+'-headers')
            ):
                packages.append(target+'-headers')
        else:
            raise Error('Aperçu inconnu.')
        if packages:
            system.preview(command, *packages)
    elif len(argv) == 2 and argv[0] == 'diagnostic':
        print(json.dumps(gaming.diagnostic(argv[1]), ensure_ascii=False))
    elif len(argv) == 3 and argv[0] == 'proton':
        print(gaming.import_proton(argv[1], argv[2]))
    elif len(argv) == 6 and argv[0] == 'profil':
        print(json.dumps(gaming.configure(argv[1], argv[2] == '1', argv[3] == '1',
                                           int(argv[4]), int(argv[5])), ensure_ascii=False))
    else:
        raise Error('Action ou paramètre inconnu.')


if __name__ == '__main__':
    try:
        if sys.argv[1:2] and sys.argv[1] == 'user':
            user(sys.argv[2:])
        else:
            raise SystemExit(write(sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else 2)
    except (Error, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
