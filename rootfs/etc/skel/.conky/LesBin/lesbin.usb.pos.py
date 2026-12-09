#!/usr/bin/env python3
# Garde lesbin.usb juste au-dessus de lesbin.vm, même quand lesbin.vm grandit (conky ne sait pas le faire).
# Version LesBin de lstr.usb.pos.py : xdotool au lieu de python-xlib (absent de l'ISO).
import fcntl, os, subprocess, sys, time
GAP = 9                 # entre fenêtres ; + 2 de marges = 11 px de vide
lock = open(os.path.join(os.environ.get('XDG_RUNTIME_DIR', '/tmp'), 'lesbin.usb.pos.lock'), 'w')

def x(*a):
    return subprocess.run(('xdotool',) + a, capture_output=True, text=True, timeout=2).stdout

def geo(text):
    """Sortie de « xdotool getwindowgeometry --shell » -> dict X, Y, WIDTH, HEIGHT."""
    return {k: int(v) for k, v in (l.split('=', 1) for l in text.splitlines() if '=' in l) if k in ('X', 'Y', 'WIDTH', 'HEIGHT')}

def find(cls):
    ids = x('search', '--class', '^%s$' % cls).split()
    return ids[0] if ids else None

if '--test' in sys.argv:
    assert geo('WINDOW=1\nX=643\nY=808\nWIDTH=309\nHEIGHT=68\nSCREEN=0\n') == dict(X=643, Y=808, WIDTH=309, HEIGHT=68)
    assert geo('') == {}
    sys.exit('ok')

try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: raise SystemExit           # déjà lancé
miss = 0
while miss < 60:                           # plus de widgets depuis ~60 s : fin
    try:
        u, v = find('lesbin.usb'), find('lesbin.vm')
        if not (u and v): miss += 1; time.sleep(1); continue
        gu, gv = geo(x('getwindowgeometry', '--shell', u)), geo(x('getwindowgeometry', '--shell', v))
        y = gv['Y'] - GAP - gu['HEIGHT']
        if gu['Y'] != y: x('windowmove', u, str(gu['X']), str(y))
        miss = 0
    except (OSError, subprocess.SubprocessError, KeyError): miss += 1
    time.sleep(0.5)
