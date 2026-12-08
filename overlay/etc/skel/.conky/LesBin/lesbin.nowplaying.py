#!/usr/bin/env python3
# Vidéos et musiques actives, pour NowPlaying.conf (dessin et boutons : NowPlaying.lua).
# Sans argument : écrit l'état. « cmd ACTION BUS » : commande un lecteur. « fetch URL PNG » : pochette.
# Seul accès réseau : les pochettes Spotify (*.scdn.co, *.spotifycdn.com).
# Sources : lecteurs MPRIS (Firefox, VLC, Spotify...) puis flux audio PulseAudio/PipeWire restants.
import hashlib, io, json, os, re, subprocess, sys, time, urllib.request
from urllib.parse import unquote, urlparse
import dbus

MAX = 4                            # nombre max de médias
SUBST = {'œ': 'oe', 'Œ': 'OE', '’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-', '…': '...'}
MP = 'org.mpris.MediaPlayer2'
RUN = os.environ.get('XDG_RUNTIME_DIR', '/tmp')
MUSIC = ('spotify', 'rhythmbox', 'audacious', 'clementine', 'strawberry', 'lollypop', 'music', 'mpd', 'cmus')
VIDEO = ('vlc', 'mpv', 'celluloid', 'totem', 'smplayer', 'hypnotix', 'kodi')

def clean(s):                      # retire les caractères actifs de conky
    for k, v in SUBST.items(): s = str(s).replace(k, v)   # signes absents de la police
    s = ''.join(c for c in str(s) if c.isprintable())
    return ' '.join(s.translate(str.maketrans('', '', '$#{}\\')).split())

def kind(name, url, artist, path=''):
    host, n = (urlparse(url).hostname or ''), name.lower()
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.mp3', '.flac', '.ogg', '.opus', '.m4a', '.wav', '.aac'): return 'MUSIC'
    if ext in ('.mp4', '.mkv', '.avi', '.webm', '.mov', '.ts'): return 'VIDEO'
    if host.startswith('music.') or any(h in host for h in ('spotify', 'deezer', 'soundcloud', 'bandcamp')): return 'MUSIC'
    if artist.endswith(' - Topic'): return 'MUSIC'    # chaînes musicales automatiques de YouTube
    if host or any(v in n for v in VIDEO): return 'VIDEO'
    return 'MUSIC' if any(m in n for m in MUSIC) else 'MEDIA'

def players():
    bus = dbus.SessionBus()
    for name in bus.list_names():
        if not name.startswith(MP + '.') or 'playerctld' in name: continue
        try:
            get = dbus.Interface(bus.get_object(name, '/org/mpris/MediaPlayer2', introspect=False),
                                 'org.freedesktop.DBus.Properties')
            p = get.GetAll(MP + '.Player', timeout=0.5)
            if p.get('PlaybackStatus') not in ('Playing', 'Paused'): continue
            m = p.get('Metadata', {})
            pid = int(bus.get_name_owner(name) and bus.call_blocking(
                'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                'GetConnectionUnixProcessID', 's', (name,), timeout=0.5))
            try: pos = int(get.Get(MP + '.Player', 'Position', timeout=0.5))
            except (dbus.DBusException, ValueError): pos = 0
        except dbus.DBusException: continue
        app = name[len(MP) + 1:].split('.')[0]
        url = str(m.get('xesam:url', ''))
        artist = ', '.join(str(a) for a in m.get('xesam:artist', []) or [])
        path = unquote(urlparse(url).path) if url.startswith('file:') else ''
        title = str(m.get('xesam:title', '')) or os.path.basename(path)
        if not title: continue
        yield dict(bus=name, prev=bool(p.get('CanGoPrevious')), next=bool(p.get('CanGoNext')),
                   toggle=bool(p.get('CanPause') or p.get('CanPlay')), app=app, pid=pid, play=p['PlaybackStatus'] == 'Playing', title=title,
                   artist=artist[:-8] if artist.endswith(' - Topic') else artist,
                   kind=kind(app, url, artist, path), pos=pos,
                   len=int(m.get('mpris:length', 0) or 0), art=str(m.get('mpris:artUrl', '')))

def streams(pids, apps):           # programmes qui jouent du son sans MPRIS
    try:
        r = subprocess.run(['pactl', '-f', 'json', 'list', 'sink-inputs'], capture_output=True, text=True, timeout=1)
        data = json.loads(r.stdout or '[]')
    except (OSError, ValueError, subprocess.SubprocessError): return
    seen = set()
    for s in data:
        p = s.get('properties', {})
        app = p.get('application.name') or p.get('application.process.binary') or ''
        if not app or s.get('corked') or app in seen: continue
        if p.get('media.role') == 'event' or 'speech-dispatcher' in app: continue
        if p.get('application.process.id') in pids or any(a in app.lower() for a in apps): continue
        seen.add(app)
        yield dict(bus='', prev=False, next=False, toggle=False, app=app, pid=0, play=True, title=p.get('media.name') or app, artist='',
                   kind=kind(app, '', ''), pos=0, len=0, art='')

HOSTS = ('.scdn.co', '.spotifycdn.com')
STATE = os.path.join(RUN, 'lesbin.nowplaying.state')

def spotify(url):                  # https et serveurs d'images Spotify uniquement
    u = urlparse(url)
    return u.scheme == 'https' and (u.hostname or '').endswith(HOSTS)

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, new):
        return super().redirect_request(req, fp, code, msg, hdrs, new) if spotify(new) else None

def to_png(src, dst):              # PNG carré 64x64 rogné au centre
    from PIL import Image, ImageOps
    with Image.open(src) as i:
        ImageOps.fit(i.convert('RGB'), (64, 64)).save(dst + '.t', 'PNG')
    os.replace(dst + '.t', dst)

def fetch(url, dst):
    if not spotify(url): return
    r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.build_opener(SafeRedirect).open(r, timeout=8) as h: data = h.read(4_000_001)
    if len(data) <= 4_000_000: to_png(io.BytesIO(data), dst)

def cover(url):                    # chemin du PNG prêt à dessiner, ou ''
    url = re.sub(r'^https?://open\.spotify\.com/image/', 'https://i.scdn.co/image/', url)
    local = unquote(urlparse(url).path) if url.startswith('file://') else ''
    if not local and not spotify(url): return ''
    try:
        key = local + str(os.stat(local).st_mtime) if local else url
        dst = os.path.join(RUN, 'lesbin.nowplaying-%s.png' % hashlib.md5(key.encode()).hexdigest()[:12])
        if os.path.exists(dst): return dst
        mark = dst + '.try'         # au plus un essai par minute
        if os.path.exists(mark) and time.time() - os.stat(mark).st_mtime < 60: return ''
        for o in os.listdir(RUN):   # supprime les anciennes pochettes
            if o.startswith('lesbin.nowplaying-'): os.unlink(os.path.join(RUN, o))
        open(mark, 'w').close()
        if local: to_png(local, dst); return dst
        subprocess.Popen([sys.executable, os.path.abspath(__file__), 'fetch', url, dst], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception: pass
    return ''

def write(lines):
    t = '%s.%d' % (STATE, os.getpid())
    with open(t, 'w') as h: h.write('\n'.join(lines) + '\n')
    os.replace(t, STATE)

def main():
    l = list(players())
    l += streams({str(x['pid']) for x in l}, {x['app'].lower() for x in l})
    l.sort(key=lambda x: not x['play'])
    # dernier lecteur affiché : reste en tête s'il n'y a pas d'autre lecture (pause puis reprise)
    last = ''
    try: last = open(STATE).readline().split('\t')[0]
    except OSError: pass
    l.sort(key=lambda x: (not x['play'], x['bus'] != last))
    rows = []
    for n, x in enumerate(l[:MAX]):
        row = [x['bus'], int(x['play']), x['kind'], clean(x['app']), clean(x['title']), clean(x['artist']),
               x['pos'], x['len'], int(x['prev']), int(x['next']), int(x['toggle']),
               cover(x['art']) if n == 0 else '']
        rows.append('\t'.join(map(str, row)) + '\t')
    write(rows)

def command(action, bus):
    if action in ('Previous', 'Next', 'PlayPause') and bus.startswith(MP + '.'):
        o = dbus.SessionBus().get_object(bus, '/org/mpris/MediaPlayer2', introspect=False)
        dbus.Interface(o, MP + '.Player').get_dbus_method(action)(timeout=2)
        time.sleep(0.15)
    main()

try:
    if sys.argv[1:2] == ['fetch']: fetch(*sys.argv[2:4])
    elif sys.argv[1:2] == ['cmd']: command(*sys.argv[2:4])
    else: main()
except Exception as e:
    if sys.argv[1:2] != ['fetch']: write(['\t0\tERROR\t\tCannot read players (%s)\t\t0\t0\t0\t0\t0\t\t' % type(e).__name__])
