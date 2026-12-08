"""Two band equalizer (25 Hz and 9 kHz) for Cinnamon Settings > Sound.
The filter runs inside every output (WirePlumber/PipeWire audioconvert), so there is no extra sound card.
The user's WirePlumber file keeps the gains and covers outputs plugged in later; pw-cli changes the running ones."""
import json, os, re, subprocess

LIMIT = 12  # dB
BANDS = (("low", 25, "25 Hz"), ("high", 9000, "9 kHz"))
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "wireplumber/wireplumber.conf.d/60-lesbin-eq.conf")


def clean(v):
    return max(-LIMIT, min(LIMIT, round(float(v), 1)))


def graph(low, high):
    # the preamp lowers everything by the largest boost, so that a boost never clips
    mult = 10 ** (-max(0, low, high) / 20)
    peak = "".join('{ type = builtin name = %s label = bq_peaking control = { "Freq" = %d.0 "Q" = 0.7 "Gain" = %.1f } } '
                   % (n, f, g) for (n, f, _), g in zip(BANDS, (low, high)))
    return ('{ nodes = [ { type = builtin name = pre label = linear control = { "Mult" = %.4f "Add" = 0.0 } } %s] '
            'links = [ { output = "pre:Out" input = "low:In" } { output = "low:Out" input = "high:In" } ] }' % (mult, peak))


def load():
    try:
        with open(CONF) as f:
            m = re.match(r"# low=(\S+) high=(\S+)", f.readline())
        return clean(m[1]), clean(m[2])
    except (OSError, TypeError, ValueError):
        return 0.0, 0.0


def save(low, high):
    if not (low or high):
        if os.path.exists(CONF):
            os.remove(CONF)
        return
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + ".new", "w") as f:
        f.write("# low=%s high=%s (written by Cinnamon Settings > Sound > Equalizer)\n" % (low, high))
        f.write('node.filter-graph.rules = [ { matches = [ { media.class = "Audio/Sink" } ] '
                'actions = { create-filter-graph = [ %s ] } } ]\n' % graph(low, high))
    os.replace(CONF + ".new", CONF)


def apply(low, high):
    # shortcut: uses filter graph 0 of each output, change it if another tool adds graphs to the same outputs
    value = graph(low, high) if low or high else ""
    param = json.dumps({"params": ["audioconvert.filter-graph.0", value]})
    try:
        nodes = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5).stdout or "[]")
        for n in nodes:
            props = (n.get("info") or {}).get("props") or {}
            if props.get("media.class") == "Audio/Sink":
                subprocess.run(["pw-cli", "set-param", str(n["id"]), "Props", param], capture_output=True, timeout=5)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("lesbin_eq:", e)


def add_page(stack, page, Slider):
    from gi.repository import GLib, Gtk
    stack.add_titled(page, "equalizer", _("Equalizer"))
    section = page.add_section(_("Equalizer"))
    sliders, pending = [], [0]

    def titles():
        for s, (_n, _f, name) in zip(sliders, BANDS):
            s.label.set_label("%s: %+.1f dB" % (name, s.adjustment.get_value()))

    def commit():
        pending[0] = 0
        gains = [clean(s.adjustment.get_value()) for s in sliders]
        save(*gains)
        apply(*gains)
        return False

    def changed(*_args):
        titles()
        if not pending[0]:
            pending[0] = GLib.timeout_add(150, commit)

    group = Gtk.SizeGroup.new(Gtk.SizeGroupMode.HORIZONTAL)
    for value in load():
        s = Slider("", "-%d dB" % LIMIT, "+%d dB" % LIMIT, -LIMIT, LIMIT, group, 0.5, 2, value)
        s.setMark(0)
        section.add_row(s)
        sliders.append(s)
        s.adjustment.connect("value-changed", changed)
    reset = Gtk.Button(label=_("Reset"), halign=Gtk.Align.CENTER)
    reset.connect("clicked", lambda *_a: [s.adjustment.set_value(0) for s in sliders])
    page.pack_start(reset, False, False, 0)
    titles()
