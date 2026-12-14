"""Shared primitives. Privileged operations accept no caller-supplied executable."""
import fcntl
import json
import os
import re
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

STATE = Path('/var/lib/lesbin-control')
PRIVATE = STATE / 'private'
CATALOG = STATE / 'savepoints.json'
BOOT_STATUS = Path('/etc/lesbin-boot-status.json')
LINUX = re.compile(r'linux[1-9][0-9]?\.[0-9]{1,3}\Z')
ENV = {'PATH': '/usr/bin:/usr/sbin:/bin:/sbin', 'LC_ALL': 'C', 'HOME': '/root'}


class Error(Exception):
    pass


def output(program, *args, check=True, timeout=90):
    return subprocess.run([program, *map(str, args)], env=ENV, text=True, capture_output=True,
                          check=check, timeout=timeout)


def event(message):
    print(json.dumps({'message': message}, ensure_ascii=False), flush=True)


def perform(program, *args):
    event(' '.join([program, *map(str, args)]))
    process = subprocess.Popen([program, *map(str, args)], env=ENV, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    watchdog = threading.Timer(3600, process.kill)  # a stuck xbps/rsync must not hold the lock forever
    watchdog.start()
    try:
        with process.stdout:
            for line in process.stdout:
                event(line.rstrip())
        code = process.wait()
    finally:
        watchdog.cancel()
    if code != 0:
        raise Error(f'{Path(program).name} : code {code}')


def atomic(path, content, mode=0o644):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            os.fchmod(handle.fileno(), mode)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            os.fsync(fd)
        except OSError as exc:
            if exc.errno not in (22, 95):
                raise
    finally:
        os.close(fd)


def atomic_json(path, value, mode=0o644):
    atomic(path, (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode(), mode)


def json_file(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def mount(path, *, exact=False):
    key = '--mountpoint' if exact else '--target'
    result = output('/usr/bin/findmnt', '--json', key, path,
                    '-o', 'TARGET,SOURCE,FSTYPE,UUID', check=False)
    if result.returncode:
        return {}
    filesystems = json.loads(result.stdout)['filesystems']
    return filesystems[0] if filesystems else {}


def installed():
    return mount('/').get('fstype') in ('ext4', 'btrfs') and 'VARIANT_ID=lesbin' in Path('/etc/os-release').read_text()


@contextmanager
def privileged(*, offline=False):
    if os.geteuid() != 0:
        raise Error('Administrator authorisation required.')
    if not offline and not installed():
        raise Error('This operation requires a LesBin installation on ext4 or Btrfs.')
    STATE.mkdir(mode=0o755, exist_ok=True)
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    with (PRIVATE / 'operation.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Error('Another LesBin operation is running.') from exc
        yield


def audit(action, result):
    from datetime import datetime, timezone
    STATE.mkdir(mode=0o755, exist_ok=True)
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    entry = {'date': datetime.now(timezone.utc).isoformat(), 'action': action, 'résultat': result}
    fd = os.open(PRIVATE / 'operations.jsonl', os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, 'a') as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
