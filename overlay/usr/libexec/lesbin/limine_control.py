"""Réglages globaux Limine v12 conservant les entrées de démarrage."""
import re
from pathlib import Path

from common import BOOT_STATUS, STATE, Error, atomic, atomic_json, event, json_file, mount
from system import bootable

SETTINGS = STATE / 'limine.json'
CONFIGS = (Path('/efi/lesbin/limine.conf'), Path('/boot-fat/limine/limine.conf'), Path('/boot/lesbin/limine.conf'), Path('/boot/efi/EFI/lesbin/limine.conf'),
           Path('/boot/efi/EFI/limine/limine.conf'), Path('/boot/limine/limine.conf'))
BACKUP = STATE / 'private/limine.conf.original'
PROPERTIES = {'timeout', 'default_entry', 'term_foreground', 'term_background',
              'interface_resolution', 'wallpaper_style', 'wallpaper_disabled'}


def configured_path():
    file = Path('/etc/default/limine')
    value = file.read_text() if file.exists() else ''
    match = re.search(r'^CONF=["\']?(/(?:boot(?:-fat)?|efi)/[^\s"\']+/limine\.conf)["\']?\s*$', value, re.M | re.I)
    return Path(match[1]) if match else None


def config_path():
    configured = configured_path()
    candidates = (configured,) if configured else CONFIGS
    for p in candidates:
        if p.is_file() and not p.is_symlink() and mount(p).get('target') != '/':
            return p
    raise Error('Configuration Limine LesBin sur un volume de démarrage introuvable.')


def entry_names(text):
    return [line[1:].strip() for line in text.splitlines()
            if line.startswith('/') and not line.startswith('//')]


def publish(path, boot=Path('/boot')):
    text = path.read_text()
    atomic_json(BOOT_STATUS, {'amorçables': bootable(boot), 'limine': {
        'chemin': str(configured_path() or path), 'entrées': entry_names(text), 'sauvegarde': BACKUP.exists(),
    }})


def inventory():
    try:
        path = config_path()
        return {'chemin': str(path), 'entrées': entry_names(path.read_text()),
                'sauvegarde': BACKUP.exists()}
    except (Error, PermissionError) as exc:
        status = json_file(BOOT_STATUS, {}).get('limine')
        if status and mount('/boot', exact=True):
            return status
        return {'diagnostic': str(exc)}


def validate(options):
    if not isinstance(options, dict) or set(options) - PROPERTIES:
        raise Error('Option Limine non autorisée.')
    for key, value in options.items():
        valid = True
        if key == 'timeout':
            valid = type(value) is int and 1 <= value <= 120
        elif key == 'default_entry':
            valid = isinstance(value, str) and 1 <= len(value) <= 140 and value.isprintable()
        elif key == 'interface_resolution':
            valid = isinstance(value, str) and bool(re.fullmatch(r'[1-9][0-9]{2,3}x[1-9][0-9]{2,3}', value))
        elif key == 'term_foreground':
            valid = isinstance(value, str) and bool(re.fullmatch(r'[0-9a-fA-F]{6}', value))
        elif key == 'term_background':
            valid = isinstance(value, str) and bool(re.fullmatch(r'[0-9a-fA-F]{8}', value))
        elif key == 'wallpaper_disabled':
            valid = type(value) is bool
        elif key == 'wallpaper_style':
            valid = value in ('centered', 'stretched', 'tiled')
        if not valid:
            raise Error(f'Valeur Limine invalide : {key}')
    return options


def render(text, options):
    options = dict(validate(options))
    disable_wallpaper = options.pop('wallpaper_disabled', False)
    entries = entry_names(text)
    if not entries or not any(line.strip() == 'protocol: linux' for line in text.splitlines()):
        raise Error('La configuration ne contient aucune entrée Linux.')
    if 'default_entry' in options:
        selected = options.pop('default_entry')
        if selected in entries:
            options['default_entry'] = entries.index(selected) + 1
        else:
            event('Entrée par défaut absente, priorité au noyau généré par Limine.')
            options['default_entry'] = 1
    head = []
    body = []
    in_entries = False
    for line in text.splitlines(keepends=True):
        if line.startswith('/'):
            in_entries = True
        if in_entries:
            body.append(line)
        else:
            key = line.split(':', 1)[0].strip().lower()
            if key not in options and not (disable_wallpaper and key == 'wallpaper'):
                head.append(line)
    return ''.join(f'{key}: {value}\n' for key, value in options.items()) + ''.join(head + body)


def apply(input_path):
    file = Path(input_path)
    options = json_file(SETTINGS, {})
    if options:
        atomic(file, render(file.read_text(), options).encode())


def save(options):
    path = config_path()
    options = validate(options)
    current = path.read_text()
    if 'default_entry' in options and options['default_entry'] not in entry_names(current):
        raise Error('Choisir une entrée présente.')
    new = render(current, options)
    if not BACKUP.exists():
        atomic(BACKUP, current.encode(), 0o600)
    atomic(path, new.encode())
    atomic_json(SETTINGS, options)
    publish(path)


def restore():
    path = config_path()
    baseline = BACKUP.read_text()
    # Restaurer les réglages globaux et garder les entrées générées depuis la sauvegarde.
    old_head = baseline.splitlines(keepends=True)
    head = old_head[:next(i for i, line in enumerate(old_head) if line.startswith('/'))]
    current = path.read_text().splitlines(keepends=True)
    tail = current[next(i for i, line in enumerate(current) if line.startswith('/')):]
    result = ''.join(head + tail)
    render(result, {})
    atomic(path, result.encode())
    SETTINGS.unlink(missing_ok=True)
    publish(path)
