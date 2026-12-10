"""Lets the Nemo places sidebar be as narrow as wanted: Nemo forces 140 px in its code.
Called for every window and folder, it returns no widget, it only lifts that limit."""
import gi
gi.require_version("Nemo", "3.0")
from gi.repository import Gio, GLib, GObject, Gtk, Nemo


def lift(widget):
    if widget.get_name() == "NemoPlacesSidebar" or GObject.type_name(widget.__gtype__) == "NemoPlacesSidebar":
        widget.set_size_request(1, -1)
        # the pane around it must also be allowed to get smaller than its content
        child, paned = widget, widget.get_parent()
        while paned and not isinstance(paned, Gtk.Paned):
            child, paned = paned, paned.get_parent()
        if paned:
            paned.child_set_property(child, "shrink", True)
            # Nemo restored its width before the limit was lifted
            if not hasattr(paned, "lesbin_done"):
                paned.lesbin_done = True
                width = Gio.Settings(schema_id="org.nemo.window-state").get_int("sidebar-width")
                if 1 < width < 140:
                    GLib.idle_add(lambda: paned.set_position(width) and False)
    elif isinstance(widget, Gtk.Container):
        widget.forall(lift)


class LesBinSidebar(GObject.GObject, Nemo.LocationWidgetProvider):
    def get_widget(self, uri, window):
        GLib.idle_add(lambda: lift(window) and False)
        return None
