#!/usr/bin/env python3
# Processes using USB keys and disks, for lesbin.usb.conf. Read-only (/proc and /sys), no root.
# shortcut: root processes are invisible (only their throughput shows in L/E); use a root service if needed
import glob, json, os, re, sys, time, unicodedata
ROWS, NAME = 5, 24
RUN = os.environ.get('XDG_RUNTIME_DIR', '/tmp')
HZ = os.sysconf('SC_CLK_TCK')

def clean(s, n):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    s = ' '.join(s.split()).translate(str.maketrans('', '', '$#{}\\'))  # conky-active characters
    return s if len(s) <= n else s[:n - 1] + '~'

def read(p):
    with open(p, 'rb') as f: return f.read().decode('utf8', 'replace')

def devices():
    """{'sdd': ['sdd', 'sdd1', ...]} for disks plugged in over USB."""
    d = {}
    for b in glob.glob('/sys/block/*'):
        if '/usb' in os.path.realpath(b):
            n = os.path.basename(b)
            d[n] = [n] + [p for p in os.listdir(b) if p.startswith(n)]
    return d

def io(dev):
    s = read('/sys/block/%s/stat' % dev).split()
    return int(s[2]) * 512, int(s[6]) * 512         # bytes read, written

def fds(pid):
    for f in os.listdir('/proc/%s/fd' % pid):
        try:
            p = os.readlink('/proc/%s/fd/%s' % (pid, f))
            if not p.startswith('/'): continue
            info = dict(l.split(':', 1) for l in read('/proc/%s/fdinfo/%s' % (pid, f)).splitlines() if ':' in l)
            st = os.stat('/proc/%s/fd/%s' % (pid, f))
            yield dict(path=p, pos=int(info['pos']), wr=int(info['flags'], 8) & 3 != 0, size=st.st_size, dev=st.st_dev,
                       rdev=st.st_rdev, mode=st.st_mode)
        except (OSError, KeyError, ValueError): pass

def pct(f, others):
    """Progress: position in the source being read; for a write, the source is the other file open for reading."""
    src = f if not f['wr'] else max((o for o in others if not o['wr'] and o['size'] > 0), key=lambda o: o['size'], default=None)
    if not src or src['size'] <= 0: return None
    # Nemo/cp copy through copy_file_range: the read position stays at 0, so the already-written size is compared
    done = f['size'] if f['wr'] and src['pos'] == 0 else src['pos']
    return min(100, 100 * done // src['size'])

def step(text):
    """Last "NN%" or "[x/y]" displayed, as a percentage; None if there is none (copied from lesbin.vm.py)."""
    for l in reversed(re.split(r'[\r\n]+', text)):
        m = re.findall(r'(?<![\d.])(\d{1,3})(?:\.\d+)?\s?%|\[\s*(\d+)/(\d+)\]', l)
        if not m: continue
        p, x, y = m[0]
        v = int(p) if p else 100 * int(x) // max(1, int(y))
        if v <= 100: return v

def total(pid):
    """Overall progress displayed by the command (rsync --info=progress2, pv...) in a log file,
    on the process output or on a parent's (rsync writes from a child process)."""
    for _ in range(4):
        for fd in (1, 2):
            try:
                f = os.readlink('/proc/%s/fd/%d' % (pid, fd))
                if not os.path.isfile(f): continue     # never a pipe or a terminal: we would steal its data
                with open(f, 'rb') as h:
                    h.seek(max(0, os.path.getsize(f) - 4096)); v = step(h.read(4096).decode('utf8', 'replace'))
                if v is not None: return v
            except OSError: pass
        try: pid = read('/proc/%s/stat' % pid).rsplit(')', 1)[1].split()[1]
        except (OSError, IndexError): return None
        if pid in ('0', '1'): return None

def collect(devs):
    ids = {}
    for names in devs.values():
        for n in names:
            try: ma, mi = read('/sys/class/block/%s/dev' % n).split(':'); ids[os.makedev(int(ma), int(mi))] = n
            except OSError: pass
    boot, items = time.time() - float(read('/proc/uptime').split()[0]), []
    for p in glob.glob('/proc/[0-9]*'):
        pid = p[6:]
        if int(pid) == os.getpid(): continue
        try:
            all_ = list(fds(pid))
            mine = [f for f in all_ if f['dev'] in ids and f['mode'] & 0o170000 == 0o100000      # file on the key
                    or f['rdev'] in ids and f['mode'] & 0o170000 == 0o060000]                    # whole device
            if not mine: continue
            f = max(mine, key=lambda f: (f['wr'], f['size']))
            st = read(p + '/stat'); name = st[st.index('(') + 1:st.rindex(')')]; s = st.rsplit(')', 1)[1].split()
            items.append(dict(name=name + ' ' + os.path.basename(f['path']), wr=f['wr'], pct=pct(f, all_), tot=total(pid),
                              size=f['size'], dev=ids.get(f['dev']) or ids[f['rdev']], t0=boot + int(s[19]) / HZ))
        except (OSError, IndexError, ValueError): pass
    return sorted(items, key=lambda i: (not i['wr'], -i['size']))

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

def rate(b): return '%.1fM/s' % (b / 1e6) if b >= 1e5 else '%dK/s' % (b / 1e3)

def main():
    now, devs = time.time(), devices()
    try: old = json.loads(read(os.path.join(RUN, 'lesbin.usb.prev')))
    except (OSError, ValueError): old = {}
    cur, r, w, dt = {}, 0, 0, now - old.get('t', 0)
    for d in devs:
        try: cur[d] = io(d)
        except (OSError, IndexError, ValueError): continue
        o = old.get('io', {}).get(d)
        if o and 0.5 < dt < 60: r += max(0, cur[d][0] - o[0]) / dt; w += max(0, cur[d][1] - o[1]) / dt
    items = collect(devs)
    save('lesbin.usb.prev', json.dumps({'t': now, 'io': cur}))
    busy = bool(items) or r + w > 50e3
    save('lesbin.usb.state', 'busy' if busy else 'idle')
    n = len(items)
    print('${color0}LesBin 0.14 ' + ('${color4}%d ACTIVE' % n if n else '${color4}ACTIVE' if busy else '${color3}IDLE')
          + '${alignr}${color1}USB: %d' % len(devs))
    print('${color3}R: ${color1}%s  ${color3}W: ${color1}%s' % (rate(r), rate(w)))
    if not devs: print('${color3}No USB drive')
    elif not n: print('${color3}No visible process on the drives')
    shown = items if n <= ROWS else items[:ROWS - 1]
    for i in shown:
        # overall progress right next to the name, like lesbin.vm; the orange column stays the current file's
        name = clean(i['name'], NAME - 5) + (' --%' if i['tot'] is None else ' ${color4}%d%%${color0}' % i['tot'])
        name += ' ' * (NAME - len(re.sub(r'\$\{\w+\}', '', name)))
        print('${color4}%s${color0} %s ${color2}%4s ${color1}%-5s${alignr}${color3}%s' %
              ('>' if i['wr'] else '<', name, '--%' if i['pct'] is None else '%d%%' % i['pct'], i['dev'], dur(now - i['t0'])))
    if n > len(shown): print('${color3}... and %d more' % (n - len(shown)))

if '--test' in sys.argv:
    s, d = dict(wr=False, pos=25, size=100), dict(wr=True, pos=25, size=25)
    assert pct(dict(wr=True, pos=0, size=30), [dict(wr=False, pos=0, size=60)]) == 50
    assert pct(s, [s]) == 25 and pct(d, [s, d]) == 25 and pct(d, [d]) is None
    assert step(' 41.172.548  86%   13,41MB/s    0:48:49 (xfr#15630, ir-chk=1056/20312)\r') == 86 and step('rien') is None
    assert clean('a${b}#c', 9) == 'abc' and clean('x' * 30, 24).endswith('~') and dur(3700) == '1h01' and rate(6e6) == '6.0M/s'
    sys.exit('ok')
try: main()
except Exception as e: print('${color3}LesBin 0.14 : cannot read (%s)' % type(e).__name__)
