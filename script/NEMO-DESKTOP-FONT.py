#!/usr/bin/env python3
"""nemo-font-gui.py — выбор шрифта рабочего стола Nemo через tkinter."""
import subprocess
import tkinter as tk
from subprocess import DEVNULL
from tkinter import font as tkfont
from tkinter import messagebox, ttk

SCHEMA, KEY = "org.nemo.desktop", "font"


def gs(*args):
    return subprocess.run(
        ["gsettings", *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def current_font():
    raw = gs("get", SCHEMA, KEY).strip("'")
    family, _, size = raw.rpartition(" ")
    if family and size.replace(".", "", 1).isdigit():
        return family, size
    return raw, "10"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Nemo Desktop Font")
        self.geometry("420x520")

        self.families = sorted({f for f in tkfont.families() if not f.startswith("@")})
        fam, size = current_font()

        self.search = tk.StringVar()
        self.family = tk.StringVar(value=fam)
        self.size = tk.StringVar(value=size)
        self.search.trace_add("write", lambda *_: self.fill())
        self.family.trace_add("write", lambda *_: self.preview_update())
        self.size.trace_add("write", lambda *_: self.preview_update())

        ttk.Entry(self, textvariable=self.search).pack(fill="x", padx=8, pady=(8, 4))

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=8)
        sb = ttk.Scrollbar(frame)
        sb.pack(side="right", fill="y")
        self.lb = tk.Listbox(frame, yscrollcommand=sb.set, exportselection=False)
        self.lb.pack(side="left", fill="both", expand=True)
        sb.config(command=self.lb.yview)
        self.lb.bind("<<ListboxSelect>>", self.on_select)

        row = ttk.Frame(self)
        row.pack(fill="x", padx=8, pady=6)
        ttk.Label(row, text="Размер:").pack(side="left")
        ttk.Spinbox(row, from_=6, to=72, increment=1, width=5,
                    textvariable=self.size).pack(side="left", padx=6)
        ttk.Button(row, text="Применить", command=self.apply).pack(side="right")

        self.preview = ttk.Label(
            self, text="The quick brown fox jumps over the lazy dog 0123456789",
            anchor="center", justify="center", wraplength=400)
        self.preview.pack(fill="x", padx=8, pady=(0, 10), ipady=10)

        self.fill()
        self.preview_update()

    def fill(self):
        q = self.search.get().lower()
        self.lb.delete(0, "end")
        for f in self.families:
            if q in f.lower():
                self.lb.insert("end", f)

    def on_select(self, _):
        sel = self.lb.curselection()
        if sel:
            self.family.set(self.lb.get(sel[0]))

    def preview_update(self):
        try:
            size = int(float(self.size.get()))
        except ValueError:
            size = 10
        self.preview.config(font=(self.family.get(), size))

    def apply(self):
        fam, size = self.family.get().strip(), self.size.get().strip()
        if not fam or not size:
            return
        try:
            gs("set", SCHEMA, KEY, f"{fam} {size}")
        except subprocess.CalledProcessError as e:
            messagebox.showerror("Ошибка gsettings", e.stderr or str(e))
            return
        subprocess.run(["pkill", "-x", "nemo-desktop"])
        self.after(500, lambda: subprocess.Popen(
            ["nemo-desktop"], stdout=DEVNULL, stderr=DEVNULL,
            start_new_session=True))


if __name__ == "__main__":
    App().mainloop()
