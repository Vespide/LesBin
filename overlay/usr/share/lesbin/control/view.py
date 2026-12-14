"""GTK pages integrated into Cinnamon Settings 6.6."""
import json
import os
import subprocess
import threading
from gettext import gettext
from pathlib import Path

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
from SettingsWidgets import SidePage

BACKEND = '/usr/libexec/lesbin/'
USER = ['/usr/bin/python3', '-I', BACKEND + 'dispatch.py', 'user']
MINIHUD_APPIMAGE = Path('/etc/skel/Desktop/minihud-0.5-x86_64.AppImage')
STRINGS = {
    'fr': {'Savepoints': 'Points de restauration', 'Kernel Manager': 'Gestionnaire de noyaux',
           'Limine Manager': 'Gestionnaire Limine', 'Driver Manager': 'Gestionnaire de pilotes',
           'Gaming Tweaks': 'Réglages de jeu',
           'Update Manager': 'Gestionnaire de mises à jour'},
    'ru': {'Savepoints': 'Точки восстановления', 'Kernel Manager': 'Управление ядрами',
           'Limine Manager': 'Управление Limine', 'Driver Manager': 'Управление драйверами',
           'Gaming Tweaks': 'Настройки игр',
           'Update Manager': 'Менеджер обновлений'},
}


def title(name):
    language = GLib.get_language_names()[0].split('_')[0]
    return STRINGS.get(language, {}).get(name, gettext(name))


class Page:
    category = 'admin'

    def __init__(self, content_box, feature, label, icon):
        self.feature = feature
        self.comment = title(label)
        self.sidePage = SidePage(self.comment, icon, self.comment, content_box, module=self)
        self.name = f'lesbin_{feature}'
        self.ready = False
        self.busy = False

    def on_module_selected(self):
        if self.ready:
            return
        self.ready = True
        self.page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        self.controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.page.pack_start(self.controls, False, False, 0)
        self.status = Gtk.Label(xalign=0)
        self.page.pack_start(self.status, False, False, 0)
        self.console = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(min_content_height=220)
        scroller.add(self.console)
        self.page.pack_start(scroller, True, True, 0)
        self.page.pack_start(self.button('Refresh', self.refresh), False, False, 0)
        getattr(self, self.feature)()
        self.sidePage.add_widget(self.page)
        self.page.show_all()
        self.refresh()

    def button(self, label, callback):
        widget = Gtk.Button(label=label)
        widget.connect('clicked', lambda _button: callback())
        return widget

    def field(self, name, placeholder=''):
        entry = Gtk.Entry(placeholder_text=placeholder, hexpand=True)
        self.row(name, entry)
        return entry

    def choice(self, name, values=()):
        selector = Gtk.ComboBoxText()
        for value in values:
            selector.append(value, value)
        if values:
            selector.set_active(0)
        self.row(name, selector)
        return selector

    def row(self, name, *widgets):
        box = Gtk.Box(spacing=8)
        if name:
            box.pack_start(Gtk.Label(label=name, xalign=0), False, False, 0)
        for widget in widgets:
            box.pack_start(widget, widget.get_hexpand(), widget.get_hexpand(), 0)
        self.controls.pack_start(box, False, False, 0)

    def append(self, text):
        buffer = self.console.get_buffer()
        buffer.insert(buffer.get_end_iter(), text.rstrip() + '\n')
        return False

    def update_choices(self, rows):
        if self.feature == 'updates':
            if rows.get('deb'):
                self.deb_rows = rows['mises_à_jour']
            else:
                self.system_rows = rows
            self.store.clear()
            for row in [*self.system_rows.get('mises_à_jour', []), *self.deb_rows]:
                self.store.append([row['nom'], row['ancienne'], row['version'], row['catégorie'],
                                   '%.1f MiB' % (row['taille'] / 2**20) if row['taille'] else ''])
            summary = (f"{self.system_rows.get('total', 0)} system/local update(s), "
                       f"{self.system_rows.get('téléchargement', 0) / 2**20:.1f} MiB to download; "
                       f"{len(self.deb_rows)} .deb update(s).")
            if self.system_rows.get('redémarrage'):
                summary += ' A reboot is needed to use the new kernel.'
            if not self.system_rows.get('synchronisé'):
                summary += ' Repositories never synchronised: press Check.'
            self.console.get_buffer().set_text(summary)
            return
        if not hasattr(self, 'selector'):
            return
        values = {
            'kernel': [row['nom'] for row in rows.get('noyaux', [])],
            'limine': rows.get('entrées', []),
            'savepoints': [row['id'] for row in rows.get('points', [])],
            'driver': list(rows.get('pilotes', {})),
        }.get(self.feature, [])
        prior = self.selector.get_active_id()
        self.selector.remove_all()
        if self.feature == 'limine':  # saving other settings must not silently reset the default entry
            self.selector.append('', 'unchanged')
        for value in values:
            self.selector.append(value, value)
        if prior not in values:
            self.selector.set_active(0)
        else:
            self.selector.set_active_id(prior)

    def finish(self, code, lines, update):
        self.busy = False
        self.controls.set_sensitive(True)
        self.status.set_text('Done' if code == 0 else f'Failed or cancelled (code {code})')
        if code == 0 and not update and self.feature == 'updates':
            GLib.idle_add(self.refresh)
        if update and code == 0:
            try:
                value = json.loads(''.join(lines))
                if isinstance(value, dict):
                    self.console.get_buffer().set_text(json.dumps(value, indent=2, ensure_ascii=False))
                    self.update_choices(value)
            except ValueError:
                pass
        return False

    def run(self, args, update=False):
        if self.busy:
            return
        self.busy = True
        self.controls.set_sensitive(False)
        self.console.get_buffer().set_text('')
        self.status.set_text('Running…')

        def work():
            lines = []
            code = 1
            try:
                with subprocess.Popen(args, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT) as proc:
                    for line in proc.stdout:
                        lines.append(line)
                        try:
                            message = json.loads(line).get('message', line)
                        except (AttributeError, ValueError):
                            message = line
                        GLib.idle_add(self.append, message)
                    code = proc.wait()
            except OSError as exc:
                GLib.idle_add(self.append, str(exc))
            GLib.idle_add(self.finish, code, lines, update)

        threading.Thread(target=work, daemon=True).start()

    def refresh(self):
        self.run([*USER, self.feature], update=True)

    def privileged(self, *args):
        if any(value is None for value in args):
            self.status.set_text('Select an item.')
            return
        dialog = Gtk.MessageDialog(transient_for=self.page.get_toplevel(), modal=True,
                                   message_type=Gtk.MessageType.QUESTION,
                                   buttons=Gtk.ButtonsType.OK_CANCEL,
                                   text='Confirm the administrator operation?')
        dialog.format_secondary_text(' '.join(args))
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            self.run(['/usr/bin/pkexec', BACKEND+self.feature, *args])

    def savepoints(self):
        self.selector = self.choice('Point')
        label = self.field('Label', 'Before system change')
        self.row('', self.button('Create', lambda: self.privileged('create', label.get_text())),
                 self.button('Remove', lambda: self.privileged('remove', self.selector.get_active_id())))
        retention = self.field('Number of savepoints to keep', '3')
        self.row('', self.button('Apply retention', lambda: self.privileged('retain', retention.get_text())),
                 self.button('Restore', self.restore_instructions))

    def restore_instructions(self):
        identifier = self.selector.get_active_id() or 'IDENTIFIER'
        self.append('Offline restore from a LesBin medium. Mount the root, /boot and the target EFI.\n'
                    f'sudo /usr/libexec/lesbin/restore-offline /mnt/lesbin {identifier}\n'
                    'Check the recovery procedure of this version before running it.')

    def kernel(self):
        self.selector = self.choice('Kernel')
        headers = Gtk.CheckButton(label='Include headers')
        headers.set_active(True)
        self.row('', headers)
        self.row('', self.button('Install',
                                 lambda: self.privileged('install', self.selector.get_active_id(),
                                                         *(['--headers'] if headers.get_active() else []))),
                 self.button('Remove', lambda: self.privileged('remove', self.selector.get_active_id())))
        self.row('', self.button('Preview install', lambda: self.preview('install')),
                 self.button('Preview remove', lambda: self.preview('remove')))

    def preview(self, action):
        item = self.selector.get_active_id()
        if item:
            self.run([*USER, 'preview', self.feature, action, item])

    def driver(self):
        self.selector = self.choice('PCI vendor')
        self.row('', self.button('Install / update', lambda: self.privileged('install', self.selector.get_active_id())),
                 self.button('Remove inactive NVIDIA', lambda: self.privileged('remove', self.selector.get_active_id())))
        self.row('', self.button('Preview install', lambda: self.preview('install')),
                 self.button('Preview remove', lambda: self.preview('remove')))

    def limine(self):
        self.selector = self.choice('Default entry')
        timeout = self.field('Timeout', 'seconds')
        resolution = self.field('Resolution', '1920x1080')
        foreground = self.field('Text colour', 'RRGGBB')
        background = self.field('Terminal colour', 'AARRGGBB')
        style = self.choice('LesBin wallpaper', ('centered', 'stretched', 'tiled', 'none'))

        def save():
            options = {key: value for key, value in {
                'default_entry': self.selector.get_active_id(),
                'timeout': timeout.get_text(),
                'interface_resolution': resolution.get_text(),
                'term_foreground': foreground.get_text(),
                'term_background': background.get_text(),
                'wallpaper_style': style.get_active_id() if style.get_active_id() != 'none' else '',
            }.items() if value}
            if style.get_active_id() == 'none':
                options['wallpaper_disabled'] = True
            if 'timeout' in options:
                try:
                    options['timeout'] = int(options['timeout'])
                except ValueError:
                    self.status.set_text('The timeout must be a whole number.')
                    return
            self.privileged('save', json.dumps(options, ensure_ascii=False))

        self.row('', self.button('Save and apply', save),
                 self.button('Restore presentation', lambda: self.privileged('restore')))

    def updates(self):
        self.system_rows, self.deb_rows = {}, []
        self.store = Gtk.ListStore(str, str, str, str, str)
        table = Gtk.TreeView(model=self.store)
        for index, name in enumerate(('Package', 'Installed', 'New', 'Type', 'Size')):
            table.append_column(Gtk.TreeViewColumn(name, Gtk.CellRendererText(), text=index))
        scroller = Gtk.ScrolledWindow(min_content_height=240)
        scroller.add(table)
        self.controls.pack_start(scroller, True, True, 0)
        self.row('', self.button('Check for updates', lambda: self.run(['/usr/bin/pkexec', BACKEND+'updates', 'refresh'])),
                 self.button('Install updates', lambda: self.privileged('apply')))
        self.row('', self.button('Check .deb apps', lambda: self.run([*USER, 'debs-check'], update=True)),
                 self.button('Update .deb apps', self.update_debs))

    def update_debs(self):
        self.deb_rows = []  # the container is updated as the user, without administrator rights
        self.run([*USER, 'debs-apply'])

    def gaming(self):
        profile = self.choice('Profile', ('standard', 'game', 'windowed'))
        gamemode = Gtk.CheckButton(label='GameMode')
        gamescope = Gtk.CheckButton(label='Gamescope')
        self.row('', gamemode, gamescope)
        width = self.field('Gamescope width / height', '1280')
        height = self.field('', '720')

        def apply_preset(_):
            selected = profile.get_active_id()
            gamemode.set_active(selected != 'standard')
            gamescope.set_active(selected == 'windowed')

        profile.connect('changed', apply_preset)
        self.row('', self.button('Save profile', lambda: self.run(
            [*USER, 'profil', profile.get_active_id(), str(int(gamemode.get_active())),
             str(int(gamescope.get_active())), width.get_text() or '1280', height.get_text() or '720'])),
                 self.button('Configure miniHud', self.minihud))
        self.row('', self.button('Install GameMode', lambda: self.privileged('install', 'gamemode')),
                 self.button('Install Gamescope', lambda: self.privileged('install', 'gamescope')))
        self.row('', self.button('Test OpenGL', lambda: self.run([*USER, 'diagnostic', 'opengl'])),
                 self.button('Test Vulkan', lambda: self.run([*USER, 'diagnostic', 'vulkan'])))
        archive = Gtk.FileChooserButton.new('Proton-GE archive', Gtk.FileChooserAction.OPEN)
        self.row('Proton-GE', archive)
        checksum = self.field('Published SHA‑512 or SHA‑256 checksum')
        self.row('', self.button('Import version', lambda: self.run(
            [*USER, 'proton', archive.get_filename(), checksum.get_text()]) if archive.get_filename() else
            self.append('Choose the distribution archive.')))

    def minihud(self):
        binary = GLib.find_program_in_path('minihud-settings')
        local = Path.home()/'.local/bin/minihud-settings'
        if not binary and local.is_file() and os.access(local, os.X_OK):
            binary = str(local)
        if binary:
            command = [binary]
            environment = None
        elif MINIHUD_APPIMAGE.is_file() and os.access(MINIHUD_APPIMAGE, os.X_OK):
            command = [str(MINIHUD_APPIMAGE), '--settings']
            environment = {**os.environ, 'APPIMAGE_EXTRACT_AND_RUN': '1'}
        else:
            self.append('miniHud is not installed. Install its distribution to open its settings.')
            return
        try:
            subprocess.Popen(command, env=environment)
        except OSError as exc:
            self.append(str(exc))
