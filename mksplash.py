# draws the boot logos from lesbin-penguin.svg: live (640x480) and Limine. Run from this folder.
import gi, subprocess, tempfile
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf
from pathlib import Path
svg = 'overlay/usr/share/icons/hicolor/scalable/apps/lesbin-penguin.svg'
def draw(out, w, h, size, y):
    with tempfile.TemporaryDirectory() as t:
        p = t + '/p.png'
        GdkPixbuf.Pixbuf.new_from_file_at_size(svg, size, size).savev(p, 'png', [], [])
        subprocess.run(['convert', '-size', f'{w}x{h}', 'xc:black', p, '-geometry', f'+{(w-size)//2}+{y}', '-composite', '-depth', '8', '-type', 'TrueColor', 'png24:' + out], check=True)
draw('splash.png', 640, 480, 230, 125)
draw('overlay/usr/share/void-deb/splash.png', 640, 640, 190, 415)
