#!/usr/bin/env python3
# Réseau Tailscale / SSH / transferts pour lesbin.net.conf. Lecture seule, sans root.
import glob, json, os, re, subprocess, sys, time, unicodedata
from datetime import datetime
ROWS, NAME = 4, 18
RUN = os.environ.get('XDG_RUNTIME_DIR', '/tmp')
IF = '/sys/class/net/tailscale0/statistics/'
XFER = re.compile(r'^(rsync|scp|sftp|wormhole|syncthing)$')
BUSY = 20 * 1024                                   # octets/s au-dessus desquels la barre s'anime

def clean(s, n):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    s = ' '.join(s.split()).translate(str.maketrans('', '', '$#{}\\'))  # caractères actifs de conky
    return s if len(s) <= n else s[:n - 1] + '~'

def read(p):
    with open(p, 'rb') as f: return f.read().decode('utf8', 'replace')

def save(name, x):
    try:
        f = os.path.join(RUN, name)
        with open(f + '.t', 'w') as h: h.write(x)
        os.replace(f + '.t', f)
    except OSError: pass

def rate(b):
    return '%.1fM' % (b / 2**20) if b >= 2**20 else '%dK' % (b / 2**10)

def ago(s):
    s = max(0, int(s))
    return '%dd' % (s // 86400) if s >= 86400 else '%dh' % (s // 3600) if s >= 3600 else '%dm' % (s // 60)

def link(p, now):
    """Etat d'un pair : DIRECT, RELAY <ville> ou depuis quand il est hors ligne."""
    if p.get('Online'):
        return '${color2}DIRECT' if p.get('CurAddr') else '${color1}RELAY ' + clean(p.get('Relay') or '?', 5)
    try: return '${color3}seen -' + ago(now - datetime.fromisoformat(p['LastSeen']).timestamp())
    except (KeyError, ValueError): return '${color3}OFFLINE'

def tailscale():
    try:
        o = subprocess.run(['tailscale', 'status', '--json'], capture_output=True, text=True, timeout=1.5)
        return json.loads(o.stdout)
    except (OSError, subprocess.SubprocessError, ValueError): return None

def procs():
    """Sessions SSH entrantes et transferts en cours (nom du programme + dernier argument)."""
    ssh, xfer = 0, []
    for p in glob.glob('/proc/[0-9]*'):
        try: a = read(p + '/cmdline').split('\0')
        except OSError: continue
        if re.match(r'sshd(-session)?: \S+@', a[0]): ssh += 1
        elif a[0] and XFER.match(os.path.basename(a[0])):
            args = [x for x in a[1:] if x and not x.startswith('-')]
            xfer.append(os.path.basename(a[0]) + ' ' + os.path.basename(args[0].rstrip('/')) if args else os.path.basename(a[0]))
    return ssh, xfer

def out(s): print(s)

def main():
    now, st = time.time(), tailscale()
    try: rx, tx = int(read(IF + 'rx_bytes')), int(read(IF + 'tx_bytes'))
    except (OSError, ValueError): rx = tx = None
    try: old = json.loads(read(os.path.join(RUN, 'lesbin.net.prev')))
    except (OSError, ValueError): old = {}
    dt = now - old.get('t', 0)
    ok = rx is not None and old.get('rx') is not None and 0.5 < dt < 60
    dl, up = (max(0, rx - old['rx']) / dt, max(0, tx - old['tx']) / dt) if ok else (0, 0)
    save('lesbin.net.prev', json.dumps({'t': now, 'rx': rx, 'tx': tx}))
    ssh, xfer = procs()
    save('lesbin.net.state', 'busy' if xfer or dl + up > BUSY else 'idle')

    on = st is not None and st.get('BackendState') == 'Running'
    out('${color0}LesBin 0.14 ' + ('${color4}TAILSCALE ON' if on else '${color3}TAILSCALE OFF')
        + '${alignr}${color3}SSH: ${color1}%d' % ssh)
    ip = (st or {}).get('Self', {}).get('TailscaleIPs') or ['--']
    out('${color3}IP: ${color1}%s${alignr}${color3}DL ${color2}%5s ${color3}UP ${color2}%5s' % (ip[0], rate(dl), rate(up)))
    peers = sorted(((st or {}).get('Peer') or {}).values(), key=lambda p: (not p.get('Online'), p.get('HostName', '')))
    if not on: out('${color3}Private network down')
    elif not peers: out('${color3}No other machine')
    for p in peers[:ROWS]:
        out('${color4}%s${color0} %-*s${alignr}%s' % ('+' if p.get('Online') else '-', NAME,
            clean(p.get('HostName', '?'), NAME), link(p, now)))
    if len(peers) > ROWS: out('${color3}... and %d more' % (len(peers) - ROWS))
    for x in xfer[:2]: out('${color4}>${color2} ' + clean(x, NAME + 10))
    if len(xfer) > 2: out('${color3}... and %d transfers' % (len(xfer) - 2))

if '--test' in sys.argv:
    assert rate(512) == '0K' and rate(3 * 2**20) == '3.0M' and ago(7200) == '2h' and ago(90000) == '1d'
    assert link({'Online': True, 'CurAddr': '1.2.3.4:41641'}, 0) == '${color2}DIRECT'
    assert link({'Online': True, 'Relay': 'par'}, 0) == '${color1}RELAY par'
    assert link({'LastSeen': '2026-01-01T00:00:00Z'}, datetime.fromisoformat('2026-01-01T03:00:00Z').timestamp()) == '${color3}seen -3h'
    assert clean('a${b}#c', 10) == 'abc'
    sys.exit('ok')
try: main()
except Exception as e: out('${color3}LesBin 0.14 : cannot read network (%s)' % type(e).__name__)
