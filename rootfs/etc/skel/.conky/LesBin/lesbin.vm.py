#!/usr/bin/env python3
# VM et conteneurs en cours pour lesbin.vm.conf. Lecture seule (/proc et cgroups), sans root ni réseau.
import glob, json, os, re, subprocess, sys, time, unicodedata
from shutil import which
ROWS, NAME = 5, 24
RUN = os.environ.get('XDG_RUNTIME_DIR', '/tmp')
HZ, PAGE, NCPU = os.sysconf('SC_CLK_TCK'), os.sysconf('SC_PAGE_SIZE'), os.cpu_count()
VMM = re.compile(r'^(qemu-system-.+|qemu-kvm|kvm|VBoxHeadless|VirtualBoxVM|vmware-vmx|firecracker|cloud-hypervisor|crosvm)$')
CT = re.compile(r'/(?:(docker|libpod|cri-containerd|crio)-|(docker)/)([0-9a-f]{64})'
                r'|/(lxc\.payload\.[^/]+|lxc\.payload)(?:/([^/]+))?|/systemd-nspawn@([^/]+)\.service|/machine-([^/]+)\.scope')

def clean(s, n):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    s = ' '.join(s.split()).translate(str.maketrans('', '', '$#{}\\'))  # caractères actifs de conky
    return s if len(s) <= n else s[:n - 1] + '~'

def read(p):
    with open(p, 'rb') as f: return f.read().decode('utf8', 'replace')

def opt(a, *names):
    for i, x in enumerate(a[:-1]):
        if x in names: yield a[i + 1]

def vm_name(pid, a):
    for v in opt(a, '-name', '--name', '--comment', '-comment', '--startvm', '--id'):
        m = re.search(r'guest=([^,]+)', v)
        return m[1] if m else v.split(',')[0]
    for x in a:                                    # VMware : chemin du .vmx
        if x.endswith('.vmx'): return os.path.basename(x)[:-4]
    img = ''
    for v in opt(a, '-drive', '-hda', '-cdrom', '-blockdev'):
        m = re.search(r'(?:file|filename)=([^,]+)', v)
        img = os.path.basename(m[1] if m else v if '=' not in v else ''); break
    stem = os.path.splitext(img)[0]
    if stem and stem not in ('vm', 'disk', 'hda', 'root', 'image'): return stem
    try: return os.path.basename(os.readlink('/proc/%s/cwd' % pid)) or stem   # nom banal : dossier de la VM
    except OSError: return stem or 'vm-' + pid

def headless(a):
    if re.match(r'VBoxHeadless|firecracker|cloud-hypervisor', os.path.basename(a[0])): return True
    return '-nographic' in a or '-daemonize' in a or any(v.startswith('none') for v in opt(a, '-display'))

def ct_names():
    names = {}
    for t in ('docker', 'podman'):
        if not which(t): continue
        try:
            o = subprocess.run([t, 'ps', '--no-trunc', '--format', '{{.ID}} {{.Names}}'],
                               capture_output=True, text=True, timeout=1.5).stdout
            names.update(l.split(' ', 1) for l in o.splitlines() if ' ' in l)
        except (OSError, subprocess.SubprocessError): pass
    return names

def step(text):
    """Dernier « NN% » ou « [x/y] » affiché, en pourcentage ; None s'il n'y en a pas."""
    for l in reversed(re.split(r'[\r\n]+', text)):
        m = re.findall(r'(?<![\d.])(\d{1,3})(?:\.\d+)?\s?%|\[\s*(\d+)/(\d+)\]', l)
        if not m: continue
        p, x, y = m[0]                             # xbps : « [32%] paquet: [125KB 3%] », le premier est le global
        v = int(p) if p else 100 * int(x) // max(1, int(y))
        if v <= 100: return v

def build(out):
    """Build LesBin : taille du build.log rapportée à celle du dernier build réussi (dossier voisin avec .sha256)."""
    try: cur = os.path.getsize(out + '/build.log')
    except OSError: return None
    ref = [os.path.dirname(f) + '/build.log' for f in glob.glob(os.path.join(os.path.dirname(out), '*', '*.sha256'))]
    ref = [f for f in ref if os.path.dirname(f) != out and os.path.isfile(f)]
    # shortcut: estimation au volume de log, non linéaire dans le temps ; faire écrire l'étape par buildiso.sh si trop imprécis
    return min(99, 100 * cur // max(1, os.path.getsize(max(ref, key=os.path.getmtime)))) if ref else None

def progress(cid):
    try:
        run = lambda *a: subprocess.run(('docker',) + a, capture_output=True, text=True, errors='replace', timeout=1)
        src = run('inspect', '-f', '{{range .Mounts}}{{if eq .Destination "/out"}}{{.Source}}{{end}}{{end}}', cid).stdout.strip()
        v = build(src) if src else None
        if v is None:
            r = run('logs', '--tail', '20', cid)
            v = step(r.stdout + '\n' + r.stderr)
        return v
    except (OSError, subprocess.SubprocessError): return None

def vm_progress(pid, a):
    """VM dans un conteneur : avancement du conteneur ; sinon fichier de log (sortie standard ou -serial/-chardev file)."""
    try:
        m = CT.search(read('/proc/%s/cgroup' % pid))
        if m and m[3]: return progress(m[3])
        logs = [os.path.join(os.readlink('/proc/%s/cwd' % pid), f) for v in opt(a, '-serial', '-chardev')
                for f in re.findall(r'^file:([^,]+)|^file,.*?path=([^,]+)', v) for f in f if f]
        for f in logs + [os.readlink('/proc/%s/fd/1' % pid)]:
            if not os.path.isfile(f): continue     # jamais un tube ni un socket : on volerait ses données
            v = build(os.path.dirname(f)) if os.path.basename(f) == 'build.log' else None
            if v is None:
                with open(f, 'rb') as h:
                    h.seek(max(0, os.path.getsize(f) - 4096)); v = step(h.read(4096).decode('utf8', 'replace'))
            if v is not None: return v
    except OSError: pass

def collect():
    boot = time.time() - float(read('/proc/uptime').split()[0])
    vms, cts = [], {}
    for p in glob.glob('/proc/[0-9]*'):
        try:
            pid, a = p[6:], read(p + '/cmdline').split('\0')
            if not a[0]: continue
            st = read(p + '/stat').rsplit(')', 1)[1].split()
            t0 = boot + int(st[19]) / HZ
            if VMM.match(os.path.basename(a[0])) and st[0] != 'Z':
                vms.append(dict(key=pid + '@' + st[19], name=vm_name(pid, a), kind='V', pid=pid, argv=a, t0=t0, bg=headless(a),
                                cpu=(int(st[11]) + int(st[12])) / HZ, ram=int(st[21]) * PAGE))
                continue
            cg = read(p + '/cgroup').splitlines()[-1].split(':', 2)[2]
            m = CT.search(cg)
            if not m: continue
            # LXC : /lxc.payload.<nom>/... ou ancien /lxc.payload/<nom>
            name = m[3] or (m[5] if m[4] == 'lxc.payload' else (m[4] or '')[12:]) or m[6] or m[7]
            c = cts.setdefault(name, dict(key='c' + name, id=m[3], name=name, kind='C', t0=t0, bg=True, cpu=0, ram=0,
                                          path='/sys/fs/cgroup' + cg[:m.end()]))
            c['t0'] = min(c['t0'], t0)
            if st[0] != 'Z':
                c['cpu'] += (int(st[11]) + int(st[12])) / HZ; c['ram'] += int(st[21]) * PAGE
        except (OSError, IndexError, ValueError): pass
    names = ct_names() if any(c['id'] for c in cts.values()) else {}
    for c in cts.values():
        if c['id']: c['name'] = names.get(c['id'], c['id'][:12])
        for d in (c['path'] + '.scope', c['path']):
            try:                                   # valeurs exactes du cgroup v2 si disponibles
                c['cpu'] = int(read(d + '/cpu.stat').split()[1]) / 1e6
                c['ram'] = int(read(d + '/memory.current')); break
            except (OSError, ValueError, IndexError): pass
    return vms + list(cts.values())

def save(name, x):
    try:
        f = os.path.join(RUN, name)
        with open(f + '.t', 'w') as h: h.write(x)
        os.replace(f + '.t', f)
    except OSError: pass

def dur(s):
    s = max(0, int(s))
    return '%dd%02dh' % (s // 86400, s % 86400 // 3600) if s >= 86400 else \
           '%dh%02d' % (s // 3600, s % 3600 // 60) if s >= 3600 else '%dm%02ds' % (s // 60, s % 60)

def size(b): return '%.1fG' % (b / 2**30) if b >= 2**30 else '%dM' % (b / 2**20)
def out(s): print(s)

def main():
    now, items = time.time(), sorted(collect(), key=lambda i: (i['kind'] != 'V', i['t0']))
    try: old = json.loads(read(os.path.join(RUN, 'lesbin.vm.prev')))
    except (OSError, ValueError): old = {}
    dt = now - old.get('t', 0)
    for i in items:
        prev = old.get('cpu', {}).get(i['key'])
        # % de toute la machine, comme le TOP de lesbin.system ; première lecture : moyenne depuis le lancement
        d, s = (i['cpu'] - prev, dt) if prev is not None and 0.5 < dt < 60 else (i['cpu'], now - i['t0'])
        i['pct'] = min(100, max(0, 100 * d / max(s, 1) / NCPU))
    save('lesbin.vm.prev', json.dumps({'t': now, 'cpu': {i['key']: i['cpu'] for i in items}}))
    save('lesbin.vm.state', 'busy' if items else 'idle')
    n = len(items)
    nv = sum(i['kind'] == 'V' for i in items)
    out('${color0}LesBin 0.14 ' + ('${color4}%d ACTIVE' % n if n else '${color3}IDLE')
        + '${alignr}${color1}BG: %d' % sum(i['bg'] for i in items))
    out('${color3}VM: ${color1}%d  ${color3}Cont: ${color1}%d${alignr}${color3}CPU: ${color1}%d%%  ${color3}RAM: ${color1}%s' %
        (nv, n - nv, sum(i['pct'] for i in items), size(sum(i['ram'] for i in items))))
    if not n: out('${color3}No VM or container')
    shown = items if n <= ROWS else items[:ROWS - 1]
    for i in shown:
        v = vm_progress(i['pid'], i['argv']) if i['kind'] == 'V' else progress(i['id']) if i['id'] else None
        # avancement juste à côté du nom
        name = clean(i['name'], NAME - 5) + (' --%' if v is None else ' ${color4}%d%%${color0}' % v)
        name += ' ' * (NAME - len(re.sub(r'\$\{\w+\}', '', name)))
        out('${color4}%s${color0} %s ${color2}%3d%% ${color1}%5s${alignr}${color3}%s' %
            ('>' if i['bg'] else '+', name, i['pct'], size(i['ram']), dur(now - i['t0'])))
    if n > len(shown): out('${color3}... and %d more' % (n - len(shown)))

if '--test' in sys.argv:
    assert step('[32%] a.xbps: [125KB 3%] 260MB/s') == 32 and step('[120/481] Building') == 24
    assert step('10%\r55.5%\r') == 55 and step('rien') is None and step('') is None and step('500%') is None
    sys.exit('ok')
try: main()
except Exception as e: out('${color3}LesBin 0.14 : cannot read (%s)' % type(e).__name__)
