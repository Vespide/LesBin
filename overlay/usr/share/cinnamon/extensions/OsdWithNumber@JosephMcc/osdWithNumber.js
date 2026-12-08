// -*- mode: js; js-indent-level: 4; indent-tabs-mode: nil -*-

const Clutter = imports.gi.Clutter;
const Cvc = imports.gi.Cvc;
const Gdk = imports.gi.Gdk;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const GObject = imports.gi.GObject;
const Meta = imports.gi.Meta;
const St = imports.gi.St;

const BarLevel = imports.ui.barLevel;
const Layout = imports.ui.layout;
const Main = imports.ui.main;

const LEVEL_ANIMATION_TIME = 100;
const FADE_TIME = 100;
const HIDE_TIMEOUT = 1500;

function convertGdkIndex(monitorIndex) {
    let screen = Gdk.Screen.get_default();
    let rect = screen.get_monitor_geometry(monitorIndex);
    let cx = rect.x + rect.width / 2;
    let cy = rect.y + rect.height / 2;
    for (let i = 0; i < Main.layoutManager.monitors.length; i++) {
        let monitor = Main.layoutManager.monitors[i];
        if (cx >= monitor.x && cx < monitor.x + monitor.width &&
            cy >= monitor.y && cy < monitor.y + monitor.height)
            monitorIndex = i;
    }

    return monitorIndex;
};

var OsdWindow = GObject.registerClass(
class OsdWindow extends Clutter.Actor {
    _init(monitorIndex) {
        super._init({
            x_expand: true,
            y_expand: true,
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.END,
        });

        this._monitorIndex = monitorIndex;
        let constraint = new Layout.MonitorConstraint({
            index: monitorIndex,
            work_area: true,
        });
        this.add_constraint(constraint);

        this._hbox = new St.BoxLayout({
            style_class: 'media-keys-osd',
            important: true,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this.add_actor(this._hbox);

        this._icon = new St.Icon({ y_expand: true });
        this._hbox.add_child(this._icon);

        this._vbox = new St.BoxLayout({
            vertical: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._hbox.add_child(this._vbox);

        this._label = new St.Label();
        this._vbox.add_child(this._label);

        this._level = new BarLevel.BarLevel({
            style_class: 'level',
            value: 0,
        });
        this._vbox.add_child(this._level);

        this._percentage = new St.Label({
            style_class: 'level-number',
            y_align: Clutter.ActorAlign.CENTER,
            x_align: Clutter.ActorAlign.CENTER,
        });
        this._hbox.add_child(this._percentage);

        this._hideTimeoutId = 0;
        this._reset();
        Main.uiGroup.add_child(this);
    }

    setIcon(icon) {
        this._icon.gicon = icon;
    }

    setLabel(label) {
        this._label.visible = label != null;

        if (this._label.visible) {
            this._label.text = label;
            this._percentage.hide();
        } else {
            this._percentage.show();
        }
    }

    setLevel(value) {
        this._level.visible = value != null;
        if (this._level.visible) {
            let intValue = Math.round(value).toString();
            value = value / 100;
            if (this.visible) {
                this._level.ease_property('value', value, {
                    mode: Clutter.AnimationMode.EASE_OUT_QUAD,
                    duration: LEVEL_ANIMATION_TIME,
                });

                this._percentage.set_text(intValue);
            } else {
                this._level.value = value;
                this._percentage.set_text(intValue);
            }
        }
    }

    setMaxLevel(maxLevel = 1) {
        this._level.maximum_value = maxLevel;
    }

    show() {
        if (!this._icon.gicon)
            return;

        if (!this.visible) {
            Meta.disable_unredirect_for_display(global.display);
            super.show();
            this.opacity = 0;
            this.get_parent().set_child_above_sibling(this, null);

            this.ease({
                opacity: 255,
                duration: FADE_TIME,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            });
        }

        if (this._hideTimeoutId)
            GLib.source_remove(this._hideTimeoutId);
        this._hideTimeoutId = GLib.timeout_add(
            GLib.PRIORITY_DEFAULT, HIDE_TIMEOUT, this._hide.bind(this));
        GLib.Source.set_name_by_id(this._hideTimeoutId, '[cinnamon] this._hide');
    }

    cancel() {
        if (!this._hideTimeoutId)
            return;

        GLib.source_remove(this._hideTimeoutId);
        this._hide();
    }

    _hide() {
        this._hideTimeoutId = 0;
        this.ease({
            opacity: 0,
            duration: FADE_TIME,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
            onComplete: () => {
                this._reset();
                Meta.enable_unredirect_for_display(global.display);
            },
        });
        return GLib.SOURCE_REMOVE;
    }

    _reset() {
        super.hide();
        this.setLabel(null);
        this.setMaxLevel(null);
        this.setLevel(null);
    }
});

var OsdWindowManager = class {
    constructor() {
        this._osdWindows = [];

        Main.layoutManager.connect('monitors-changed', this._layoutChanged.bind(this));
        this._osdSettings = new Gio.Settings({ schema_id: "org.cinnamon" });
        this._osdSettings.connect("changed::show-media-keys-osd", this._layoutChanged.bind(this));
        this._soundSettings = new Gio.Settings({ schema_id: "org.cinnamon.desktop.sound" });
        this._mixer = new Cvc.MixerControl({ name: "lesbin-osd" });
        this._mixer.open();

        this._layoutChanged();
    }

    _layoutChanged() {
        this._osdWindows.forEach((osd) => {
            osd.destroy();
        })

        this._osdWindows = [];

        if (!this._osdSettings.get_boolean("show-media-keys-osd"))
            return;

        for (let i = 0; i < Main.layoutManager.monitors.length; i++) {
            if (this._osdWindows[i] === undefined)
                this._osdWindows[i] = new OsdWindow(i);
        }
    }

    // LesBin: with overamplification Cinnamon sends a percentage of the maximum (150%), for the output volume only.
    // Gives [level in real percent, length of the bar]; the sink rounds better than the sent value when both agree.
    _scale(icon, level) {
        let name = icon ? icon.to_string() : '';
        if (level == null || !name.includes('audio-volume') || !this._soundSettings.get_boolean('allow-amplified-volume'))
            return [level, 1];
        let real = level * 1.5;
        let sink = this._mixer.get_default_sink();
        if (sink) {
            let exact = sink.volume / this._mixer.get_vol_max_norm() * 100;
            if (Math.abs(exact - real) <= 3)
                real = exact;
        }
        return [Math.round(real), 1.5];
    }

    _showOsdWindow(monitorIndex, icon, label, level) {
        this._osdWindows[monitorIndex].setIcon(icon);
        this._osdWindows[monitorIndex].setLabel(label);
        let [shown, max] = this._scale(icon, level);
        this._osdWindows[monitorIndex].setMaxLevel(max);
        this._osdWindows[monitorIndex].setLevel(shown);
        this._osdWindows[monitorIndex].show();
        if (max > 1) {
            // the sink reports its new volume a moment later: show the exact number then
            let osd = this._osdWindows[monitorIndex];
            if (this._refreshId)
                GLib.source_remove(this._refreshId);
            this._refreshId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 120, () => {
                this._refreshId = 0;
                if (this._osdWindows.includes(osd) && osd.visible)
                    for (let o of this._osdWindows.filter(w => w.visible))
                        o.setLevel(this._scale(icon, level)[0]);
                return GLib.SOURCE_REMOVE;
            });
        }
    }

    show(monitorIndex, icon, label, level, convertIndex) {
        if (this._osdWindows.length === 0)
            return;

        if (monitorIndex !== -1) {
            if (convertIndex)
                monitorIndex = convertGdkIndex(monitorIndex);
            for (let i = 0; i < this._osdWindows.length; i++) {
                if (i === monitorIndex)
                    this._showOsdWindow(i, icon, label, level);
                else
                    this._osdWindows[i].cancel();
            }
        } else {
            for (let i = 0; i < this._osdWindows.length; i++)
                this._showOsdWindow(i, icon, label, level);
        }
    }

    hideAll() {
        if (this._osdWindows.length === 0)
            return;

        for (let i = 0; i < this._osdWindows.length; i++)
            this._osdWindows[i].cancel();
    }
};
