"""Onglets du panneau Pastille."""
import ast
import calendar
import datetime
import math
import os
import re
import shutil
import subprocess
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402

from . import i18n, services  # noqa: E402
from .i18n import tr  # noqa: E402


def _label(text="", cls=None, **kwargs):
    lbl = Gtk.Label(label=text, **kwargs)
    if cls:
        for name in cls.split():
            lbl.get_style_context().add_class(name)
    return lbl


def _button(text, cls=None, on_click=None, *args):
    btn = Gtk.Button(label=text)
    btn.set_focus_on_click(False)
    ctx = btn.get_style_context()
    if cls:
        for name in cls.split():
            ctx.add_class(name)
    if on_click:
        btn.connect("clicked", lambda _btn: on_click(*args))
    return btn


def _separator():
    sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
    sep.set_name("sep")
    return sep


# --------------------------------------------------------------------------
# Curseur de position (barre de progression cliquable/glissable)
# --------------------------------------------------------------------------
class SeekBar(Gtk.DrawingArea):
    """Barre de progression interactive : clic = saut, glisser = deplacement."""

    HEIGHT = 22
    PAD = 8.0

    def __init__(self, app, on_seek):
        super().__init__()
        self.app = app
        self.on_seek = on_seek
        self.length = 0.0
        self.position = 0.0
        self.drag_pos = 0.0
        self.dragging = False
        self.enabled = False
        self.set_size_request(-1, self.HEIGHT)
        self.set_hexpand(True)
        self.set_can_focus(True)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("key-press-event", self._on_key)

    def set_state(self, length, position, enabled):
        self.length = max(0.0, float(length))
        self.enabled = bool(enabled) and self.length > 0.0
        if not self.dragging:
            self.position = max(0.0, min(self.length, float(position)))
            self.drag_pos = self.position
        self.queue_draw()

    def current_time(self):
        return self.drag_pos if self.dragging else self.position

    def _usable(self):
        return max(1.0, self.get_allocated_width() - 2 * self.PAD)

    def _pos_from_x(self, x):
        frac = max(0.0, min(1.0, (x - self.PAD) / self._usable()))
        return frac * self.length

    def _on_press(self, _widget, event):
        if event.button != 1:
            return False
        if not self.enabled:
            return False
        self.grab_focus()
        self.dragging = True
        self.drag_pos = self._pos_from_x(event.x)
        self.queue_draw()
        return True

    def _on_motion(self, _widget, event):
        if self.dragging:
            self.drag_pos = self._pos_from_x(event.x)
            self.queue_draw()
            return True
        return False

    def _on_release(self, _widget, event):
        if event.button != 1 or not self.dragging:
            return False
        pos = self._pos_from_x(event.x)
        self.drag_pos = pos
        self.dragging = False
        self.position = pos
        self.queue_draw()
        if self.enabled:
            self.on_seek(pos)
        return True

    def _on_key(self, _widget, event):
        if not self.enabled:
            return False
        if event.keyval in (Gdk.KEY_Left, Gdk.KEY_Right):
            delta = -5.0 if event.keyval == Gdk.KEY_Left else 5.0
            pos = max(0.0, min(self.length, self.current_time() + delta))
            self.position = pos
            self.drag_pos = pos
            self.dragging = False
            self.queue_draw()
            self.on_seek(pos)
            return True
        return False

    @staticmethod
    def _round_rect(cr, x, y, w, h, r):
        r = min(r, w / 2.0, h / 2.0)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def _on_draw(self, widget, cr):
        w = widget.get_allocated_width()
        h = widget.get_allocated_height()
        cy = h / 2.0
        pad = self.PAD
        track_h = 6.0
        light, accent = getattr(self.app, "palette", (False, (142, 166, 255)))
        if light:
            track = (0.08, 0.09, 0.14, 0.16)
            handle = (0.08, 0.09, 0.14, 0.85)
        else:
            track = (1.0, 1.0, 1.0, 0.12)
            handle = (1.0, 1.0, 1.0, 1.0)
        fill = tuple(c / 255.0 for c in accent)
        cr.set_source_rgba(*track)
        self._round_rect(cr, pad, cy - track_h / 2.0, w - 2 * pad, track_h, track_h / 2.0)
        cr.fill()
        frac = 0.0
        if self.length > 0:
            frac = max(0.0, min(1.0, self.current_time() / self.length))
        fill_w = max(0.0, (w - 2 * pad) * frac)
        if fill_w > 0.5:
            cr.set_source_rgba(*fill)
            self._round_rect(
                cr, pad, cy - track_h / 2.0, max(track_h, fill_w), track_h, track_h / 2.0
            )
            cr.fill()
        if self.enabled:
            x = pad + (w - 2 * pad) * frac
            cr.set_source_rgba(*handle)
            cr.arc(x, cy, 6.0, 0, 2 * math.pi)
            cr.fill()
        return False


# --------------------------------------------------------------------------
# Media (MPRIS)
# --------------------------------------------------------------------------
class MediaTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.app = app
        self.state = None
        self.visible = False
        self.get_style_context().add_class("page")

        top = Gtk.Box(spacing=16)
        art = Gtk.Box()
        art.set_name("art")
        art.set_size_request(84, 84)
        art.set_valign(Gtk.Align.CENTER)
        art.pack_start(_label("♪", "art-glyph"), True, True, 0)
        top.pack_start(art, False, False, 0)

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        info.set_valign(Gtk.Align.CENTER)
        self.title = _label(
            "",
            "media-title",
            xalign=0,
            ellipsize=Pango.EllipsizeMode.END,
            max_width_chars=32,
        )
        self.artist = _label(
            "",
            "media-artist",
            xalign=0,
            ellipsize=Pango.EllipsizeMode.END,
            max_width_chars=38,
        )
        self.album = _label(
            "",
            "muted small",
            xalign=0,
            ellipsize=Pango.EllipsizeMode.END,
            max_width_chars=38,
        )
        info.pack_start(self.title, False, False, 0)
        info.pack_start(self.artist, False, False, 0)
        info.pack_start(self.album, False, False, 0)
        top.pack_start(info, True, True, 0)
        self.pack_start(top, False, False, 0)

        self.progress = SeekBar(app, self._on_seek_requested)
        self.pack_start(self.progress, False, False, 0)

        times = Gtk.Box()
        self.elapsed = _label("0:00", "muted small", xalign=0)
        self.total = _label("0:00", "muted small", xalign=1)
        times.pack_start(self.elapsed, True, True, 0)
        times.pack_start(self.total, False, False, 0)
        self.pack_start(times, False, False, 0)

        ctrls = Gtk.Box(spacing=14)
        ctrls.set_halign(Gtk.Align.CENTER)
        ctrls.set_valign(Gtk.Align.CENTER)
        self.prev_btn = _button("◀◀", "media-btn", lambda *_: self._act("Previous"))
        self.play_btn = _button("▶", "media-btn play", lambda *_: self._toggle())
        self.next_btn = _button("▶▶", "media-btn", lambda *_: self._act("Next"))
        for btn in (self.prev_btn, self.play_btn, self.next_btn):
            btn.set_valign(Gtk.Align.CENTER)
            ctrls.pack_start(btn, False, False, 0)
        self.pack_start(ctrls, True, True, 0)

        self.hint = _label("", "muted tiny", xalign=0.5)
        self.pack_end(self.hint, False, False, 0)
        self.retranslate()
        self.set_state(None)

    def _act(self, method):
        if self.state:
            self.app.media_action(self.state["name"], method)

    def _toggle(self):
        if self.state:
            method = "Pause" if self.state["status"] == "Playing" else "Play"
            self.app.media_action(self.state["name"], method)

    def _on_seek_requested(self, seconds):
        if self.state and self.state.get("name"):
            self.app.media_seek(self.state["name"], seconds)

    def retranslate(self):
        self.hint.set_text(tr("Clique ou glisse sur la barre pour avancer."))
        self.set_state(self.state)

    def set_state(self, state):
        self.state = state
        sensitive = bool(state and state.get("name"))
        for btn in (self.prev_btn, self.play_btn, self.next_btn):
            btn.set_sensitive(sensitive)
        if not state or not state.get("title"):
            self.title.set_text(tr("Aucun lecteur en cours"))
            self.artist.set_text(tr("Ouvre Spotify, Firefox ou VLC pour voir la musique ici."))
            self.album.set_text("")
            self.play_btn.set_label("▶")
        else:
            playing = state.get("status") == "Playing"
            self.title.set_text(state.get("title") or tr("Sans titre"))
            self.artist.set_text(state.get("artist") or tr("Artiste inconnu"))
            self.album.set_text(state.get("album") or "")
            self.play_btn.set_label("❚❚" if playing else "▶")
        self._update_progress()

    def _update_progress(self):
        state = self.state
        if not state or not state.get("length"):
            self.progress.set_state(0.0, 0.0, False)
            self.elapsed.set_text("0:00")
            self.total.set_text("0:00")
            return
        length_s = state["length"] / 1_000_000.0
        position = state["position"]
        if state.get("status") == "Playing":
            position += (time.monotonic() - state["fetched_at"]) * 1_000_000
        pos_s = max(0.0, min(length_s, position / 1_000_000.0))
        can_seek = bool(state.get("can_seek")) and state.get("status") in (
            "Playing",
            "Paused",
        )
        self.progress.set_state(length_s, pos_s, can_seek)
        self.elapsed.set_text(services.fmt_time(self.progress.current_time()))
        self.total.set_text(services.fmt_time(length_s))

    def on_show(self):
        self.visible = True
        self._update_progress()

    def on_hide(self):
        self.visible = False

    def tick(self):
        if self.visible:
            self._update_progress()


# --------------------------------------------------------------------------
# Horloge + calendrier du mois
# --------------------------------------------------------------------------
class ClockTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.app = app
        self.visible = False
        self.offset = 0
        self.get_style_context().add_class("page")

        self.sec_clock = _label("", "section-title", xalign=0)
        self.pack_start(self.sec_clock, False, False, 0)

        self.time_label = _label("--:--", "clock-time", xalign=0)
        self.pack_start(self.time_label, False, False, 0)
        self.date_label = _label("", "muted", xalign=0)
        self.pack_start(self.date_label, False, False, 0)

        self.pack_start(_separator(), False, False, 4)

        head = Gtk.Box(spacing=8)
        self.today_btn = _button("", "ghost", lambda *_: self._go_today())
        head.pack_start(self.today_btn, False, False, 0)
        self.month_label = _label("", "cal-month", xalign=0.5)
        self.month_label.set_hexpand(True)
        head.pack_start(self.month_label, True, True, 0)
        self.prev_btn = _button("‹", "cal-nav", lambda *_: self._shift(-1))
        self.next_btn = _button("›", "cal-nav", lambda *_: self._shift(1))
        head.pack_end(self.next_btn, False, False, 0)
        head.pack_end(self.prev_btn, False, False, 0)
        self.pack_start(head, False, False, 0)

        self.grid = Gtk.Grid()
        self.grid.set_row_spacing(4)
        self.grid.set_column_spacing(2)
        self.grid.set_column_homogeneous(True)
        self.weekday_labels = []
        for col in range(7):
            lbl = _label("", "cal-weekday", xalign=0.5)
            self.grid.attach(lbl, col, 0, 1, 1)
            self.weekday_labels.append(lbl)
        self.day_labels = []
        for row in range(6):
            for col in range(7):
                lbl = _label("", "cal-day", xalign=0.5)
                self.grid.attach(lbl, col, row + 1, 1, 1)
                self.day_labels.append(lbl)
        self.pack_start(self.grid, False, False, 4)

        self.pack_start(_separator(), False, False, 4)
        self.agenda_hint = _label("", "muted tiny", xalign=0.5)
        self.pack_end(self.agenda_hint, False, False, 0)

        self.retranslate()

    def _shift(self, delta):
        self.offset = max(-24, min(24, self.offset + delta))
        self._refresh()

    def _go_today(self):
        self.offset = 0
        self._refresh()

    def _refresh(self):
        now = datetime.datetime.now()
        self._update_clock(now)
        year = now.year
        month = now.month + self.offset
        while month < 1:
            month += 12
            year -= 1
        while month > 12:
            month -= 12
            year += 1
        self.month_label.set_text(i18n.format_month(year, month))
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(year, month)
        first_weekday = calendar.weekday(year, month, 1)
        days_in_month = calendar.monthrange(year, month)[1]
        cells = [None] * first_weekday + list(range(1, days_in_month + 1))
        cells += [None] * (42 - len(cells))
        is_current = self.offset == 0
        for index, lbl in enumerate(self.day_labels):
            ctx = lbl.get_style_context()
            day = cells[index] if index < len(cells) else None
            if day is None:
                lbl.set_text("")
                ctx.remove_class("today")
                ctx.remove_class("weekend")
            else:
                lbl.set_text(str(day))
                col = index % 7
                if col >= 5:
                    ctx.add_class("weekend")
                else:
                    ctx.remove_class("weekend")
                if is_current and day == now.day:
                    ctx.add_class("today")
                else:
                    ctx.remove_class("today")

    def _update_clock(self, now=None):
        now = now or datetime.datetime.now()
        self.time_label.set_text(now.strftime("%H:%M"))
        self.date_label.set_text(i18n.format_date_full(now, with_year=True))

    def retranslate(self):
        self.sec_clock.set_text("")
        self.today_btn.set_label(tr("Aujourd'hui"))
        self.agenda_hint.set_text("")
        names = i18n.short_day_names()
        for lbl, name in zip(self.weekday_labels, names):
            lbl.set_text(name.strip("."))
        self._refresh()

    def on_show(self):
        self.visible = True
        self._refresh()

    def on_hide(self):
        self.visible = False

    def tick(self):
        if self.visible:
            self._refresh()


# --------------------------------------------------------------------------
# Minuteur + chronometre
# --------------------------------------------------------------------------
class TimerTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.app = app
        self.visible = False
        self.get_style_context().add_class("page")

        self.minutes = 25.0
        self.total = self.minutes * 60.0
        self.remaining = self.total
        self.running = False
        self.finished = False
        self.deadline = None
        self._setting = False

        self.sec_timer = _label("", "section-title", xalign=0)
        self.pack_start(self.sec_timer, False, False, 0)

        row = Gtk.Box(spacing=12)
        self.display = _label("25:00", "timer-display", xalign=0)
        row.pack_start(self.display, True, True, 0)
        self.start_btn = _button("", "accent", lambda *_: self._toggle())
        self.reset_btn = _button("", "ghost", lambda *_: self._reset())
        row.pack_end(self.reset_btn, False, False, 0)
        row.pack_end(self.start_btn, False, False, 0)
        self.pack_start(row, False, False, 0)

        preset_row = Gtk.Box(spacing=6)
        self.duration_lbl = _label("", "muted small")
        preset_row.pack_start(self.duration_lbl, False, False, 0)
        for minutes in (1, 5, 10, 25):
            chip = _button("%d min" % minutes, "chip", self._on_preset, minutes)
            preset_row.pack_start(chip, False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.set_name("small-entry")
        self.entry.set_width_chars(4)
        self.entry.set_max_width_chars(4)
        self.entry.set_alignment(0.5)
        self.entry.set_text("25")
        self.entry.connect("changed", self._on_entry_changed)
        preset_row.pack_end(self.entry, False, False, 0)
        self.min_lbl = _label("", "muted small")
        preset_row.pack_end(self.min_lbl, False, False, 0)
        self.pack_start(preset_row, False, False, 0)

        self.pack_start(_separator(), False, False, 4)

        self.sec_chrono = _label("", "section-title", xalign=0)
        self.pack_start(self.sec_chrono, False, False, 0)
        chrono_row = Gtk.Box(spacing=12)
        self.chrono_display = _label("00:00", "timer-display", xalign=0)
        chrono_row.pack_start(self.chrono_display, True, True, 0)
        self.chrono_btn = _button("", "accent", lambda *_: self._chrono_toggle())
        self.chrono_reset_btn = _button("", "ghost", lambda *_: self._chrono_reset())
        chrono_row.pack_end(self.chrono_reset_btn, False, False, 0)
        chrono_row.pack_end(self.chrono_btn, False, False, 0)
        self.pack_start(chrono_row, False, False, 0)

        self.chrono_running = False
        self.chrono_start = 0.0
        self.chrono_elapsed = 0.0
        self.retranslate()

    def retranslate(self):
        self.sec_timer.set_text(tr("MINUTEUR"))
        self.sec_chrono.set_text(tr("CHRONOMÈTRE"))
        self.duration_lbl.set_text(tr("Durée"))
        self.min_lbl.set_text(tr("min"))
        self.reset_btn.set_label(tr("Réinitialiser"))
        self.chrono_reset_btn.set_label(tr("Réinitialiser"))
        self._update_labels()

    # --- minuteur ---
    def _fmt_remaining(self):
        return services.fmt_time(int(math.ceil(max(0.0, self.remaining) - 1e-6)))

    def _update_labels(self):
        self.display.set_text(self._fmt_remaining())
        if self.running:
            self.start_btn.set_label(tr("Pause"))
        elif 0 < self.remaining < self.total:
            self.start_btn.set_label(tr("Reprendre"))
        else:
            self.start_btn.set_label(tr("Démarrer"))
        self.chrono_display.set_text(services.fmt_time(int(self.chrono_elapsed)))
        self.chrono_btn.set_label(tr("Arrêter") if self.chrono_running else tr("Démarrer"))

    def _toggle(self):
        now = time.monotonic()
        if self.running:
            self.remaining = max(0.0, self.deadline - now)
            self.running = False
        else:
            if self.remaining <= 0 or self.finished:
                self.remaining = self.total
                self.finished = False
            if self.remaining <= 0:
                return
            self.running = True
            self.finished = False
            self.deadline = now + self.remaining
        self._update_labels()
        self.app.refresh_pill()

    def _reset(self):
        self.running = False
        self.finished = False
        self.deadline = None
        self.remaining = self.total
        self._update_labels()
        self.app.refresh_pill()

    def _on_preset(self, minutes):
        self._setting = True
        self.entry.set_text(str(minutes))
        self._setting = False
        self._set_minutes(float(minutes))

    def _on_entry_changed(self, entry):
        if self._setting:
            return
        text = entry.get_text().strip().replace(",", ".")
        try:
            minutes = float(text)
        except ValueError:
            return
        if 0 < minutes <= 600:
            self._set_minutes(minutes)

    def _set_minutes(self, minutes):
        self.minutes = minutes
        self.total = minutes * 60.0
        self.remaining = self.total
        self.running = False
        self.finished = False
        self.deadline = None
        self._update_labels()
        self.app.refresh_pill()

    # --- chronometre ---
    def _chrono_toggle(self):
        now = time.monotonic()
        if self.chrono_running:
            self.chrono_elapsed = now - self.chrono_start
            self.chrono_running = False
        else:
            self.chrono_start = now - self.chrono_elapsed
            self.chrono_running = True
        self._update_labels()
        self.app.refresh_pill()

    def _chrono_reset(self):
        self.chrono_running = False
        self.chrono_elapsed = 0.0
        self._update_labels()
        self.app.refresh_pill()

    def on_show(self):
        self.visible = True

    def on_hide(self):
        self.visible = False

    def tick(self):
        now = time.monotonic()
        if self.running:
            remaining = self.deadline - now
            if remaining <= 0:
                self.running = False
                self.remaining = 0.0
                self.finished = True
                services.notify(tr("Minuteur terminé"), tr("Le temps est écoulé."))
            else:
                self.remaining = remaining
            self._update_labels()
        if self.chrono_running:
            self.chrono_elapsed = now - self.chrono_start
            self._update_labels()

    def pill_text(self):
        if self.running or (not self.finished and 0 < self.remaining < self.total):
            return "⏱ " + self._fmt_remaining()
        if self.finished:
            return tr("⏱ Terminé")
        if self.chrono_running:
            return "⏱ " + services.fmt_time(int(self.chrono_elapsed))
        return None


# --------------------------------------------------------------------------
# Systeme
# --------------------------------------------------------------------------
class SystemTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.app = app
        self.visible = False
        self.stats = services.SystemStats()
        self._disks = []
        self._disk_mounts = []
        self._disk_busy = False
        self.get_style_context().add_class("page")

        self.cpu = self._row("Processeur", True)
        self.mem = self._row("Mémoire", True)
        self.disk = self._disk_row()
        self.bat = self._row("Batterie", True)
        self.up = self._row("Temps de marche", False)
        self.retranslate()
        self.update()

    def _row(self, title, with_bar):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        line = Gtk.Box()
        name = _label(tr(title), "muted", xalign=0)
        value = _label("—", "metric-value", xalign=1)
        line.pack_start(name, False, False, 0)
        line.pack_end(value, True, True, 0)
        box.pack_start(line, False, False, 0)
        bar = None
        if with_bar:
            bar = Gtk.ProgressBar()
            bar.set_show_text(False)
            bar.set_name("progress")
            box.pack_start(bar, False, False, 0)
        self.pack_start(box, False, False, 0)
        return {"box": box, "name": name, "title": title, "value": value, "bar": bar}

    def _disk_row(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        line = Gtk.Box(spacing=8)
        name = _label(tr("Disque"), "muted", xalign=0)
        line.pack_start(name, False, False, 0)
        self.disk_combo = Gtk.ComboBoxText()
        self.disk_combo.set_name("disk-combo")
        self.disk_combo.set_focus_on_click(False)
        self.disk_combo.connect("changed", self._on_disk_changed)
        line.pack_start(self.disk_combo, False, False, 0)
        value = _label("—", "metric-value", xalign=1)
        line.pack_end(value, True, True, 0)
        box.pack_start(line, False, False, 0)
        bar = Gtk.ProgressBar()
        bar.set_show_text(False)
        bar.set_name("progress")
        box.pack_start(bar, False, False, 0)
        self.pack_start(box, False, False, 0)
        self._populate_disks()
        return {"box": box, "name": name, "title": "Disque", "value": value, "bar": bar}

    def _populate_disks(self):
        self._disks = services.mounted_disks()
        wanted = self.app.config.get("disk", "/")
        mounts = [d["mount"] for d in self._disks]
        if wanted not in mounts:
            self._disks.append({"mount": wanted, "device": "", "fstype": ""})
        self._disk_mounts = [d["mount"] for d in self._disks]
        self._disk_busy = True
        self.disk_combo.remove_all()
        for disk in self._disks:
            self.disk_combo.append_text(services.disk_label(disk))
        if wanted in self._disk_mounts:
            self.disk_combo.set_active(self._disk_mounts.index(wanted))
        elif self._disk_mounts:
            self.disk_combo.set_active(0)
        self._disk_busy = False

    def refresh_disks(self):
        self._populate_disks()

    def _on_disk_changed(self, combo):
        if self._disk_busy:
            return
        index = combo.get_active()
        if 0 <= index < len(self._disk_mounts):
            self.app.set_disk(self._disk_mounts[index])

    def current_mount(self):
        wanted = self.app.config.get("disk", "/")
        mounts = [d["mount"] for d in self._disks]
        if wanted not in mounts:
            self._populate_disks()
        return self.app.config.get("disk", "/")

    def retranslate(self):
        for row in (self.cpu, self.mem, self.disk, self.bat, self.up):
            if row is not None:
                row["name"].set_text(tr(row["title"]))
        self._populate_disks()

    def update(self):
        cpu = self.stats.cpu_percent()
        self.cpu["value"].set_text("%.0f %%" % cpu)
        self.cpu["bar"].set_fraction(cpu / 100.0)

        total, used = self.stats.memory()
        frac = used / total if total else 0.0
        self.mem["value"].set_text("%s / %s" % (services.fmt_bytes(used), services.fmt_bytes(total)))
        self.mem["bar"].set_fraction(frac)

        mount = self.current_mount()
        disk_total, disk_used = self.stats.disk(mount)
        frac = disk_used / disk_total if disk_total else 0.0
        self.disk["value"].set_text(
            "%s %s %s"
            % (
                services.fmt_bytes(disk_total - disk_used),
                tr("libres sur"),
                services.fmt_bytes(disk_total),
            )
        )
        self.disk["bar"].set_fraction(frac)

        battery = self.stats.battery()
        if battery:
            capacity, status = battery
            labels = {
                "Charging": tr("en charge"),
                "Discharging": tr("sur batterie"),
                "Full": tr("pleine"),
                "Not charging": tr("branchée"),
            }
            extra = labels.get(status, status)
            self.bat["value"].set_text(
                "%d %% · %s" % (capacity, extra) if extra else "%d %%" % capacity
            )
            self.bat["bar"].set_fraction(capacity / 100.0)
            if not self.bat["box"].get_visible():
                self.bat["box"].show_all()
        elif self.bat["box"].get_visible():
            self.bat["box"].hide()

        seconds = int(self.stats.uptime())
        days, rem = divmod(seconds, 86400)
        hours, rem = divmod(rem, 3600)
        minutes = rem // 60
        if days:
            text = "%d %s %d %s" % (days, tr("j"), hours, tr("h"))
        elif hours:
            text = "%d %s %02d %s" % (hours, tr("h"), minutes, tr("min"))
        else:
            text = "%d %s" % (minutes, tr("min"))
        self.up["value"].set_text(text)

    def on_show(self):
        self.visible = True
        self._populate_disks()
        self.update()

    def on_hide(self):
        self.visible = False

    def tick(self):
        if self.visible:
            self.update()


# --------------------------------------------------------------------------
# Controles (volume, maintien en eveil)
# --------------------------------------------------------------------------
class ControlsTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.app = app
        self.visible = False
        self._busy = False
        self._awake_busy = False
        self._mic_busy = False
        self._mic_ids = ["default"]
        self._mic_entries = []
        self.get_style_context().add_class("page")

        scroller = Gtk.ScrolledWindow()
        scroller.set_name("controls-scroll")
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)
        scroller.set_hexpand(True)
        self.scroller = scroller
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.pack_start(scroller, True, True, 0)

        self.sec_vol = _label("", "section-title", xalign=0)
        self.body.pack_start(self.sec_vol, False, False, 0)
        vol_line = Gtk.Box()
        self.sys_lbl = _label("", "muted", xalign=0)
        vol_line.pack_start(self.sys_lbl, False, False, 0)
        self.vol_value = _label("—", "big-value", xalign=1)
        vol_line.pack_end(self.vol_value, False, False, 0)
        self.body.pack_start(vol_line, False, False, 0)

        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.scale.set_draw_value(False)
        self.scale.set_name("vol-scale")
        self.scale.connect("value-changed", self._on_volume)
        self.body.pack_start(self.scale, False, False, 0)

        self.mute_btn = _button("", "action-btn", lambda *_: self._mute())
        self.mute_btn.set_halign(Gtk.Align.START)
        self.body.pack_start(self.mute_btn, False, False, 0)

        self.body.pack_start(_separator(), False, False, 2)

        self.sec_mic = _label("", "section-title", xalign=0)
        self.body.pack_start(self.sec_mic, False, False, 0)
        self.mic_combo = Gtk.ComboBoxText()
        self.mic_combo.set_name("mic-combo")
        self.mic_combo.set_focus_on_click(False)
        self.mic_combo.connect("changed", self._on_mic_changed)
        self.body.pack_start(self.mic_combo, False, False, 0)

        mic_line = Gtk.Box()
        self.mic_lbl = _label("", "muted", xalign=0)
        mic_line.pack_start(self.mic_lbl, False, False, 0)
        self.mic_value = _label("—", "big-value", xalign=1)
        mic_line.pack_end(self.mic_value, False, False, 0)
        self.body.pack_start(mic_line, False, False, 0)

        self.mic_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.mic_scale.set_draw_value(False)
        self.mic_scale.set_name("mic-scale")
        self.mic_scale.connect("value-changed", self._on_mic_volume)
        self.body.pack_start(self.mic_scale, False, False, 0)

        self.mic_mute_btn = _button("", "action-btn", lambda *_: self._mic_mute())
        self.mic_mute_btn.set_halign(Gtk.Align.START)
        self.body.pack_start(self.mic_mute_btn, False, False, 0)
        self.mic_status = _label("", "muted small", xalign=0)
        self.body.pack_start(self.mic_status, False, False, 0)

        self.body.pack_start(_separator(), False, False, 2)

        awake_row = Gtk.Box(spacing=12)
        awake_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.awake_title = _label("", "item-title", xalign=0)
        self.awake_desc = _label("", "muted small", xalign=0)
        awake_text.pack_start(self.awake_title, False, False, 0)
        awake_text.pack_start(self.awake_desc, False, False, 0)
        awake_row.pack_start(awake_text, True, True, 0)
        self.awake_switch = Gtk.Switch()
        self.awake_switch.set_valign(Gtk.Align.CENTER)
        self.awake_switch.connect("notify::active", self._on_awake)
        awake_row.pack_end(self.awake_switch, False, False, 0)
        self.body.pack_start(awake_row, False, False, 0)
        self.awake_status = _label("", "muted small", xalign=0)
        self.body.pack_start(self.awake_status, False, False, 0)
        scroller.add(self.body)
        self.retranslate()
        self.update()

    def retranslate(self):
        self.sec_vol.set_text(tr("VOLUME DE SORTIE"))
        self.sys_lbl.set_text(tr("Son du système"))
        self.sec_mic.set_text(tr("VOLUME DU MICRO"))
        self.mic_lbl.set_text(tr("Micro"))
        self._mic_entries = []
        self.awake_title.set_text(tr("Garder l'écran éveillé"))
        self.awake_desc.set_text(tr("Empêche l'écran et l'ordinateur de se mettre en veille."))
        self.update()

    def _on_volume(self, scale):
        if self._busy:
            return
        pct = int(round(scale.get_value()))
        self.vol_value.set_text("%d %%" % pct)
        self.app.audio.set_volume(pct)
        if self.mute_btn.get_label() == tr("Rétablir le son"):
            self.mute_btn.set_label(tr("Couper le son"))

    def _mute(self):
        self.app.audio.toggle_mute()
        GLib.timeout_add(180, lambda: (self.update(), False)[1])

    # -- micro ------------------------------------------------------------
    def _mic_target_key(self):
        cfg_mic = self.app.config.get("mic_source", "default")
        if cfg_mic and cfg_mic != "default" and cfg_mic in self._mic_ids:
            return cfg_mic
        return "default"

    def _on_mic_changed(self, _combo):
        if self._mic_busy:
            return
        index = self.mic_combo.get_active()
        if not (0 <= index < len(self._mic_ids)):
            return
        key = self._mic_ids[index]
        if key != "default":
            self.app.config["mic_source"] = key
            self.app.audio.source_set_default(key)
        else:
            self.app.config["mic_source"] = "default"
        self.app.save_config()
        self.update()

    def _on_mic_volume(self, scale):
        if self._mic_busy:
            return
        key = self._mic_target_key()
        pct = int(round(scale.get_value()))
        self.app.audio.source_set_volume(pct, key)
        if self.mic_mute_btn.get_label() == tr("Rétablir le micro"):
            self.app.audio.source_unmute(key)
            self.mic_mute_btn.set_label(tr("Couper le micro"))
        self.mic_value.set_text("%d %%" % pct)

    def _mic_mute(self):
        self.app.audio.source_toggle_mute(self._mic_target_key())
        GLib.timeout_add(180, lambda: (self.update(), False)[1])

    def _set_mic_sensitivity(self, enabled):
        self.mic_combo.set_sensitive(enabled)
        self.mic_scale.set_sensitive(enabled)
        self.mic_mute_btn.set_sensitive(enabled)

    def _update_mic(self):
        audio = self.app.audio
        sources = audio.sources() if audio.backend else []
        cfg_mic = self.app.config.get("mic_source", "default")
        entries = [("default", tr("Micro par défaut"))]
        for source in sources:
            entries.append((source["key"], source["name"] or source["key"]))
        keys = [source["key"] for source in sources]
        selected = cfg_mic if (cfg_mic in keys and cfg_mic != "default") else "default"
        if entries != self._mic_entries:
            self._mic_busy = True
            self.mic_combo.remove_all()
            for _key, label in entries:
                self.mic_combo.append_text(label)
            self._mic_entries = entries
            self._mic_ids = [key for key, _label in entries]
            self._mic_busy = False
        if selected in self._mic_ids:
            index = self._mic_ids.index(selected)
        else:
            index = 0
        if self.mic_combo.get_active() != index:
            self._mic_busy = True
            self.mic_combo.set_active(index)
            self._mic_busy = False
        if not audio.backend:
            self._set_mic_sensitivity(False)
            self.mic_value.set_text("—")
            self.mic_mute_btn.set_label(tr("Couper le micro"))
            self.mic_status.set_text(
                tr("Contrôle du micro indisponible (wpctl ou pactl manquant)")
            )
            return
        if not sources:
            self._set_mic_sensitivity(False)
            self.mic_value.set_text("—")
            self.mic_mute_btn.set_label(tr("Couper le micro"))
            self.mic_status.set_text(tr("Aucun micro détecté"))
            return
        volume = audio.source_get(selected)
        if volume is None:
            self._set_mic_sensitivity(False)
            self.mic_value.set_text("—")
            self.mic_mute_btn.set_label(tr("Couper le micro"))
            self.mic_status.set_text(
                tr("Contrôle du micro indisponible (wpctl ou pactl manquant)")
            )
            return
        pct, muted = volume
        self._mic_busy = True
        self.mic_scale.set_value(pct)
        self._mic_busy = False
        self.mic_value.set_text(
            "%d %% · %s" % (pct, tr("coupé")) if muted else "%d %%" % pct
        )
        self.mic_mute_btn.set_label(
            tr("Rétablir le micro") if muted else tr("Couper le micro")
        )
        self.mic_status.set_text("")
        self._set_mic_sensitivity(True)

    def _on_awake(self, switch, _pspec):
        if self._awake_busy:
            return
        if switch.get_active():
            ok = self.app.awakener.start()
            if not ok:
                self._awake_busy = True
                switch.set_active(False)
                self._awake_busy = False
                self.awake_status.set_text(tr("Impossible de démarrer systemd-inhibit."))
                return
            self.awake_status.set_text(tr("Actif : l'écran reste allumé."))
        else:
            self.app.awakener.stop()
            self.awake_status.set_text(tr("Inactif."))

    def update(self):
        volume = self.app.audio.get()
        if volume is not None:
            pct, muted = volume
            self._busy = True
            self.scale.set_value(pct)
            self._busy = False
            self.vol_value.set_text("%d %%" % pct)
            self.mute_btn.set_label(tr("Rétablir le son") if muted else tr("Couper le son"))
        else:
            self.vol_value.set_text("—")
        try:
            self._update_mic()
        except Exception:
            pass
        active = self.app.awakener.active()
        if self.awake_switch.get_active() != active:
            self._awake_busy = True
            self.awake_switch.set_active(active)
            self._awake_busy = False
        self.awake_status.set_text(
            tr("Actif : l'écran reste allumé.") if active else tr("Inactif.")
        )

    def on_show(self):
        self.visible = True
        self.update()

    def on_hide(self):
        self.visible = False

    def tick(self):
        if self.visible:
            self.update()


# --------------------------------------------------------------------------
# Calculatrice
# --------------------------------------------------------------------------
_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "ln": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "min": min,
    "max": max,
}
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def _format_number(value):
    if isinstance(value, complex):
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    if abs(value - round(value)) < 1e-9 and abs(value) < 1e15:
        return str(int(round(value)))
    text = "%.10g" % value
    if "e" in text or "E" in text:
        text = ("%.6f" % value).rstrip("0").rstrip(".")
    return text.replace(".", ",")


class _Validator(ast.NodeVisitor):
    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Constant,
        ast.Call,
        ast.Name,
        ast.Load,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.Mod,
        ast.FloorDiv,
        ast.USub,
        ast.UAdd,
    )

    def generic_visit(self, node):
        if not isinstance(node, self.allowed_nodes):
            raise ValueError("noeud interdit")
        super().generic_visit(node)

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCS:
            raise ValueError("fonction interdite")
        for arg in node.args:
            self.visit(arg)
        if node.keywords:
            raise ValueError("mot-cle interdit")

    def visit_Name(self, node):
        if node.id not in _FUNCS and node.id not in _CONSTS:
            raise ValueError("nom interdit")

    def visit_Constant(self, node):
        if not isinstance(node.value, (int, float)):
            raise ValueError("constante interdite")

    def visit_BinOp(self, node):
        if isinstance(node.op, ast.Pow):
            self.visit(node.left)
            self.visit(node.right)
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)):
                if abs(node.right.value) > 512 and isinstance(node.left, ast.Constant):
                    if abs(node.left.value) > 1:
                        raise ValueError("exposant trop grand")
            return
        self.generic_visit(node)


def evaluate_expression(expr):
    text = expr.strip()
    if not text:
        return None
    text = (
        text.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("–", "-")
        .replace("^", "**")
    )
    text = re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", text)
    text = re.sub(
        r"(\d+(?:\.\d+)?)\s*%\s*(?:de|of)\s*", r"(\1/100)*", text, flags=re.IGNORECASE
    )
    text = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", text)
    try:
        tree = ast.parse(text, mode="eval")
        _Validator().visit(tree)
        value = eval(compile(tree, "<pastille>", "eval"), {"__builtins__": {}}, {**_CONSTS, **_FUNCS})
        return _format_number(value)
    except Exception:
        return None


class CalcTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.app = app
        self.visible = False
        self.get_style_context().add_class("page")
        self.set_valign(Gtk.Align.CENTER)
        self._hint_src = 0
        self._has_result = False

        self.entry = Gtk.Entry()
        self.entry.set_name("calc-input")
        self.entry.connect("changed", self._on_changed)
        self.entry.connect("activate", self._on_activate)
        self.pack_start(self.entry, False, False, 0)

        self.result = _label("", "calc-result", xalign=0)
        self.pack_start(self.result, False, False, 0)

        self.hint = _label("", "muted small", xalign=0)
        self.pack_start(self.hint, False, False, 0)
        self.retranslate()

    def retranslate(self):
        self.entry.set_placeholder_text(tr("Ex. : 15% de 80   ·   2^10/3   ·   (3+4)×2"))
        self._reset_hint()

    def _on_changed(self, entry):
        value = evaluate_expression(entry.get_text())
        self._has_result = value is not None
        self.result.set_text(("= " + value) if value is not None else "")
        self._reset_hint()

    def _reset_hint(self):
        if self._hint_src:
            GLib.source_remove(self._hint_src)
            self._hint_src = 0
        self.hint.set_text(tr("Entrée pour copier le résultat"))

    def _on_activate(self, _entry):
        value = self.result.get_text()[2:].strip()
        if not value:
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(value, -1)
        clipboard.store()
        self.hint.set_text(tr("Copié !"))
        if self._hint_src:
            GLib.source_remove(self._hint_src)
        self._hint_src = GLib.timeout_add(1400, lambda: (self._reset_hint(), False)[1])

    def on_show(self):
        self.visible = True
        # Ecriture directe des que l'onglet est choisi.
        GLib.idle_add(self._grab_entry_focus)

    def _grab_entry_focus(self):
        if self.visible and self.app.expanded:
            self.entry.grab_focus()
            self.app.win.present()
        return False

    def on_hide(self):
        self.visible = False

    def tick(self):
        pass


# --------------------------------------------------------------------------
# Capture d'ecran (Spectacle)
# --------------------------------------------------------------------------
class ScreenshotTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.app = app
        self.visible = False
        self._proc = None
        self.get_style_context().add_class("page")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_valign(Gtk.Align.CENTER)
        self.sec_title = _label("", "section-title", xalign=0.5)
        box.pack_start(self.sec_title, False, False, 0)
        self.capture_btn = _button("", "accent capture-btn", lambda *_: self._capture())
        self.capture_btn.set_halign(Gtk.Align.CENTER)
        box.pack_start(self.capture_btn, False, False, 0)
        self.desc = _label("", "muted small", xalign=0.5)
        box.pack_start(self.desc, False, False, 0)
        self.status = _label("", "muted tiny", xalign=0.5)
        box.pack_start(self.status, False, False, 0)
        self.pack_start(box, True, True, 0)
        self.retranslate()

    def retranslate(self):
        self.sec_title.set_text(tr("CAPTURE D'ÉCRAN"))
        self.capture_btn.set_label("⤢  " + tr("Capturer"))
        self.desc.set_text(tr("Lance l'outil Spectacle de KDE (région, fenêtre, écran…)."))
        self._refresh_state()

    def _refresh_state(self):
        if shutil.which("spectacle"):
            self.capture_btn.set_sensitive(True)
            self.status.set_text("")
        else:
            self.capture_btn.set_sensitive(False)
            self.status.set_text(tr("Spectacle est introuvable. Installe le paquet spectacle."))

    def _capture(self):
        self._refresh_state()
        if not shutil.which("spectacle"):
            return
        try:
            self.app.suspend_for_capture()
        except Exception:
            pass
        GLib.timeout_add(220, self._launch_spectacle)

    def _launch_spectacle(self):
        try:
            self._proc = subprocess.Popen(
                ["spectacle"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            self.status.set_text("")
            GLib.timeout_add(300, self._poll_spectacle)
        except Exception:
            self.status.set_text(tr("Impossible de lancer Spectacle."))
            self.app.resume_after_capture()
        return False

    def _poll_spectacle(self):
        proc = self._proc
        if proc is not None and proc.poll() is None:
            return True
        self._proc = None
        self.app.resume_after_capture()
        return False

    def on_show(self):
        self.visible = True
        self._refresh_state()

    def on_hide(self):
        self.visible = False

    def tick(self):
        pass


# --------------------------------------------------------------------------
# Presse-papiers (memoire seulement, wl-clipboard)
# --------------------------------------------------------------------------
class ClipboardTab(Gtk.Box):
    MAX_ENTRIES = 50

    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.app = app
        self.visible = False
        self.entries = []
        self._proc = None
        self._hint_src = 0
        self._unavailable = not bool(shutil.which("wl-paste") or shutil.which("wl-copy"))
        self.get_style_context().add_class("page")

        head = Gtk.Box(spacing=8)
        self.sec_title = _label("", "section-title", xalign=0)
        head.pack_start(self.sec_title, False, False, 0)
        self.clear_btn = _button("", "ghost", lambda *_: self._clear())
        head.pack_end(self.clear_btn, False, False, 0)
        self.pack_start(head, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_shadow_type(Gtk.ShadowType.NONE)
        scroller.set_vexpand(True)
        scroller.set_name("clip-scroll")
        self.rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroller.add(self.rows_box)
        self.pack_start(scroller, True, True, 0)

        self.status = _label("", "muted tiny", xalign=0)
        self.pack_end(self.status, False, False, 0)

        self.retranslate()
        if not self._unavailable:
            self._start_watcher()
            GLib.timeout_add(250, self._initial_fetch)
        else:
            self._rebuild_rows()

    def retranslate(self):
        self.sec_title.set_text(tr("PRESSE-PAPIERS"))
        self.clear_btn.set_label(tr("Vider"))
        self.status.set_text(tr("Historique en mémoire seulement · clique pour recopier"))
        self._rebuild_rows()

    # -- surveillance wl-paste -------------------------------------------
    def _start_watcher(self):
        if not shutil.which("wl-paste"):
            return
        try:
            self._proc = subprocess.Popen(
                ["wl-paste", "--watch", "sh", "-c", "cat >/dev/null; printf 'x\\n'"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            self._proc = None
            return
        thread = threading.Thread(target=self._watch_loop, daemon=True)
        thread.start()

    def _watch_loop(self):
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        try:
            for _line in iter(proc.stdout.readline, b""):
                GLib.idle_add(self._on_clipboard_changed)
        except Exception:
            pass

    def _on_clipboard_changed(self):
        self._fetch_now()
        return False

    def _initial_fetch(self):
        if self.entries:
            return False
        self._fetch_now()
        return False

    def _fetch_now(self):
        if not shutil.which("wl-paste"):
            return
        kinds = ""
        try:
            res = subprocess.run(
                ["wl-paste", "--list-types"],
                capture_output=True,
                text=True,
                timeout=1,
            )
            kinds = (res.stdout or "").lower() if res.returncode == 0 else ""
        except Exception:
            kinds = ""
        if not kinds.strip():
            return
        if "image/png" in kinds:
            try:
                res = subprocess.run(
                    ["wl-paste", "-t", "image/png"],
                    capture_output=True,
                    timeout=2,
                )
                if res.returncode == 0 and res.stdout:
                    self._add_image(res.stdout)
                    return
            except Exception:
                pass
        if "text" in kinds or "utf8_string" in kinds or "string" in kinds:
            try:
                res = subprocess.run(
                    ["wl-paste", "--no-newline"],
                    capture_output=True,
                    text=True,
                    timeout=1,
                )
                if res.returncode == 0 and res.stdout and res.stdout.strip():
                    self._add_text(res.stdout)
            except Exception:
                pass

    def _is_duplicate(self, kind, key):
        if not self.entries:
            return False
        first = self.entries[0]
        return first["kind"] == kind and first["key"] == key

    def _add_text(self, text):
        text = text[:4000]
        key = ("text", text)
        if self._is_duplicate("text", key):
            return
        self.entries.insert(0, {"kind": "text", "text": text, "key": key})
        del self.entries[self.MAX_ENTRIES:]
        self._rebuild_rows()

    def _add_image(self, data):
        key = ("image", len(data), hash(data[:8192]))
        if self._is_duplicate("image", key):
            return
        try:
            loader = GdkPixbuf.PixbufLoader()
            loader.write(data)
            loader.close()
            pixbuf = loader.get_pixbuf()
        except Exception:
            return
        if pixbuf is None:
            return
        width, height = pixbuf.get_width(), pixbuf.get_height()
        max_w, max_h = 340, 90
        scale = min(max_w / float(width), max_h / float(height), 1.0)
        thumb = pixbuf.scale_simple(
            max(1, int(width * scale)),
            max(1, int(height * scale)),
            GdkPixbuf.InterpType.BILINEAR,
        )
        self.entries.insert(
            0,
            {
                "kind": "image",
                "data": data,
                "pixbuf": thumb,
                "size": (width, height),
                "key": key,
            },
        )
        del self.entries[self.MAX_ENTRIES:]
        self._rebuild_rows()

    # -- interface --------------------------------------------------------
    def _rebuild_rows(self):
        for child in self.rows_box.get_children():
            self.rows_box.remove(child)
        if self._unavailable:
            self.clear_btn.set_sensitive(False)
            lbl = _label(tr("wl-clipboard (wl-paste) est requis."), "muted", xalign=0.5)
            lbl.set_margin_top(24)
            self.rows_box.pack_start(lbl, False, False, 0)
            self.rows_box.show_all()
            return
        self.clear_btn.set_sensitive(bool(self.entries))
        if not self.entries:
            lbl = _label(tr("Copie du texte ou une image pour la retrouver ici."), "muted", xalign=0.5)
            lbl.set_margin_top(24)
            self.rows_box.pack_start(lbl, False, False, 0)
            self.rows_box.show_all()
            return
        for index, entry in enumerate(self.entries):
            btn = Gtk.Button()
            btn.set_focus_on_click(False)
            btn.get_style_context().add_class("clip-item")
            if entry["kind"] == "text":
                preview = " ".join(entry["text"].split())
                if len(preview) > 90:
                    preview = preview[:89] + "…"
                label = _label(preview, "clip-text", xalign=0, ellipsize=Pango.EllipsizeMode.END)
                label.set_max_width_chars(46)
                label.set_width_chars(1)
                btn.add(label)
                btn.set_tooltip_text(entry["text"][:400])
            else:
                image = Gtk.Image.new_from_pixbuf(entry["pixbuf"])
                btn.add(image)
                btn.set_tooltip_text(
                    "%s %d×%d" % (tr("Image"), entry["size"][0], entry["size"][1])
                )
            btn.connect("clicked", lambda _b, i=index: self._copy_entry(i))
            self.rows_box.pack_start(btn, False, False, 0)
        self.rows_box.show_all()

    def _copy_entry(self, index):
        if not (0 <= index < len(self.entries)):
            return
        entry = self.entries[index]
        try:
            if entry["kind"] == "text":
                proc = subprocess.Popen(
                    ["wl-copy"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                proc.communicate(entry["text"].encode("utf-8"), timeout=2)
            else:
                proc = subprocess.Popen(
                    ["wl-copy", "-t", "image/png"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                proc.communicate(entry["data"], timeout=2)
            self._flash_status(tr("Copié !"))
        except Exception:
            self._flash_status(tr("Impossible de lire le presse-papiers."))

    def _flash_status(self, text):
        if self._hint_src:
            GLib.source_remove(self._hint_src)
            self._hint_src = 0
        self.status.set_text(text)
        self._hint_src = GLib.timeout_add(1400, self._reset_status)

    def _reset_status(self):
        self._hint_src = 0
        self.status.set_text(tr("Historique en mémoire seulement · clique pour recopier"))
        return False

    def _clear(self):
        # Memoire seulement : rien n'est jamais ecrit sur le disque.
        self.entries.clear()
        self._rebuild_rows()
        self._flash_status(tr("Vider"))

    def shutdown(self):
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def on_show(self):
        self.visible = True
        self._rebuild_rows()

    def on_hide(self):
        self.visible = False

    def tick(self):
        pass


# --------------------------------------------------------------------------
# Notes
# --------------------------------------------------------------------------
class NotesTab(Gtk.Box):
    def __init__(self, app):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.app = app
        self.visible = False
        self.get_style_context().add_class("page")
        self._save_src = 0
        self._status_key = "auto"

        folder = os.path.join(GLib.get_user_data_dir(), "pastille")
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        self.path = os.path.join(folder, "note.txt")

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_shadow_type(Gtk.ShadowType.NONE)
        scroller.set_name("notes-scroll")
        scroller.set_vexpand(True)

        self.view = Gtk.TextView()
        self.view.set_name("notes")
        self.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.view.set_left_margin(6)
        self.view.set_right_margin(6)
        self.view.set_top_margin(6)
        self.view.set_bottom_margin(6)
        self.view.set_pixels_above_lines(3)
        self.view.set_accepts_tab(False)
        self.buffer = self.view.get_buffer()

        try:
            if os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as handle:
                    self.buffer.set_text(handle.read())
        except Exception:
            pass

        scroller.add(self.view)
        self.pack_start(scroller, True, True, 0)

        self.status = _label("", "muted tiny", xalign=1)
        self.pack_end(self.status, False, False, 0)
        self._set_status("auto")

        self.buffer.connect("changed", self._on_changed)

    def _set_status(self, key):
        self._status_key = key
        labels = {
            "auto": tr("Enregistré automatiquement"),
            "edit": tr("Modification…"),
            "saved": tr("Enregistré"),
            "error": tr("Échec de l'enregistrement"),
        }
        self.status.set_text(labels.get(key, key))

    def retranslate(self):
        self._set_status(self._status_key)

    def _on_changed(self, _buf):
        self._set_status("edit")
        if self._save_src:
            GLib.source_remove(self._save_src)
        self._save_src = GLib.timeout_add(600, self._save)

    def _save(self):
        self._save_src = 0
        start, end = self.buffer.get_bounds()
        text = self.buffer.get_text(start, end, True)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as handle:
                handle.write(text)
            self._set_status("saved")
        except Exception:
            self._set_status("error")
        return False

    def flush(self):
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = 0
            self._save()

    def on_show(self):
        self.visible = True

    def on_hide(self):
        self.visible = False
        self.flush()

    def tick(self):
        pass
