#!/usr/bin/env python3
import gi, subprocess as s, os, re
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk as g

w = g.Window(title="", border_width=10)
b = g.Box(orientation=1, spacing=5)
w.add(b)

disp = None
def get_disp():
    return next(l.split()[0] for l in 
        s.check_output(["xrandr"]).decode().splitlines() 
        if "connected" in l)

for x in [
"1600x900",
"1512x850",
"1496x840",
"1440x810",
 "1408x790",
  "1368x768",
   "1280x720",
    "1232x690",
     "1176x660",
      "1072x600"]:
    btn = g.Button(label=x)
    btn.connect("clicked", lambda _, x=x: rset(x))
    b.pack_start(btn, True, True, 0)

def rset(r):
    global disp
    disp = disp or get_disp()

    refresh_rate = "60"
    w_val, h_val = r.split("x")
    out = s.check_output(["cvt", w_val, h_val, refresh_rate]).decode()
    lines = out.splitlines()
    line = next(l for l in lines if l.startswith("Modeline"))
    parts = line.split()
    r_mode = parts[1].strip('"')

    s.run(["xrandr", "--newmode", r_mode] + parts[2:])
    s.run(["xrandr", "--addmode", disp, r_mode])
    s.run(["xrandr", "--output", disp, "--mode", r_mode])

    # --- persist to ~/.xprofile ---
    xprofile = os.path.expanduser("~/.xprofile")
    params = " ".join(parts[2:])
    cmd_newmode = f'xrandr --newmode {r_mode} {params}'
    cmd_addmode = f'xrandr --addmode {disp} {r_mode}'
    cmd_output  = f'xrandr --output {disp} --mode {r_mode}'

    try:
        with open(xprofile) as f:
            existing = f.read()
    except FileNotFoundError:
        existing = ""

    existing = re.sub(
        r'\n?# reso_script_begin.*?# reso_script_end\n?',
        '', existing, flags=re.DOTALL
    )

    block = (
        "\n# reso_script_begin\n"
        f"{cmd_newmode}\n"
        f"{cmd_addmode}\n"
        f"{cmd_output}\n"
        "# reso_script_end\n"
    )
    with open(xprofile, "w") as f:
        f.write(existing.rstrip("\n") + block)

    os.chmod(xprofile, 0o755)
    # --- /persist ---

    g.main_quit()

w.connect("destroy", g.main_quit)
w.show_all()
g.main()
