"""LesBin Gaming Tweaks."""
import sys
sys.path.insert(0, '/usr/share/lesbin/control')
from view import Page

class Module(Page):
    def __init__(self, content_box):
        super().__init__(content_box, 'gaming', 'Gaming Tweaks', 'applications-games')
