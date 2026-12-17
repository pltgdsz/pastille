"""Fenetre de reglages de Pastille."""
import os
import shutil

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from . import config as config_mod  # noqa: E402
from .i18n import tr  # noqa: E402


def autostart_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "autostart", "pastille.desktop")


def _quote_exec(path):
    if any(ch in path for ch in ' \t"\'\\'):
        return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return path


def write_autostart(enabled):
    """Cree ou supprime ~/.config/autostart/pastille.desktop."""
    path = autostart_path()
    if not enabled:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
        return True
    appimage = os.environ.get("APPIMAGE")
    exe = shutil.which("pastille")
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Name=Pastille",
        "Comment=Dynamic island pour Linux",
        "Icon=pastille",
        "Terminal=false",
        "X-GNOME-Autostart-enabled=true",
    ]
    if appimage:
        lines.append("Exec=" + _quote_exec(appimage))
    elif exe:
        lines.append("Exec=" + _quote_exec(exe))
    else:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        lines.append("Exec=python3 -m pastille")
        lines.append("Path=" + root)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        return True
    except Exception:
        return False


class SettingsWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(title=tr("Réglages"))
        self.app = app
        self.set_default_size(560, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.get_style_context().add_class("settings-window")
        self._page = 0
        self._updating = False
        self._screen_ids = []
        self.connect("delete-event", self._on_delete)
        self.connect("key-press-event", self._on_key)
        self._build()

    # ------------------------------------------------------------------
    def _on_delete(self, *_args):
        self.hide()
        return True

    def _on_key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def refresh(self):
        self.set_title(tr("Réglages"))
        self._build()

    def _build(self):
        child = self.get_child()
        if child is not None:
            self.remove(child)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        notebook = Gtk.Notebook()
        notebook.set_name("settings-notebook")
        notebook.set_scrollable(False)
        notebook.append_page(self._page_tools(), Gtk.Label(label=tr("Outils")))
        notebook.append_page(self._page_appearance(), Gtk.Label(label=tr("Apparence")))
        notebook.append_page(self._page_general(), Gtk.Label(label=tr("Général")))
        notebook.append_page(self._page_about(), Gtk.Label(label=tr("À propos")))
        notebook.set_current_page(max(0, min(3, self._page)))
        notebook.connect("switch-page", self._on_switch_page)
        outer.pack_start(notebook, True, True, 0)
        self.add(outer)
        outer.show_all()

    def _on_switch_page(self, _notebook, _page, num):
        self._page = num

    # ------------------------------------------------------------------
    # Petits helpers
    # ------------------------------------------------------------------
    def _section(self, text):
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.get_style_context().add_class("settings-section")
        return lbl

    def _desc(self, text=""):
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.get_style_context().add_class("settings-desc")
        lbl.set_line_wrap(True)
        return lbl

    def _row(self, label_text, widget):
        row = Gtk.Box(spacing=12)
        label = Gtk.Label(label=label_text, xalign=0)
        label.get_style_context().add_class("settings-item")
        row.pack_start(label, True, True, 0)
        widget.set_valign(Gtk.Align.CENTER)
        row.pack_end(widget, False, False, 0)
        return row

    def _combo(self, labels, active):
        combo = Gtk.ComboBoxText()
        for text in labels:
            combo.append_text(text)
        if 0 <= active < len(labels):
            combo.set_active(active)
        return combo

    def _apply(self):
        self.app.save_config()
        self.app.apply_config()

    # ------------------------------------------------------------------
    # Page Outils
    # ------------------------------------------------------------------
    def _page_tools(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        page.set_border_width(16)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_border_width(4)
        box.pack_start(self._section(tr("Outils")), False, False, 0)
        box.pack_start(self._desc(tr("Ordre des onglets")), False, False, 0)

        cfg = self.app.config
        order = list(cfg["order"])
        for index, key in enumerate(order):
            row = Gtk.Box(spacing=8)
            switch = Gtk.Switch()
            switch.set_active(bool(cfg["tools"].get(key, {}).get("enabled")))
            switch.set_valign(Gtk.Align.CENTER)
            switch.connect("notify::active", self._on_tool_toggle, key)
            row.pack_start(switch, False, False, 0)
            title = Gtk.Label(label=self.app.tool_title(key), xalign=0)
            title.get_style_context().add_class("settings-item")
            row.pack_start(title, True, True, 0)
            up = Gtk.Button(label="↑")
            up.set_tooltip_text(tr("Monter"))
            up.set_focus_on_click(False)
            up.set_sensitive(index > 0)
            up.connect("clicked", self._on_move, key, -1)
            down = Gtk.Button(label="↓")
            down.set_tooltip_text(tr("Descendre"))
            down.set_focus_on_click(False)
            down.set_sensitive(index < len(order) - 1)
            down.connect("clicked", self._on_move, key, 1)
            row.pack_end(down, False, False, 0)
            row.pack_end(up, False, False, 0)
            box.pack_start(row, False, False, 0)

        box.pack_start(self._section(tr("Bientôt")), False, False, 8)
        for key in config_mod.LATER_TOOLS:
            row = Gtk.Box(spacing=8)
            switch = Gtk.Switch()
            switch.set_active(False)
            switch.set_sensitive(False)
            switch.set_valign(Gtk.Align.CENTER)
            row.pack_start(switch, False, False, 0)
            title = Gtk.Label(
                label="%s (%s)" % (self.app.later_title(key), tr("bientôt")), xalign=0
            )
            title.get_style_context().add_class("settings-desc")
            row.pack_start(title, True, True, 0)
            box.pack_start(row, False, False, 0)

        self.tools_error = self._desc("")
        box.pack_start(self.tools_error, False, False, 4)
        scroller.add(box)
        page.pack_start(scroller, True, True, 0)
        return page

    def _on_tool_toggle(self, switch, _pspec, key):
        if self._updating:
            return
        cfg = self.app.config
        enabled = switch.get_active()
        if not enabled:
            others = [
                k
                for k in cfg["order"]
                if k != key and cfg["tools"].get(k, {}).get("enabled")
            ]
            if not others:
                self._updating = True
                switch.set_active(True)
                self._updating = False
                self.tools_error.set_text(tr("Il faut garder au moins un outil actif."))
                return
        cfg["tools"][key]["enabled"] = enabled
        self.tools_error.set_text("")
        self._apply()

    def _on_move(self, _btn, key, delta):
        cfg = self.app.config
        order = cfg["order"]
        if key not in order:
            return
        index = order.index(key)
        target = index + delta
        if not (0 <= target < len(order)):
            return
        order[index], order[target] = order[target], order[index]
        self._apply()
        self._build()

    # ------------------------------------------------------------------
    # Page Apparence
    # ------------------------------------------------------------------
    def _page_appearance(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_border_width(16)
        cfg = self.app.config

        page.pack_start(self._section(tr("Apparence")), False, False, 0)

        themes = ["system", "dark", "light"]
        theme_labels = [tr("Suivre le système"), tr("Sombre"), tr("Clair")]
        current = cfg.get("theme", "system")
        theme_combo = self._combo(theme_labels, themes.index(current) if current in themes else 0)
        theme_combo.connect("changed", self._on_theme)
        page.pack_start(self._row(tr("Thème"), theme_combo), False, False, 0)

        accent = cfg.get("accent", {})
        modes = ["wallpaper", "custom"]
        mode_labels = [tr("Depuis le fond d'écran"), tr("Personnalisé")]
        mode = accent.get("mode", "wallpaper")
        mode_combo = self._combo(mode_labels, modes.index(mode) if mode in modes else 0)
        mode_combo.connect("changed", self._on_accent_mode)
        page.pack_start(self._row(tr("Accent"), mode_combo), False, False, 0)

        color_row = Gtk.Box(spacing=12)
        color_label = Gtk.Label(label=tr("Couleur personnalisée"), xalign=0)
        color_label.get_style_context().add_class("settings-item")
        color_row.pack_start(color_label, True, True, 0)
        self.color_btn = Gtk.ColorButton()
        rgba = Gdk.RGBA()
        if not rgba.parse(accent.get("color", "#8ea6ff")):
            rgba.parse("#8ea6ff")
        self.color_btn.set_rgba(rgba)
        self.color_btn.set_use_alpha(False)
        self.color_btn.set_sensitive(mode == "custom")
        self.color_btn.connect("color-set", self._on_color)
        color_row.pack_end(self.color_btn, False, False, 0)
        page.pack_start(color_row, False, False, 0)

        page.pack_start(
            self._desc(
                tr(
                    "L'accent automatique prend la couleur dominante du fond d'écran KDE."
                )
            ),
            False,
            False,
            4,
        )
        return page

    def _on_theme(self, combo):
        if self._updating:
            return
        themes = ["system", "dark", "light"]
        index = combo.get_active()
        if index < 0:
            return
        self.app.config["theme"] = themes[index]
        self._apply()

    def _on_accent_mode(self, combo):
        if self._updating:
            return
        modes = ["wallpaper", "custom"]
        index = combo.get_active()
        if index < 0:
            return
        self.app.config["accent"]["mode"] = modes[index]
        self.color_btn.set_sensitive(modes[index] == "custom")
        self._apply()

    def _on_color(self, button):
        if self._updating:
            return
        rgba = button.get_rgba()
        color = "#%02x%02x%02x" % (
            round(rgba.red * 255),
            round(rgba.green * 255),
            round(rgba.blue * 255),
        )
        self.app.config["accent"]["color"] = color
        self.app.config["accent"]["mode"] = "custom"
        self._apply()

    # ------------------------------------------------------------------
    # Page General
    # ------------------------------------------------------------------
    def _page_general(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_border_width(16)
        cfg = self.app.config

        page.pack_start(self._section(tr("Général")), False, False, 0)

        modes = ["click", "hover"]
        mode_labels = [tr("Clic"), tr("Survol")]
        current_mode = cfg.get("open_mode", "click")
        mode_combo = self._combo(
            mode_labels, modes.index(current_mode) if current_mode in modes else 0
        )
        mode_combo.connect("changed", self._on_open_mode)
        page.pack_start(self._row(tr("Ouverture"), mode_combo), False, False, 0)
        self.mode_desc = self._desc(self._open_mode_help(current_mode))
        page.pack_start(self.mode_desc, False, False, 0)

        # Onglet a l'ouverture : Media par defaut, un outil actif, ou le dernier utilise.
        active = self.app.active_keys()
        tab_ids = list(active) + ["last"]
        tab_labels = [self.app.tool_title(key) for key in active] + [tr("Dernier utilisé")]
        current_tab = cfg.get("open_tab", "media")
        if current_tab == "last":
            tab_index = tab_ids.index("last")
        elif current_tab in tab_ids:
            tab_index = tab_ids.index(current_tab)
        elif "media" in tab_ids:
            tab_index = tab_ids.index("media")
        else:
            tab_index = 0
        self._open_tab_ids = tab_ids
        tab_combo = self._combo(tab_labels, tab_index)
        tab_combo.connect("changed", self._on_open_tab)
        page.pack_start(self._row(tr("Onglet à l'ouverture"), tab_combo), False, False, 0)

        delay_row = Gtk.Box(spacing=12)
        delay_label = Gtk.Label(label=tr("Délai d'ouverture au survol"), xalign=0)
        delay_label.get_style_context().add_class("settings-item")
        delay_row.pack_start(delay_label, True, True, 0)
        self.delay_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.2, 2.0, 0.1)
        self.delay_scale.set_draw_value(True)
        self.delay_scale.set_digits(1)
        self.delay_scale.set_value(float(cfg.get("hover_delay", 0.6)))
        self.delay_scale.set_size_request(170, -1)
        self.delay_scale.set_valign(Gtk.Align.CENTER)
        self.delay_scale.set_sensitive(current_mode == "hover")
        self.delay_scale.connect("value-changed", self._on_hover_delay)
        delay_row.pack_end(self.delay_scale, False, False, 0)
        page.pack_start(delay_row, False, False, 0)

        langs = ["auto", "fr", "en"]
        lang_labels = [tr("Automatique"), tr("Français"), "English"]
        current = cfg.get("language", "auto")
        lang_combo = self._combo(lang_labels, langs.index(current) if current in langs else 0)
        lang_combo.connect("changed", self._on_language)
        page.pack_start(self._row(tr("Langue"), lang_combo), False, False, 0)

        autostart_switch = Gtk.Switch()
        autostart_switch.set_active(bool(cfg.get("autostart", False)))
        autostart_switch.connect("notify::active", self._on_autostart)
        page.pack_start(
            self._row(tr("Démarrage automatique"), autostart_switch), False, False, 0
        )

        self._screen_ids = ["primary"]
        screen_labels = [tr("Écran principal")]
        display = Gdk.Display.get_default()
        if display is not None:
            try:
                for i in range(display.get_n_monitors()):
                    monitor = display.get_monitor(i)
                    key = self.app.monitor_key(monitor)
                    self._screen_ids.append(key)
                    screen_labels.append(key)
            except Exception:
                pass
        current_screen = cfg.get("screen", "primary")
        screen_index = (
            self._screen_ids.index(current_screen)
            if current_screen in self._screen_ids
            else 0
        )
        screen_combo = self._combo(screen_labels, screen_index)
        screen_combo.connect("changed", self._on_screen)
        page.pack_start(self._row(tr("Écran"), screen_combo), False, False, 0)

        fullscreen_switch = Gtk.Switch()
        fullscreen_switch.set_active(bool(cfg.get("hide_fullscreen", True)))
        fullscreen_switch.connect("notify::active", self._on_fullscreen)
        page.pack_start(
            self._row(tr("Masquer en plein écran"), fullscreen_switch), False, False, 0
        )
        page.pack_start(
            self._desc(
                tr(
                    "Le disque affiché dans l'outil Système se choisit directement dans l'onglet."
                )
            ),
            False,
            False,
            4,
        )
        return page

    def _open_mode_help(self, mode):
        if mode == "hover":
            return tr("Au survol : survoler la pilule ouvre directement le panneau.")
        return tr("Au clic : le survol montre la pilule, un clic ouvre le panneau.")

    def _on_open_mode(self, combo):
        if self._updating:
            return
        modes = ["click", "hover"]
        index = combo.get_active()
        if index < 0:
            return
        self.app.config["open_mode"] = modes[index]
        if getattr(self, "mode_desc", None) is not None:
            self.mode_desc.set_text(self._open_mode_help(modes[index]))
        if getattr(self, "delay_scale", None) is not None:
            self.delay_scale.set_sensitive(modes[index] == "hover")
        self._apply()

    def _on_open_tab(self, combo):
        if self._updating:
            return
        index = combo.get_active()
        ids = getattr(self, "_open_tab_ids", [])
        if 0 <= index < len(ids):
            self.app.config["open_tab"] = ids[index]
            self.app.save_config()
            self.app.apply_config()

    def _on_hover_delay(self, scale):
        if self._updating:
            return
        value = round(float(scale.get_value()), 2)
        if self.app.config.get("hover_delay") == value:
            return
        self.app.config["hover_delay"] = value
        self.app.save_config()

    def _on_language(self, combo):
        if self._updating:
            return
        langs = ["auto", "fr", "en"]
        index = combo.get_active()
        if index < 0:
            return
        self.app.config["language"] = langs[index]
        self._apply()
        self._build()

    def _on_autostart(self, switch, _pspec):
        if self._updating:
            return
        active = switch.get_active()
        ok = write_autostart(active)
        if not ok:
            self._updating = True
            switch.set_active(not active)
            self._updating = False
            return
        self.app.config["autostart"] = active
        self.app.save_config()

    def _on_screen(self, combo):
        if self._updating:
            return
        index = combo.get_active()
        if 0 <= index < len(self._screen_ids):
            self.app.config["screen"] = self._screen_ids[index]
            self._apply()

    def _on_fullscreen(self, switch, _pspec):
        if self._updating:
            return
        self.app.config["hide_fullscreen"] = switch.get_active()
        self.app.save_config()
        try:
            self.app._apply_fullscreen_visibility()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Page A propos
    # ------------------------------------------------------------------
    def _page_about(self):
        from . import __version__

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(20)
        title = Gtk.Label(label="Pastille", xalign=0)
        title.get_style_context().add_class("settings-title")
        page.pack_start(title, False, False, 0)
        page.pack_start(
            self._desc(tr("Pastille — dynamic island pour Linux")), False, False, 0
        )
        page.pack_start(
            self._desc("%s : %s" % (tr("Version"), __version__)), False, False, 0
        )
        page.pack_start(self._desc("%s : MIT" % tr("Licence")), False, False, 0)
        return page
