"""Fenetre principale de Pastille : une pilule en haut de l'ecran."""
import colorsys
import datetime
import os
import shutil
import socket
import sys
import tempfile
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

try:
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell  # noqa: E402

    HAS_LAYER_SHELL = True
except (ValueError, ImportError):
    # Hors Linux/Wayland (ex. Windows), GTK Layer Shell n'existe pas.
    # On remplace par une fenetre GTK normale, sans decoration, placee en
    # haut au centre de l'ecran.
    HAS_LAYER_SHELL = False

    class GtkLayerShell:  # type: ignore[no-redef]
        class Layer:
            OVERLAY = 0

        class Edge:
            TOP = 0
            LEFT = 1
            RIGHT = 2
            BOTTOM = 3

        class KeyboardMode:
            NONE = 0
            ON_DEMAND = 1

        _windows = {}

        @classmethod
        def _place(cls, win):
            info = cls._windows.get(id(win))
            if info is None:
                return False
            try:
                gdk_window = win.get_window()
                if gdk_window is None or not win.get_mapped():
                    return False
                display = Gdk.Display.get_default()
                monitor = display.get_primary_monitor() or display.get_monitor(0)
                geo = monitor.get_geometry()
                width = gdk_window.get_width()
                x = geo.x + max(0, (geo.width - width) // 2)
                gdk_window.move(x, geo.y + info["margin_top"])
            except Exception:
                pass
            return False

        @classmethod
        def _schedule(cls, win):
            GLib.idle_add(cls._place, win)

        @classmethod
        def init_for_window(cls, win):
            cls._windows[id(win)] = {"win": win, "margin_top": 0}
            try:
                win.set_decorated(False)
                win.set_keep_above(True)
                win.set_skip_taskbar_hint(True)
                win.set_skip_pager_hint(True)
                win.connect("map-event", lambda *_: cls._schedule(win))
                win.connect("size-allocate", lambda *_: cls._schedule(win))
            except Exception:
                pass

        @classmethod
        def set_namespace(cls, _win, _name):
            pass

        @classmethod
        def set_layer(cls, _win, _layer):
            pass

        @classmethod
        def set_anchor(cls, _win, _edge, _anchor):
            pass

        @classmethod
        def set_margin(cls, win, edge, margin):
            info = cls._windows.get(id(win))
            if info is not None and edge == cls.Edge.TOP:
                info["margin_top"] = margin
                cls._schedule(win)

        @classmethod
        def set_exclusive_zone(cls, _win, _zone):
            pass

        @classmethod
        def set_keyboard_mode(cls, _win, _mode):
            pass

        @classmethod
        def set_monitor(cls, win, _monitor):
            cls._schedule(win)

from . import config as config_mod  # noqa: E402
from . import i18n, services  # noqa: E402
from .i18n import tr  # noqa: E402
from .settings import SettingsWindow  # noqa: E402
from .tabs import (  # noqa: E402
    CalcTab,
    ClipboardTab,
    ClockTab,
    ControlsTab,
    MediaTab,
    NotesTab,
    ScreenshotTab,
    SystemTab,
    TimerTab,
)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(os.path.dirname(HERE), "assets")
ICON_SRC = os.path.join(ASSETS_DIR, "pastille.svg")

COLLAPSED_W, COLLAPSED_H = 262, 42
HOVER_W, HOVER_H = 272, 47
BAND_W, BAND_H = 300, 6
APPROACH_W, APPROACH_H = 320, 28
HANDLE_W, HANDLE_H = 80, 6
HIDDEN_W, HIDDEN_H = 300, 6
EXPANDED_W, EXPANDED_H = 640, 520
PILL_HIDE_DELAY = 500
PANEL_COLLAPSE_DELAY = 700
TOP_MARGIN = 8
ANIM_DURATION = 0.28


FULLSCREEN_SERVICE = "fr.pastille.Fullscreen"
FULLSCREEN_PATH = "/Fullscreen"
FULLSCREEN_IFACE = "fr.pastille.Fullscreen"
FULLSCREEN_PLUGIN = "pastille-fullscreen"
FULLSCREEN_XML = """<node>
<interface name="fr.pastille.Fullscreen">
  <method name="SetFullscreen">
    <arg name="fullscreen" type="b" direction="in"/>
  </method>
</interface>
</node>"""
# Script KWin : surveille l'etat plein ecran des fenetres et previent Pastille
# par D-Bus. Si le scripting KWin n'est pas disponible, Pastille ne masque rien.
FULLSCREEN_JS = r"""
var WS = workspace;
var SERVICE = 'fr.pastille.Fullscreen';
var PATH = '/Fullscreen';
var IFACE = 'fr.pastille.Fullscreen';

function anyFullscreen() {
    try {
        var wins = WS.windowList();
        for (var i = 0; i < wins.length; i++) {
            var w = wins[i];
            try {
                if (w.fullScreen) { return true; }
            } catch (e) {}
        }
    } catch (e) {}
    return false;
}

function sendState() {
    try {
        callDBus(SERVICE, PATH, IFACE, 'SetFullscreen', anyFullscreen());
    } catch (e) {}
}

function watchWindow(w) {
    try { w.fullScreenChanged.connect(sendState); } catch (e) {}
}

var initialWindows = WS.windowList();
for (var i = 0; i < initialWindows.length; i++) { watchWindow(initialWindows[i]); }
try { WS.windowAdded.connect(function(w) { watchWindow(w); sendState(); }); } catch (e) {}
try { WS.windowRemoved.connect(function(w) { sendState(); }); } catch (e) {}
try { WS.windowActivated.connect(function(w) { sendState(); }); } catch (e) {}
sendState();
"""

TOOL_TITLES = {
    "media": "Média",
    "clock": "Horloge",
    "timer": "Minuteur",
    "calc": "Calculatrice",
    "notes": "Notes",
    "system": "Système",
    "controls": "Contrôles",
    "screenshot": "Capture",
    "clipboard": "Presse-papiers",
}
TAB_CLASSES = {
    "media": MediaTab,
    "clock": ClockTab,
    "timer": TimerTab,
    "calc": CalcTab,
    "notes": NotesTab,
    "system": SystemTab,
    "controls": ControlsTab,
    "screenshot": ScreenshotTab,
    "clipboard": ClipboardTab,
}
LATER_TITLES = {
    "calendar": "Calendrier / Agenda",
    "launcher": "Lanceur rapide",
    "qrcode": "QR code",
}
DEFAULT_ACCENT = (142, 166, 255)


# --------------------------------------------------------------------------
# Outils couleur / CSS
# --------------------------------------------------------------------------
def parse_hex(color):
    text = str(color or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return None
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c))) for c in rgb)


def rgba(rgb, alpha):
    return "rgba(%d, %d, %d, %.2f)" % (rgb[0], rgb[1], rgb[2], alpha)


def lighten(rgb, factor):
    return tuple(round(c + (255 - c) * factor) for c in rgb)


def darken(rgb, factor):
    return tuple(round(c * (1.0 - factor)) for c in rgb)


def second_accent(rgb):
    """Couleur d'accent secondaire (degrade), proche du couple par defaut."""
    h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    h2 = (h + 0.095) % 1.0
    s2 = max(0.30, min(1.0, s))
    v2 = max(0.85, min(1.0, v))
    r, g, b = colorsys.hsv_to_rgb(h2, s2, v2)
    return (round(r * 255), round(g * 255), round(b * 255))


def palette_css(light, accent):
    a1 = accent
    a2 = second_accent(accent)
    a1l = lighten(a1, 0.14)
    a2l = lighten(a2, 0.14)
    on_accent = "#10121b"
    if light:
        colors = {
            "accent1": hex_color(a1),
            "accent2": hex_color(a2),
            "accent1_light": hex_color(a1l),
            "accent2_light": hex_color(a2l),
            "on_accent": on_accent,
            "bg": "rgba(248, 249, 253, 0.95)",
            "bg_hover": "rgba(255, 255, 255, 0.99)",
            "border": "rgba(20, 22, 35, 0.12)",
            "border_hover": "rgba(20, 22, 35, 0.24)",
            "fg": "#14161f",
            "fg_soft": "rgba(24, 27, 42, 0.75)",
            "fg_dim": "rgba(24, 27, 42, 0.62)",
            "fg_faint": "rgba(24, 27, 42, 0.48)",
            "disabled": "rgba(24, 27, 42, 0.32)",
            "surface": "rgba(20, 22, 35, 0.05)",
            "surface_hover": "rgba(20, 22, 35, 0.10)",
            "surface_active": "rgba(20, 22, 35, 0.15)",
            "surface_border": "rgba(20, 22, 35, 0.09)",
            "surface_border_hover": "rgba(20, 22, 35, 0.18)",
            "track": "rgba(20, 22, 35, 0.12)",
            "entry_bg": "rgba(20, 22, 35, 0.05)",
            "entry_border": "rgba(20, 22, 35, 0.12)",
            "accent_soft": rgba(a1, 0.16),
            "accent_border": rgba(a1, 0.45),
            "accent_focus": rgba(a1, 0.85),
            "accent_sel": rgba(a1, 0.40),
            "art1": rgba(a1, 0.16),
            "art2": rgba(a2, 0.16),
            "glyph": hex_color(darken(a1, 0.25)),
            "section": hex_color(darken(a1, 0.35)),
            "scrollbar": "rgba(20, 22, 35, 0.25)",
            "notes_bg": "rgba(20, 22, 35, 0.03)",
            "settings_bg": "#f3f4fa",
            "band_handle": "rgba(20, 22, 35, 0.30)",
        }
    else:
        colors = {
            "accent1": hex_color(a1),
            "accent2": hex_color(a2),
            "accent1_light": hex_color(a1l),
            "accent2_light": hex_color(a2l),
            "on_accent": on_accent,
            "bg": "rgba(13, 14, 21, 0.90)",
            "bg_hover": "rgba(27, 29, 44, 0.95)",
            "border": "rgba(255, 255, 255, 0.11)",
            "border_hover": "rgba(255, 255, 255, 0.24)",
            "fg": "#ffffff",
            "fg_soft": "rgba(230, 233, 248, 0.72)",
            "fg_dim": "rgba(226, 229, 242, 0.60)",
            "fg_faint": "rgba(226, 229, 242, 0.45)",
            "disabled": "rgba(230, 233, 248, 0.30)",
            "surface": "rgba(255, 255, 255, 0.06)",
            "surface_hover": "rgba(255, 255, 255, 0.11)",
            "surface_active": "rgba(255, 255, 255, 0.16)",
            "surface_border": "rgba(255, 255, 255, 0.09)",
            "surface_border_hover": "rgba(255, 255, 255, 0.16)",
            "track": "rgba(255, 255, 255, 0.10)",
            "entry_bg": "rgba(255, 255, 255, 0.07)",
            "entry_border": "rgba(255, 255, 255, 0.10)",
            "accent_soft": rgba(a1, 0.20),
            "accent_border": rgba(a1, 0.45),
            "accent_focus": rgba(a1, 0.85),
            "accent_sel": rgba(a1, 0.55),
            "art1": rgba(a1, 0.22),
            "art2": rgba(a2, 0.22),
            "glyph": hex_color(lighten(a1, 0.35)),
            "section": hex_color(lighten(a1, 0.25)),
            "scrollbar": "rgba(255, 255, 255, 0.18)",
            "notes_bg": "rgba(255, 255, 255, 0.03)",
            "settings_bg": "#161822",
            "band_handle": "rgba(255, 255, 255, 0.38)",
        }
    return "\n".join("@define-color %s %s;" % (k, v) for k, v in colors.items())


def ease_out_back(t):
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def socket_path():
    if os.name == "nt":
        return os.path.join(tempfile.gettempdir(), "pastille.sock")
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(base, "pastille-%d.sock" % os.getuid())


def send_command(command):
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(0.6)
        sock.connect(socket_path())
        sock.sendall(command.encode("utf-8"))
        sock.close()
        return True
    except Exception:
        return False


class Pastille(Gtk.Application):
    def __init__(self, start_open=False, start_tab=None, start_settings=False):
        super().__init__(
            application_id="fr.pastille.Pastille",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.start_open = start_open
        self.start_tab = start_tab
        self.start_settings = start_settings
        self.expanded = False
        self.pinned = False
        self.state = "hidden"
        self.pill_shown = False
        self._hovering = False
        self._hide_when_done = False
        self._hide_pill_src = 0
        self._hover_src = 0
        self._hover_t0 = 0.0
        self._hover_dur = 0.6
        self._pill_from_user = False
        self._pill_requires_reentry = False
        self._band_hover = False
        self._capture_state = None
        self._keep_startup_tab = False
        self.current_key = None
        self.tabs = {}
        self.tab_buttons = []
        self.tab_bar = None
        self.css_provider = None
        self.settings_window = None
        self.indicator = None
        self.tray_menu = None
        self._server = None
        self._server_channel = None
        self._collapse_src = 0
        self._animating = False
        self._anim_t0 = 0.0
        self._anim_dur = ANIM_DURATION
        self._anim_from = (COLLAPSED_W, COLLAPSED_H)
        self._anim_to = (COLLAPSED_W, COLLAPSED_H)
        self._cur = [COLLAPSED_W, COLLAPSED_H]
        self.media_state = None
        self._media_refresh_src = 0
        self._mapped_at = 0.0
        self._wallpaper_cache = None
        self._debug = bool(os.environ.get("PASTILLE_DEBUG"))
        self._fullscreen = False
        self._timer_was_active = False
        self._fs_bus_owner_id = 0
        self._fs_reg_id = 0
        self._fs_conn = None
        self._fs_script_path = None
        self._fs_script_loaded = False

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def do_activate(self):
        self.config = config_mod.load()
        i18n.set_language(self.config.get("language", "auto"))
        self.mpris = services.Mpris()
        self.stats = services.SystemStats()
        self.audio = services.Audio()
        self.awakener = services.Awakener()

        win = Gtk.ApplicationWindow(application=self)
        win.set_title("Pastille")
        win.set_decorated(False)
        win.set_resizable(True)
        win.set_app_paintable(True)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.get_style_context().add_class("island-window")
        if os.path.exists(ICON_SRC):
            try:
                win.set_icon_from_file(ICON_SRC)
            except Exception:
                pass
        screen = win.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            win.set_visual(visual)
        win.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.KEY_PRESS_MASK
            | Gdk.EventMask.FOCUS_CHANGE_MASK
        )

        GtkLayerShell.init_for_window(win)
        GtkLayerShell.set_namespace(win, "pastille")
        GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_margin(win, GtkLayerShell.Edge.TOP, TOP_MARGIN)
        GtkLayerShell.set_exclusive_zone(win, 0)
        GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)

        self.win = win
        self._build_band()
        self._apply_screen()
        self._load_css(screen)

        self.pill_page = self._build_pill()
        self.panel_page = self._build_panel(win)

        self.stack = Gtk.Stack()
        self.stack.set_name("island")
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.stack.add_named(self.pill_page, "pill")
        self.stack.add_named(self.panel_page, "panel")
        self.stack.set_visible_child_name("pill")
        self.root_ctx = self.stack.get_style_context()
        self.root_ctx.add_class("collapsed")
        win.add(self.stack)

        self._build_menu()

        win.connect("enter-notify-event", self._on_enter)
        win.connect("leave-notify-event", self._on_leave)
        win.connect("button-press-event", self._on_button_press)
        win.connect("key-press-event", self._on_key_press)
        win.connect("focus-out-event", self._on_focus_out)
        win.connect("destroy", lambda *_: self._shutdown())

        # Choix de l'onglet initial
        keys = self.active_keys()
        if not keys:
            keys = ["media"]
            self.config["tools"]["media"]["enabled"] = True
        initial = self._open_target_tab() or keys[0]
        if self.start_tab in keys:
            initial = self.start_tab
            self._keep_startup_tab = bool(self.start_open)
        self.current_key = None
        self._select_tab_key(initial, persist=False)

        self.win.set_default_size(HIDDEN_W, HIDDEN_H)
        self.win.show_all()
        self.panel_page.hide()
        self.win.get_window().resize(HIDDEN_W, HIDDEN_H)
        self._mapped_at = time.monotonic()
        self._enter_hidden_now()

        # Horloge + pastille
        self._update_clock()
        self._poll_media_now()
        self.refresh_pill()

        GLib.timeout_add(250, self._fast_tick)
        GLib.timeout_add(1000, self._slow_tick)
        GLib.timeout_add(1500, self._poll_media)
        GLib.timeout_add(1600, self._watch_system_theme)

        self._setup_tray()
        self._start_server()
        self._setup_fullscreen_watch()

        if self.start_open:
            GLib.timeout_add(120, self._startup_open)
        if self.start_settings:
            GLib.timeout_add(260, self._startup_settings)

    def _build_band(self):
        """Zone d'approche en haut au centre : une petite barre visible apparait au survol."""
        band = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        band.set_title("Pastille")
        band.set_decorated(False)
        band.set_app_paintable(True)
        band.set_skip_taskbar_hint(True)
        band.set_skip_pager_hint(True)
        band.set_accept_focus(False)
        band.get_style_context().add_class("band-window")
        screen = band.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None:
            band.set_visual(visual)
        band.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
        )
        GtkLayerShell.init_for_window(band)
        GtkLayerShell.set_namespace(band, "pastille-band")
        GtkLayerShell.set_layer(band, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(band, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(band, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(band, GtkLayerShell.Edge.TOP, 0)
        GtkLayerShell.set_margin(band, GtkLayerShell.Edge.LEFT, self._band_left_margin())
        GtkLayerShell.set_exclusive_zone(band, 0)
        GtkLayerShell.set_keyboard_mode(band, GtkLayerShell.KeyboardMode.NONE)
        handle = Gtk.Box()
        handle.set_name("band-handle")
        handle.set_size_request(HANDLE_W, HANDLE_H)
        handle.set_halign(Gtk.Align.CENTER)
        handle.set_valign(Gtk.Align.START)
        band.add(handle)
        band.connect("enter-notify-event", self._on_band_enter)
        band.connect("leave-notify-event", self._on_band_leave)
        band.connect("motion-notify-event", self._on_band_motion)
        band.connect("button-press-event", self._on_band_press)
        band.set_default_size(HANDLE_W, HANDLE_H)
        self.band = band
        self.band_handle = handle
        band.show_all()

    @staticmethod
    def _band_left_margin(monitor=None):
        try:
            display = Gdk.Display.get_default()
            if monitor is None:
                monitor = display.get_monitor(0)
            geo = monitor.get_geometry()
            return max(0, geo.x + (geo.width - HANDLE_W) // 2)
        except Exception:
            return 640

    def _band_set_handle(self, visible):
        # La barre est toujours visible au repos ; rien a faire ici.
        self._band_hover = bool(visible)

    def _band_trigger(self):
        if time.monotonic() - self._mapped_at < 0.4:
            return
        if self.state == "hidden":
            self._show_pill(from_user=True)

    def _on_band_enter(self, _widget, event):
        if self._debug:
            print(
                "band enter detail=%s x=%.0f y=%.0f size=%sx%s"
                % (
                    event.detail,
                    event.x,
                    event.y,
                    self.band.get_allocated_width(),
                    self.band.get_allocated_height(),
                ),
                file=sys.stderr,
            )
        if event.detail == Gdk.NotifyType.INFERIOR:
            return False
        self._band_trigger()
        return False

    def _on_band_motion(self, _widget, _event):
        self._band_trigger()
        return False

    def _on_band_leave(self, _widget, event):
        if self._debug:
            print("band leave detail=%s" % event.detail, file=sys.stderr)
        return False

    def _on_band_press(self, _widget, event):
        if event.button == 1 and self.state == "hidden":
            self._band_trigger()
            return True
        return False

    def _startup_open(self):
        self.expand(pin=True)
        return False

    def _startup_settings(self):
        self.open_settings()
        return False

    def tool_title(self, key):
        return tr(TOOL_TITLES.get(key, key))

    def later_title(self, key):
        return tr(LATER_TITLES.get(key, key))

    def active_keys(self):
        return [
            key
            for key in self.config.get("order", [])
            if key in TAB_CLASSES and self.config["tools"].get(key, {}).get("enabled")
        ]

    def _build_pill(self):
        overlay = Gtk.Overlay()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_name("pillbox")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        dot = Gtk.Box()
        dot.set_name("dot")
        dot.set_size_request(8, 8)
        dot.set_valign(Gtk.Align.CENTER)
        box.pack_start(dot, False, False, 0)
        self.pill_time = Gtk.Label(label="--:--")
        self.pill_time.set_name("pill-time")
        box.pack_start(self.pill_time, False, False, 0)
        self.pill_ctx = Gtk.Label(label="")
        self.pill_ctx.set_name("pill-ctx")
        self.pill_ctx.set_ellipsize(Pango.EllipsizeMode.END)
        self.pill_ctx.set_max_width_chars(20)
        self.pill_ctx.set_width_chars(1)
        box.pack_start(self.pill_ctx, True, True, 0)
        overlay.add(box)
        # Fine barre de progression du delai d'ouverture (mode Survol).
        self.pill_progress = Gtk.ProgressBar()
        self.pill_progress.set_name("pill-progress")
        self.pill_progress.set_show_text(False)
        self.pill_progress.set_valign(Gtk.Align.END)
        self.pill_progress.set_halign(Gtk.Align.FILL)
        self.pill_progress.set_margin_start(26)
        self.pill_progress.set_margin_end(26)
        self.pill_progress.set_margin_bottom(3)
        self.pill_progress.set_size_request(-1, 3)
        self.pill_progress.set_no_show_all(True)
        self.pill_progress.hide()
        overlay.add_overlay(self.pill_progress)
        overlay.set_overlay_pass_through(self.pill_progress, True)
        return overlay

    def _build_panel(self, win):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.set_name("panel")
        panel.set_halign(Gtk.Align.FILL)
        panel.set_valign(Gtk.Align.FILL)

        header = Gtk.Box(spacing=10)
        header.set_margin_start(4)
        header.set_margin_end(4)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.clock_big = Gtk.Label(label="--:--", xalign=0)
        self.clock_big.set_name("clock-big")
        self.date_lbl = Gtk.Label(label="", xalign=0)
        self.date_lbl.set_name("date")
        left.pack_start(self.clock_big, False, False, 0)
        left.pack_start(self.date_lbl, False, False, 0)
        header.pack_start(left, True, True, 0)

        self.pin_btn = Gtk.Button(label="")
        self.pin_btn.set_focus_on_click(False)
        self.pin_btn.get_style_context().add_class("ghost")
        self.pin_btn.connect("clicked", self._on_pin_clicked)
        header.pack_end(self.pin_btn, False, False, 0)

        self.close_btn = Gtk.Button(label=tr("Réduire"))
        self.close_btn.set_focus_on_click(False)
        self.close_btn.get_style_context().add_class("ghost")
        self.close_btn.connect("clicked", lambda *_: self.collapse())
        header.pack_end(self.close_btn, False, False, 0)

        self.gear_btn = Gtk.Button(label="⚙")
        self.gear_btn.set_focus_on_click(False)
        self.gear_btn.get_style_context().add_class("ghost")
        self.gear_btn.set_tooltip_text(tr("Réglages"))
        self.gear_btn.connect("clicked", lambda *_: self.open_settings())
        header.pack_end(self.gear_btn, False, False, 0)
        panel.pack_start(header, False, False, 0)

        self.tab_bar = Gtk.Box(spacing=4)
        panel.pack_start(self.tab_bar, False, False, 0)
        self._rebuild_tab_bar()

        self.content = Gtk.Stack()
        self.content.set_name("content")
        self.content.set_transition_type(Gtk.StackTransitionType.NONE)
        panel.pack_start(self.content, True, True, 0)
        return panel

    def _rebuild_tab_bar(self):
        if self.tab_bar is None:
            return
        for child in self.tab_bar.get_children():
            self.tab_bar.remove(child)
        self.tab_buttons = []
        for key in self.active_keys():
            btn = Gtk.Button(label=self.tool_title(key))
            btn.set_focus_on_click(False)
            btn.get_style_context().add_class("tab")
            btn.connect("clicked", self._on_tab_clicked, key)
            self.tab_bar.pack_start(btn, True, True, 0)
            self.tab_buttons.append((key, btn))
        self.tab_bar.show_all()
        self._sync_tab_buttons()

    def _build_menu(self):
        self.menu = Gtk.Menu()
        self.menu_item_open = Gtk.MenuItem(label=tr("Ouvrir Pastille"))
        self.menu_item_open.connect("activate", lambda *_: self.expand(pin=True))
        self.menu_item_settings = Gtk.MenuItem(label=tr("Réglages"))
        self.menu_item_settings.connect("activate", lambda *_: self.open_settings())
        self.menu_item_quit = Gtk.MenuItem(label=tr("Quitter"))
        self.menu_item_quit.connect("activate", lambda *_: self.quit_app())
        for item in (self.menu_item_open, self.menu_item_settings, self.menu_item_quit):
            self.menu.append(item)
        self.menu.show_all()

    # ------------------------------------------------------------------
    # Apparence : theme, accent, CSS
    # ------------------------------------------------------------------
    def _compute_palette(self):
        theme = self.config.get("theme", "system")
        light = False
        if theme == "light":
            light = True
        elif theme == "system":
            try:
                settings = Gtk.Settings.get_default()
                light = not bool(settings.get_property("gtk-application-prefer-dark-theme"))
            except Exception:
                light = False
        accent_cfg = self.config.get("accent", {})
        rgb = None
        if accent_cfg.get("mode") == "wallpaper":
            if self._wallpaper_cache is None:
                self._wallpaper_cache = services.wallpaper_accent() or ""
            rgb = parse_hex(self._wallpaper_cache) if self._wallpaper_cache else None
        if rgb is None:
            rgb = parse_hex(accent_cfg.get("color")) or DEFAULT_ACCENT
        return light, rgb

    def _load_css(self, screen=None):
        screen = screen or Gdk.Screen.get_default()
        if self.css_provider is not None:
            Gtk.StyleContext.remove_provider_for_screen(screen, self.css_provider)
            self.css_provider = None
        light, accent = self._compute_palette()
        self.is_light = light
        try:
            with open(os.path.join(HERE, "style.css"), "r", encoding="utf-8") as handle:
                body = handle.read()
        except Exception as exc:
            print("Pastille: CSS introuvable: %s" % exc, file=sys.stderr)
            body = ""
        css_text = palette_css(light, accent) + "\n" + body
        provider = Gtk.CssProvider()
        try:
            provider.load_from_data(css_text.encode("utf-8"))
        except Exception as exc:
            print("Pastille: CSS invalide: %s" % exc, file=sys.stderr)
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.css_provider = provider
        self.palette = (light, accent)

    def _watch_system_theme(self):
        if self.config.get("theme") == "system":
            light, _accent = self._compute_palette()
            if light != getattr(self, "is_light", None):
                self._load_css()
        return True

    # ------------------------------------------------------------------
    # Ecran
    # ------------------------------------------------------------------
    @staticmethod
    def monitor_key(monitor):
        geo = monitor.get_geometry()
        model = monitor.get_model() or "ecran"
        return "%s (%dx%d)" % (model, geo.width, geo.height)

    def _apply_screen(self):
        display = Gdk.Display.get_default()
        if display is None:
            return
        try:
            monitors = [display.get_monitor(i) for i in range(display.get_n_monitors())]
        except Exception:
            return
        if not monitors:
            return
        wanted = self.config.get("screen", "primary")
        chosen = None
        if wanted and wanted != "primary":
            for monitor in monitors:
                if self.monitor_key(monitor) == wanted:
                    chosen = monitor
                    break
        if chosen is None:
            for monitor in monitors:
                if monitor.is_primary():
                    chosen = monitor
                    break
        if chosen is None:
            chosen = monitors[0]
        try:
            GtkLayerShell.set_monitor(self.win, chosen)
            if getattr(self, "band", None) is not None:
                GtkLayerShell.set_monitor(self.band, chosen)
                GtkLayerShell.set_margin(
                    self.band, GtkLayerShell.Edge.LEFT, self._band_left_margin(chosen)
                )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Etat / animation
    # ------------------------------------------------------------------
    def _apply_size(self, width, height):
        gdk_window = self.win.get_window()
        if gdk_window is not None:
            gdk_window.resize(int(width), int(height))

    def _animate_to(self, width, height):
        self._anim_from = (self._cur[0], self._cur[1])
        self._anim_to = (width, height)
        if self._anim_from == self._anim_to and not self._animating:
            return
        try:
            if not Gtk.Settings.get_default().get_property("gtk-enable-animations"):
                self._anim_dur = 0.01
            else:
                self._anim_dur = ANIM_DURATION
        except Exception:
            self._anim_dur = ANIM_DURATION
        self._anim_t0 = time.monotonic()
        if not self._animating:
            self._animating = True
            self.win.add_tick_callback(self._on_frame)

    def _on_frame(self, _widget, _clock):
        if not self._animating:
            return False
        elapsed = time.monotonic() - self._anim_t0
        t = elapsed / max(0.001, self._anim_dur)
        if t >= 1.0:
            width, height = self._anim_to
            self._animating = False
        else:
            eased = ease_out_back(t)
            width = self._anim_from[0] + (self._anim_to[0] - self._anim_from[0]) * eased
            height = self._anim_from[1] + (self._anim_to[1] - self._anim_from[1]) * eased
            width = max(80, round(width))
            height = max(6, round(height))
        self._cur = [round(width), round(height)]
        self._apply_size(self._cur[0], self._cur[1])
        if not self._animating:
            self._on_anim_done()
            return False
        return True

    def _on_anim_done(self):
        if self.state == "panel":
            return
        if self._hide_when_done and not self._timer_active():
            self._enter_hidden_now()
            return
        self.root_ctx.remove_class("hidden")
        self.root_ctx.add_class("collapsed")
        self.root_ctx.remove_class("expanded")
        self.win.show()
        self.stack.show()
        self.pill_page.show_all()
        self.stack.set_visible_child_name("pill")

    # -- etats : cachee / pilule / panneau ---------------------------------
    def _timer_active(self):
        tab = self.tabs.get("timer")
        if tab is None:
            return False
        try:
            return tab.pill_text() is not None
        except Exception:
            return False

    def _set_hover_effect(self, active):
        if active == self._hovering:
            return
        self._hovering = active
        if active:
            self.root_ctx.add_class("hovered")
            if self.state == "pill":
                self._hide_when_done = False
                self._animate_to(HOVER_W, HOVER_H)
        else:
            self.root_ctx.remove_class("hovered")
            if self.state == "pill":
                self._animate_to(COLLAPSED_W, COLLAPSED_H)

    def _cancel_hover(self, hide_progress=True):
        if self._hover_src:
            try:
                GLib.source_remove(self._hover_src)
            except Exception:
                pass
            self._hover_src = 0
        if hide_progress and getattr(self, "pill_progress", None) is not None:
            self.pill_progress.hide()
            self.pill_progress.set_fraction(0.0)

    def _start_hover_countdown(self):
        if self._debug:
            print("hover countdown start", file=sys.stderr)
        if self.config.get("open_mode", "click") != "hover":
            return
        if not self._pill_from_user or self._pill_requires_reentry:
            return
        self._cancel_hover()
        try:
            delay = float(self.config.get("hover_delay", 0.6))
        except (TypeError, ValueError):
            delay = 0.6
        self._hover_dur = max(0.2, min(2.0, delay))
        self._hover_t0 = time.monotonic()
        self.pill_progress.set_fraction(0.0)
        self.pill_progress.show()
        self._hover_src = GLib.timeout_add(40, self._hover_tick)

    def _hover_tick(self):
        if (
            self.state != "pill"
            or not self._pill_from_user
            or self.config.get("open_mode", "click") != "hover"
        ):
            self._hover_src = 0
            self._cancel_hover()
            return False
        elapsed = time.monotonic() - self._hover_t0
        frac = elapsed / max(0.05, self._hover_dur)
        if frac >= 1.0:
            self._hover_src = 0
            self.pill_progress.hide()
            self.pill_progress.set_fraction(0.0)
            self.expand(pin=False)
            return False
        self.pill_progress.set_fraction(max(0.0, min(1.0, frac)))
        return True

    def _enter_hidden_now(self):
        if self._debug:
            print("state->hidden", file=sys.stderr)
        if self.expanded and self.current_key:
            self._hide_current_tab()
        self._cancel_hide_pill()
        self._cancel_hover()
        self._animating = False
        self._hide_when_done = False
        self._hovering = False
        self._pill_from_user = False
        self._pill_requires_reentry = False
        self.expanded = False
        self.pinned = False
        self.stack.set_visible_child_name("pill")
        self.state = "hidden"
        self.pill_shown = False
        self.root_ctx.remove_class("expanded")
        self.root_ctx.remove_class("collapsed")
        self.root_ctx.remove_class("hovered")
        self.root_ctx.add_class("hidden")
        self.pill_page.hide()
        self.panel_page.hide()
        GtkLayerShell.set_margin(self.win, GtkLayerShell.Edge.TOP, 0)
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.NONE)
        self._cur = [HIDDEN_W, HIDDEN_H]
        self._apply_size(HIDDEN_W, HIDDEN_H)
        self.win.hide()
        self._band_set_handle(False)
        if getattr(self, "band", None) is not None:
            if self._fullscreen_suppressed():
                self.band.hide()
            else:
                self.band.show_all()

    def _show_pill(self, from_user=True):
        if self._debug:
            print("state->pill from_user=%s" % from_user, file=sys.stderr)
        if self.state == "panel" or self.state == "pill":
            return
        if self._fullscreen_suppressed():
            return
        self._cancel_hide_pill()
        self._cancel_hover()
        self._hide_when_done = False
        self.state = "pill"
        self.expanded = False
        self.pill_shown = True
        self._pill_from_user = bool(from_user)
        self._pill_requires_reentry = False
        self._band_set_handle(False)
        if getattr(self, "band", None) is not None:
            self.band.hide()
        self.win.show()
        self.stack.show()
        self.root_ctx.remove_class("hidden")
        self.root_ctx.remove_class("hovered")
        self.root_ctx.add_class("collapsed")
        self.root_ctx.remove_class("expanded")
        self.panel_page.hide()
        self.pill_page.show_all()
        self.stack.set_visible_child_name("pill")
        GtkLayerShell.set_margin(self.win, GtkLayerShell.Edge.TOP, TOP_MARGIN)
        self._animate_to(COLLAPSED_W, COLLAPSED_H)
        if self.config.get("open_mode", "click") == "hover" and self._pill_from_user:
            self._start_hover_countdown()
        elif not self._timer_active():
            self._schedule_hide_pill(PILL_HIDE_DELAY)

    def _schedule_hide_pill(self, delay=PILL_HIDE_DELAY):
        self._cancel_hide_pill()
        self._hide_pill_src = GLib.timeout_add(delay, self._maybe_hide_pill)

    def _maybe_hide_pill(self):
        self._hide_pill_src = 0
        if self.state == "pill" and not self._hovering and not self._timer_active():
            self._enter_hidden_now()
        return False

    def _cancel_hide_pill(self):
        if self._hide_pill_src:
            GLib.source_remove(self._hide_pill_src)
            self._hide_pill_src = 0

    def _open_target_tab(self):
        keys = self.active_keys()
        if not keys:
            return None
        wanted = self.config.get("open_tab", "media")
        if wanted == "last":
            last = self.config.get("last_tab")
            return last if last in keys else keys[0]
        if wanted in keys:
            return wanted
        if "media" in keys:
            return "media"
        return keys[0]

    def _apply_open_tab(self):
        target = self._open_target_tab()
        if not target or target == self.current_key:
            return
        old = self.current_key
        if old:
            self._hide_tab(old)
        self._ensure_tab(target)
        self.current_key = target
        self._sync_tab_buttons()
        if hasattr(self, "content"):
            self.content.set_visible_child_name(target)

    def expand(self, pin=False, apply_open_tab=True):
        if self._debug:
            print("state->panel pin=%s tab=%s" % (pin, self.current_key), file=sys.stderr)
        self._cancel_collapse()
        self._cancel_hide_pill()
        self._cancel_hover()
        self._hide_when_done = False
        if self._fullscreen_suppressed():
            return
        if pin:
            self.pinned = True
        if self.state == "panel":
            self._sync_pin()
            return
        self.state = "panel"
        self.expanded = True
        self.pill_shown = False
        self._hovering = False
        self._pill_from_user = False
        self._pill_requires_reentry = False
        self._band_set_handle(False)
        self.root_ctx.remove_class("hidden")
        self.root_ctx.remove_class("collapsed")
        self.root_ctx.remove_class("hovered")
        self.root_ctx.add_class("expanded")
        if getattr(self, "band", None) is not None:
            self.band.hide()
        self.win.show()
        self.stack.show()
        self.panel_page.show_all()
        self.pill_page.hide()
        self.stack.set_visible_child_name("panel")
        GtkLayerShell.set_margin(self.win, GtkLayerShell.Edge.TOP, TOP_MARGIN)
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.ON_DEMAND)
        if apply_open_tab:
            if self._keep_startup_tab:
                self._keep_startup_tab = False
            else:
                self._apply_open_tab()
        self._show_current_tab()
        self._animate_to(EXPANDED_W, EXPANDED_H)
        self._sync_pin()

    def collapse(self):
        if self._debug:
            print("collapse->pill", file=sys.stderr)
        self._cancel_collapse()
        self._cancel_hide_pill()
        self._cancel_hover()
        if self.state != "panel":
            return
        self.expanded = False
        self.pinned = False
        self._hide_current_tab()
        self._sync_pin()
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.NONE)
        self.state = "pill"
        self.pill_shown = True
        self._hovering = False
        self._pill_from_user = True
        self._pill_requires_reentry = True
        self._hide_when_done = True
        self.root_ctx.remove_class("expanded")
        self.root_ctx.remove_class("hovered")
        self.root_ctx.add_class("collapsed")
        self.stack.show()
        self.panel_page.hide()
        self.pill_page.show_all()
        self.stack.set_visible_child_name("pill")
        self._animate_to(COLLAPSED_W, COLLAPSED_H)

    def _sync_pin(self):
        ctx = self.pin_btn.get_style_context()
        if self.pinned:
            self.pin_btn.set_label(tr("Épinglé"))
            ctx.add_class("active")
        else:
            self.pin_btn.set_label(tr("Épingler"))
            ctx.remove_class("active")

    # ------------------------------------------------------------------
    # Evenements pointeur / clavier
    # ------------------------------------------------------------------
    def _on_enter(self, _widget, event):
        if self._debug:
            print(
                "enter state=%s detail=%s x=%.0f y=%.0f"
                % (self.state, event.detail, event.x, event.y),
                file=sys.stderr,
            )
        if event.detail in (Gdk.NotifyType.INFERIOR, Gdk.NotifyType.VIRTUAL):
            return False
        if time.monotonic() - self._mapped_at < 0.4:
            return False
        self._cancel_collapse()
        self._cancel_hide_pill()
        if self.state == "hidden":
            self._show_pill(from_user=True)
            return False
        if self.state == "pill":
            self._set_hover_effect(True)
            if self._hover_src == 0:
                self._start_hover_countdown()
        return False

    def _on_leave(self, _widget, event):
        if self._debug:
            print("leave state=%s detail=%s" % (self.state, event.detail), file=sys.stderr)
        if event.detail in (Gdk.NotifyType.INFERIOR, Gdk.NotifyType.VIRTUAL):
            return False
        # Un menu deroulant ou une popup ouverte garde le pointeur : la fenetre
        # principale recoit alors un leave alors que la souris est encore dessus.
        try:
            if Gtk.grab_get_current() is not None:
                return False
        except Exception:
            pass
        if self.state == "pill":
            self._set_hover_effect(False)
            self._pill_requires_reentry = False
            self._cancel_hover()
            if not self._timer_active() or self._hovering:
                self._schedule_hide_pill()
        elif self.state == "panel" and not self.pinned:
            self._schedule_collapse(PANEL_COLLAPSE_DELAY)
        return False

    def _on_focus_out(self, _widget, _event):
        if self._debug:
            print("focus-out", file=sys.stderr)
        try:
            if Gtk.grab_get_current() is not None:
                return False
        except Exception:
            pass
        if self.expanded and self.pinned and not self._settings_is_visible():
            self.pinned = False
            self._sync_pin()
            self._schedule_collapse(160)
        return False

    def _schedule_collapse(self, delay=PANEL_COLLAPSE_DELAY):
        self._cancel_collapse()
        self._collapse_src = GLib.timeout_add(delay, self._maybe_collapse)

    def _maybe_collapse(self):
        self._collapse_src = 0
        if self.expanded and not self.pinned:
            self.collapse()
        return False

    def _cancel_collapse(self):
        if self._collapse_src:
            GLib.source_remove(self._collapse_src)
            self._collapse_src = 0

    def _on_button_press(self, _widget, event):
        if event.button == 3:
            self.menu.popup_at_pointer(event)
            return True
        if event.button == 1:
            if self.state == "hidden":
                self._show_pill(from_user=True)
                return True
            if self.state == "pill":
                # Ouvre le grand panneau, non epingle, sans attendre le delai.
                self._cancel_hover()
                self.expand(pin=False)
                return True
            # Clic n'importe ou dans le panneau (hors widget interactif) :
            # epingle s'il ne l'est pas, desepingle sinon.
            self.pinned = not self.pinned
            self._sync_pin()
            return True
        return False

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.expanded:
                self.collapse()
                return True
        return False

    def _on_pin_clicked(self, _btn):
        self.pinned = not self.pinned
        self._sync_pin()

    # ------------------------------------------------------------------
    # Onglets
    # ------------------------------------------------------------------
    def _sync_tab_buttons(self):
        for key, btn in self.tab_buttons:
            ctx = btn.get_style_context()
            if key == self.current_key:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _ensure_tab(self, key):
        if key not in self.tabs and key in TAB_CLASSES:
            tab = TAB_CLASSES[key](self)
            self.tabs[key] = tab
            self.content.add_named(tab, key)
            tab.show_all()
        return self.tabs.get(key)

    def _on_tab_clicked(self, _btn, key):
        self.set_tab_key(key)

    def set_tab_key(self, key, persist=True):
        if key not in self.active_keys() or key == self.current_key:
            return
        old = self.current_key
        if self.expanded and old:
            self._hide_tab(old)
        self.current_key = key
        self._sync_tab_buttons()
        self._ensure_tab(key)
        if hasattr(self, "content"):
            self.content.set_visible_child_name(key)
        if self.expanded:
            self._show_current_tab()
        if persist and self.config.get("last_tab") != key:
            self.config["last_tab"] = key
            self.save_config()

    def _select_tab_key(self, key, persist=False):
        if key not in self.active_keys():
            keys = self.active_keys()
            if not keys:
                return
            key = keys[0]
        self.current_key = None
        self.set_tab_key(key, persist=persist)

    def _show_current_tab(self):
        tab = self.tabs.get(self.current_key)
        if tab is not None:
            tab.on_show()

    def _hide_current_tab(self):
        tab = self.tabs.get(self.current_key)
        if tab is not None:
            tab.on_hide()

    def _hide_tab(self, key):
        tab = self.tabs.get(key)
        if tab is not None:
            tab.on_hide()

    # ------------------------------------------------------------------
    # Configuration / application a chaud
    # ------------------------------------------------------------------
    def save_config(self):
        config_mod.save(self.config)

    def set_disk(self, mount):
        self.config["disk"] = mount
        self.save_config()
        tab = self.tabs.get("system")
        if tab is not None:
            tab.update()

    def apply_config(self):
        """Applique les reglages modifies (langue, theme, outils, ecran...)."""
        i18n.set_language(self.config.get("language", "auto"))
        if self.state != "hidden":
            self._enter_hidden_now()
        self._load_css()
        self._apply_screen()
        self._rebuild_tab_bar()
        keys = self.active_keys()
        if not keys:
            self.config["tools"]["media"]["enabled"] = True
            keys = ["media"]
            self._rebuild_tab_bar()
        if self.current_key not in keys:
            if self.expanded and self.current_key:
                self._hide_tab(self.current_key)
            self._select_tab_key(keys[0], persist=True)
        self.close_btn.set_label(tr("Réduire"))
        self._sync_pin()
        self.gear_btn.set_tooltip_text(tr("Réglages"))
        self.menu_item_open.set_label(tr("Ouvrir Pastille"))
        self.menu_item_settings.set_label(tr("Réglages"))
        self.menu_item_quit.set_label(tr("Quitter"))
        self._rebuild_tray_menu()
        self._update_clock()
        self.refresh_pill()
        for tab in self.tabs.values():
            if hasattr(tab, "retranslate"):
                tab.retranslate()
        self._apply_fullscreen_visibility()

    def open_settings(self):
        if self._debug:
            print("open settings", file=sys.stderr)
        if self.expanded:
            self.collapse()
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self)
        self.settings_window.refresh()
        self.settings_window.show_all()
        self.settings_window.present()

    def _settings_is_visible(self):
        return bool(self.settings_window is not None and self.settings_window.get_visible())

    # ------------------------------------------------------------------
    # Icone barre systeme (AppIndicator / StatusNotifier)
    # ------------------------------------------------------------------
    def _ensure_icon_installed(self):
        if not os.path.exists(ICON_SRC):
            return
        data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        folder = os.path.join(data_home, "icons", "hicolor", "scalable", "apps")
        target = os.path.join(folder, "pastille.svg")
        if os.path.exists(target):
            return
        try:
            os.makedirs(folder, exist_ok=True)
            shutil.copyfile(ICON_SRC, target)
        except Exception:
            pass

    def _fill_tray_menu(self):
        for child in self.tray_menu.get_children():
            self.tray_menu.remove(child)
        open_item = Gtk.MenuItem(label=tr("Ouvrir le panneau"))
        open_item.connect("activate", lambda *_: self.expand(pin=True))
        settings_item = Gtk.MenuItem(label=tr("Réglages"))
        settings_item.connect("activate", lambda *_: self.open_settings())
        quit_item = Gtk.MenuItem(label=tr("Quitter"))
        quit_item.connect("activate", lambda *_: self.quit_app())
        for item in (open_item, settings_item, quit_item):
            self.tray_menu.append(item)
        self.tray_menu.show_all()

    def _rebuild_tray_menu(self):
        if self.tray_menu is not None:
            self._fill_tray_menu()

    def _setup_tray(self):
        self.indicator = None
        try:
            gi.require_version("AppIndicator3", "0.1")
            from gi.repository import AppIndicator3  # noqa: E402
        except Exception:
            return
        try:
            self._ensure_icon_installed()
            self.indicator = AppIndicator3.Indicator.new(
                "fr.pastille.Pastille",
                "pastille",
                AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
            )
            self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
            self.tray_menu = Gtk.Menu()
            self._fill_tray_menu()
            self.indicator.set_menu(self.tray_menu)
        except Exception as exc:
            print("Pastille: icone barre systeme indisponible: %s" % exc, file=sys.stderr)
            self.indicator = None

    # ------------------------------------------------------------------
    # Instance unique (socket Unix local)
    # ------------------------------------------------------------------
    def _start_server(self):
        path = socket_path()
        try:
            if os.path.exists(path):
                os.unlink(path)
            self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._server.bind(path)
            self._server.listen(4)
            self._server.setblocking(False)
            self._server_channel = GLib.IOChannel.unix_new(self._server.fileno())
            GLib.io_add_watch(
                self._server_channel,
                GLib.PRIORITY_DEFAULT,
                GLib.IO_IN,
                self._on_socket_activity,
            )
        except Exception as exc:
            print("Pastille: socket indisponible: %s" % exc, file=sys.stderr)
            self._server = None

    def _on_socket_activity(self, _channel, _condition, *_args):
        if self._server is None:
            return False
        try:
            conn, _addr = self._server.accept()
        except Exception:
            return True
        message = ""
        try:
            conn.settimeout(0.3)
            message = conn.recv(256).decode("utf-8", "replace").strip()
        except Exception:
            message = ""
        try:
            conn.close()
        except Exception:
            pass
        if message:
            self._handle_command(message)
        return True

    def _handle_command(self, message):
        if self._debug:
            print("commande recue: %r" % message, file=sys.stderr)
        tokens = message.replace("\n", " ").split()
        open_panel = False
        tab_key = None
        for token in tokens:
            if token == "quit":
                self.quit_app()
                return
            if token == "settings":
                self.open_settings()
            elif token == "hide-settings":
                if self.settings_window is not None:
                    self.settings_window.hide()
            elif token == "open":
                open_panel = True
            elif token.startswith("tab="):
                tab_key = token.split("=", 1)[1].strip().lower()
        if tab_key and tab_key in self.active_keys():
            self.set_tab_key(tab_key)
        if open_panel:
            self.expand(pin=True, apply_open_tab=not bool(tab_key))

    # ------------------------------------------------------------------
    # Media / horloge / pastille
    # ------------------------------------------------------------------
    def suspend_for_capture(self):
        if self._debug:
            print("suspend capture state=%s" % self.state, file=sys.stderr)
        """Cache completement Pastille (pilule, panneau, barre) pendant une capture."""
        self._capture_state = {
            "state": self.state,
            "pinned": self.pinned,
            "tab": self.current_key,
        }
        self._enter_hidden_now()
        if getattr(self, "band", None) is not None:
            self.band.hide()
        if self.settings_window is not None:
            self.settings_window.hide()

    def resume_after_capture(self):
        if self._debug:
            print("resume capture prev=%s" % (self._capture_state or {}).get("state"), file=sys.stderr)
        prev = self._capture_state
        self._capture_state = None
        if not prev:
            return
        if prev.get("state") == "panel":
            tab = prev.get("tab")
            if tab in self.active_keys():
                self._select_tab_key(tab, persist=False)
            self.expand(pin=bool(prev.get("pinned")), apply_open_tab=False)
        elif prev.get("state") == "pill":
            self._show_pill(from_user=False)
        else:
            self._enter_hidden_now()

    def media_seek(self, name, target_seconds):
        """Deplace la lecture a la position demandee (MPRIS SetPosition puis Seek)."""
        state = self.media_state
        if not state or state.get("name") != name:
            return
        length = state.get("length") or 0
        if length <= 0 or state.get("status") not in ("Playing", "Paused"):
            return
        target_s = max(0.0, min(length / 1_000_000.0, float(target_seconds)))
        target_us = int(target_s * 1_000_000)
        ok = False
        if state.get("can_seek"):
            if state.get("trackid"):
                ok = self.mpris.set_position(name, state["trackid"], target_us)
            if not ok:
                current = state["position"]
                if state.get("status") == "Playing":
                    current += (time.monotonic() - state["fetched_at"]) * 1_000_000
                ok = self.mpris.seek(name, target_us - current)
        if ok:
            state["position"] = target_us
            state["fetched_at"] = time.monotonic()
            media_tab = self.tabs.get("media")
            if media_tab is not None:
                media_tab.set_state(state)
        if self._media_refresh_src:
            try:
                GLib.source_remove(self._media_refresh_src)
            except Exception:
                pass
        self._media_refresh_src = GLib.timeout_add(260, self._poll_media_later)

    def media_action(self, name, method):
        self.mpris.act(name, method)
        state = self.media_state
        if state and state.get("name") == name:
            if method == "Play":
                state["status"] = "Playing"
            elif method == "Pause":
                state["status"] = "Paused"
            media_tab = self.tabs.get("media")
            if media_tab is not None:
                media_tab.set_state(state)
            self.refresh_pill()
        if self._media_refresh_src:
            try:
                GLib.source_remove(self._media_refresh_src)
            except Exception:
                pass
        self._media_refresh_src = GLib.timeout_add(260, self._poll_media_later)

    def _poll_media_later(self):
        self._media_refresh_src = 0
        self._poll_media_now()
        return False

    def _poll_media_now(self):
        state = self.mpris.poll()
        self.media_state = state
        media_tab = self.tabs.get("media")
        if media_tab is not None:
            media_tab.set_state(state)
        self.refresh_pill()

    def _poll_media(self):
        self._poll_media_now()
        return True

    def _update_clock(self):
        now = datetime.datetime.now()
        self.clock_big.set_text(now.strftime("%H:%M"))
        self.date_lbl.set_text(i18n.format_date_full(now))

    def refresh_pill(self):
        now = datetime.datetime.now()
        self.pill_time.set_text(now.strftime("%H:%M"))
        context = None
        timer_tab = self.tabs.get("timer")
        if timer_tab is not None:
            try:
                context = timer_tab.pill_text()
            except Exception:
                context = None
        if not context and self.media_state:
            title = self.media_state.get("title") or ""
            artist = self.media_state.get("artist") or ""
            if title:
                context = "♪ " + title + (" — " + artist if artist else "")
        if not context:
            context = i18n.format_date_short(now)
        self.pill_ctx.set_text(context)

    def _fast_tick(self):
        try:
            timer_tab = self.tabs.get("timer")
            if timer_tab is not None:
                timer_tab.tick()
            media_tab = self.tabs.get("media")
            if media_tab is not None:
                media_tab.tick()
            # Minuteur / chronometre actif : la pilule s'affiche meme au repos.
            timer_active = self._timer_active()
            if (
                timer_active
                and self.state == "hidden"
                and not self._fullscreen_suppressed()
            ):
                self._show_pill(from_user=False)
            elif (
                not timer_active
                and getattr(self, "_timer_was_active", False)
                and self.state == "pill"
                and not self._hovering
            ):
                self._schedule_hide_pill(300)
            self._timer_was_active = timer_active
            self.refresh_pill()
        except Exception as exc:
            print("Pastille: tick error: %s" % exc, file=sys.stderr)
        return True

    def _slow_tick(self):
        try:
            self._update_clock()
            for key in ("system", "controls", "clock"):
                tab = self.tabs.get(key)
                if tab is not None:
                    tab.tick()
        except Exception as exc:
            print("Pastille: slow tick error: %s" % exc, file=sys.stderr)
        return True

    # ------------------------------------------------------------------
    # Plein ecran (script KWin -> D-Bus)
    # ------------------------------------------------------------------
    def _fullscreen_suppressed(self):
        return bool(self._fullscreen and self.config.get("hide_fullscreen", True))

    def _setup_fullscreen_watch(self):
        if self._fs_bus_owner_id:
            return
        try:
            node = Gio.DBusNodeInfo.new_for_xml(FULLSCREEN_XML)
        except Exception:
            return

        def on_bus(conn, _name):
            try:
                self._fs_conn = conn
                self._fs_reg_id = conn.register_object(
                    FULLSCREEN_PATH,
                    node.interfaces[0],
                    self._on_fullscreen_call,
                    None,
                    None,
                )
            except Exception:
                self._fs_reg_id = 0
            GLib.timeout_add(120, self._start_kwin_script)

        try:
            self._fs_bus_owner_id = Gio.bus_own_name(
                Gio.BusType.SESSION,
                FULLSCREEN_SERVICE,
                Gio.BusNameOwnerFlags.REPLACE,
                on_bus,
                None,
                None,
            )
        except Exception:
            self._fs_bus_owner_id = 0

    def _start_kwin_script(self):
        self._fs_script_loaded = False
        try:
            runtime = GLib.get_user_runtime_dir() or "/tmp"
            path = os.path.join(runtime, "pastille-kwin-fullscreen.js")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(FULLSCREEN_JS)
            self._fs_script_path = path
            bus = self._fs_conn or Gio.bus_get_sync(Gio.BusType.SESSION, None)
            if bus is None:
                return False
            try:
                bus.call_sync(
                    "org.kde.KWin",
                    "/Scripting",
                    "org.kde.kwin.Scripting",
                    "unloadScript",
                    GLib.Variant("(s)", (FULLSCREEN_PLUGIN,)),
                    GLib.VariantType.new("(b)"),
                    Gio.DBusCallFlags.NONE,
                    500,
                    None,
                )
            except Exception:
                pass
            bus.call_sync(
                "org.kde.KWin",
                "/Scripting",
                "org.kde.kwin.Scripting",
                "loadScript",
                GLib.Variant("(ss)", (path, FULLSCREEN_PLUGIN)),
                GLib.VariantType.new("(i)"),
                Gio.DBusCallFlags.NONE,
                800,
                None,
            )
            bus.call_sync(
                "org.kde.KWin",
                "/Scripting",
                "org.kde.kwin.Scripting",
                "start",
                None,
                None,
                Gio.DBusCallFlags.NONE,
                800,
                None,
            )
            self._fs_script_loaded = True
            if self._debug:
                print("kwin fullscreen script loaded", file=sys.stderr)
        except Exception as exc:
            if self._debug:
                print(
                    "kwin fullscreen script unavailable: %s" % exc, file=sys.stderr
                )
            self._fs_script_loaded = False
        return False

    def _unload_kwin_script(self):
        if not self._fs_script_loaded:
            return
        self._fs_script_loaded = False
        try:
            bus = self._fs_conn or Gio.bus_get_sync(Gio.BusType.SESSION, None)
            if bus is not None:
                bus.call_sync(
                    "org.kde.KWin",
                    "/Scripting",
                    "org.kde.kwin.Scripting",
                    "unloadScript",
                    GLib.Variant("(s)", (FULLSCREEN_PLUGIN,)),
                    GLib.VariantType.new("(b)"),
                    Gio.DBusCallFlags.NONE,
                    500,
                    None,
                )
        except Exception:
            pass

    def _on_fullscreen_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        value = False
        try:
            if method == "SetFullscreen" and params is not None:
                value = bool(params.unpack()[0])
        except Exception:
            value = False
        try:
            invocation.return_value(None)
        except Exception:
            pass
        if method == "SetFullscreen":
            self._set_fullscreen(value)

    def _set_fullscreen(self, value):
        value = bool(value)
        if value == self._fullscreen:
            return
        self._fullscreen = value
        if self._debug:
            print(
                "fullscreen=%s suppressed=%s"
                % (value, self._fullscreen_suppressed()),
                file=sys.stderr,
            )
        self._apply_fullscreen_visibility()

    def _apply_fullscreen_visibility(self):
        band = getattr(self, "band", None)
        if self._fullscreen_suppressed():
            if self.state in ("panel", "pill"):
                self._enter_hidden_now()
            if band is not None:
                band.hide()
            try:
                self.win.hide()
            except Exception:
                pass
            return
        if self.state == "hidden":
            if band is not None:
                band.show_all()
        else:
            try:
                self.win.show()
                self.stack.show()
                if self.state == "pill":
                    self.pill_page.show_all()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Fermeture
    # ------------------------------------------------------------------
    def _shutdown(self):
        try:
            self._unload_kwin_script()
        except Exception:
            pass
        if self._fs_conn is not None and self._fs_reg_id:
            try:
                self._fs_conn.unregister_object(self._fs_reg_id)
            except Exception:
                pass
            self._fs_reg_id = 0
        if self._fs_bus_owner_id:
            try:
                Gio.bus_unown_name(self._fs_bus_owner_id)
            except Exception:
                pass
            self._fs_bus_owner_id = 0
        try:
            self.awakener.stop()
        except Exception:
            pass
        notes_tab = self.tabs.get("notes")
        if notes_tab is not None:
            try:
                notes_tab.flush()
            except Exception:
                pass
        clipboard_tab = self.tabs.get("clipboard")
        if clipboard_tab is not None:
            try:
                clipboard_tab.shutdown()
            except Exception:
                pass
        if self._server is not None:
            try:
                self._server.close()
            except Exception:
                pass
            self._server = None
        try:
            if os.path.exists(socket_path()):
                os.unlink(socket_path())
        except Exception:
            pass
        if self.settings_window is not None:
            try:
                self.settings_window.hide()
            except Exception:
                pass
        if getattr(self, "band", None) is not None:
            try:
                self.band.destroy()
            except Exception:
                pass

    def quit_app(self):
        self._shutdown()
        self.quit()


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    start_open = False
    start_tab = None
    start_settings = False
    parts = []
    for arg in argv[1:]:
        if arg in ("-h", "--help"):
            print(
                "Pastille — dynamic island pour Linux\n\n"
                "Usage : pastille [options]\n"
                "  --open          ouvre le panneau au demarrage (epingle)\n"
                "  --tab=<cle>     demarre sur un onglet (media, clock, timer, calc,\n"
                "                  notes, system, controls, screenshot, clipboard)\n"
                "  --settings      ouvre la fenetre des Reglages\n"
                "  --quit          quitte l'instance en cours\n"
                "  --version       affiche la version\n"
                "  --help          affiche cette aide\n\n"
                "Survole la pilule en haut de l'ecran pour ouvrir le panneau.\n"
                "Clic gauche dans le panneau : epingler / desepingler.\n"
                "Clic droit sur la pilule : menu (Ouvrir / Reglages / Quitter).\n"
                "Echap : reduire."
            )
            return 0
        if arg == "--version":
            from . import __version__

            print("Pastille %s" % __version__)
            return 0
        if arg in ("--open", "--expanded"):
            start_open = True
            parts.append("open")
        elif arg == "--settings":
            start_settings = True
            parts.append("settings")
        elif arg == "--quit":
            parts.append("quit")
        elif arg.startswith("--tab="):
            start_tab = arg.split("=", 1)[1].strip().lower()
            parts.append("tab=" + start_tab)

    if parts == ["quit"]:
        ok = send_command("quit")
        if not ok:
            print("Pastille n'est pas lancee.", file=sys.stderr)
            return 1
        return 0

    command = " ".join(parts) if parts else "noop"
    if send_command(command):
        return 0

    app = Pastille(
        start_open=start_open,
        start_tab=start_tab,
        start_settings=start_settings,
    )
    return app.run([argv[0]])
