"""Settings shared by minihud (reads them every second) and minihud-settings (writes them)."""
import json, os

PATH = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'minihud', 'settings.json')
DEFAULT = {'fps_avg': False, 'fps_low': False, 'gpu_clock': False, 'font': 'minihud pixel', 'size': 21, 'fps_limit': 0}
SIZES = range(8, 49)        # pixels, the same as minihud_font.SIZES
FPS_LIMITS = range(10, 1001)  # 0 = no limit

def valid(key, v):
    if isinstance(DEFAULT[key], bool): return isinstance(v, bool)
    if key == 'font': return isinstance(v, str) and 0 < len(v) <= 200 and v.isprintable()
    if isinstance(v, bool) or not isinstance(v, int): return False
    return v in SIZES if key == 'size' else v == 0 or v in FPS_LIMITS

def load(path=PATH):
    """Settings from the file; a missing or damaged file or value means the default."""
    try:
        with open(path) as f: d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict): d = {}
    return {k: d[k] if k in d and valid(k, d[k]) else v for k, v in DEFAULT.items()}

def save(settings, path=PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.new', 'w') as f: json.dump(settings, f, indent=1)
    os.replace(path + '.new', path)  # a running game never sees half a file
