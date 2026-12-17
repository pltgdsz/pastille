"""Services systeme : MPRIS (media), stats systeme, audio, maintien en eveil."""
import colorsys
import glob
import os
import re
import shutil
import subprocess
import time

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

MPRIS_PREFIX = "org.mpris.MediaPlayer2."
MPRIS_PATH = "/org/mpris/MediaPlayer2"
PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
PROPS_IFACE = "org.freedesktop.DBus.Properties"


def run(cmd, timeout=1.5):
    """Execute une commande et renvoie sa sortie standard (ou '')."""
    try:
        res = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def notify(title, body=""):
    if shutil.which("notify-send"):
        try:
            subprocess.Popen(
                ["notify-send", "-a", "Pastille", title, body],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass


def fmt_time(seconds):
    seconds = max(0, int(seconds))
    return "%d:%02d" % (seconds // 60, seconds % 60)


def fmt_bytes(num):
    num = float(num)
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if num < 1024.0 or unit == "To":
            if unit == "o":
                return "%d %s" % (int(num), unit)
            return "%.1f %s" % (num, unit)
        num /= 1024.0
    return "%.1f To" % num


class Mpris:
    """Lecture des lecteurs MPRIS (Spotify, Firefox, VLC, Rhythmbox...)."""

    def __init__(self):
        self.bus = None
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except Exception:
            self.bus = None

    def _call(self, name, iface, method, params=None, reply=None, timeout=500):
        return self.bus.call_sync(
            name,
            MPRIS_PATH,
            iface,
            method,
            params,
            reply,
            Gio.DBusCallFlags.NONE,
            timeout,
            None,
        )

    def players(self):
        if self.bus is None:
            return []
        try:
            res = self.bus.call_sync(
                "org.freedesktop.DBus",
                "/org/freedesktop/DBus",
                "org.freedesktop.DBus",
                "ListNames",
                None,
                GLib.VariantType.new("(as)"),
                Gio.DBusCallFlags.NONE,
                500,
                None,
            )
            return sorted(
                n for n in res.unpack()[0] if n.startswith(MPRIS_PREFIX)
            )
        except Exception:
            return []

    def info(self, name):
        try:
            res = self._call(
                name,
                PROPS_IFACE,
                "GetAll",
                GLib.Variant("(s)", (PLAYER_IFACE,)),
                GLib.VariantType.new("(a{sv})"),
                500,
            )
            props = res.unpack()[0]
        except Exception:
            return None
        meta = props.get("Metadata") or {}
        artists = meta.get("xesam:artist") or []
        if isinstance(artists, str):
            artists = [artists]
        title = str(meta.get("xesam:title") or "")
        artist = ", ".join(str(a) for a in artists)
        album = str(meta.get("xesam:album") or "")
        length = int(meta.get("mpris:length") or 0)
        trackid = meta.get("mpris:trackid")
        if not isinstance(trackid, str):
            trackid = None
        can_seek = bool(props.get("CanSeek", False))
        status = str(props.get("PlaybackStatus") or "Stopped")
        position = 0
        try:
            res = self._call(
                name,
                PROPS_IFACE,
                "Get",
                GLib.Variant("(ss)", (PLAYER_IFACE, "Position")),
                GLib.VariantType.new("(v)"),
                400,
            )
            position = int(res.unpack()[0])
        except Exception:
            position = 0
        return {
            "name": name,
            "status": status,
            "title": title,
            "artist": artist,
            "album": album,
            "length": length,
            "position": position,
            "fetched_at": time.monotonic(),
            "can_seek": can_seek,
            "trackid": trackid,
        }

    def poll(self):
        """Renvoie le lecteur prioritaire (celui qui joue), ou None."""
        best = None
        for name in self.players():
            info = self.info(name)
            if not info:
                continue
            if info["status"] == "Playing":
                return info
            if best is None and info["status"] == "Paused":
                best = info
        return best

    def act(self, name, method):
        try:
            self._call(name, PLAYER_IFACE, method, None, None, 800)
            return True
        except Exception:
            return False

    def set_position(self, name, trackid, position_us):
        """Position absolue (MPRIS SetPosition), si le morceau a un TrackId."""
        if not trackid:
            return False
        try:
            self._call(
                name,
                PLAYER_IFACE,
                "SetPosition",
                GLib.Variant("(ox)", (str(trackid), int(position_us))),
                None,
                800,
            )
            return True
        except Exception:
            return False

    def seek(self, name, offset_us):
        """Deplacement relatif (MPRIS Seek), en microsecondes."""
        try:
            self._call(
                name,
                PLAYER_IFACE,
                "Seek",
                GLib.Variant("(x)", (int(offset_us),)),
                None,
                800,
            )
            return True
        except Exception:
            return False


class SystemStats:
    def __init__(self):
        self._cpu = self._cpu_times()

    @staticmethod
    def _cpu_times():
        try:
            with open("/proc/stat", "r", encoding="utf-8") as handle:
                parts = handle.readline().split()
            vals = [int(x) for x in parts[1:9]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            return sum(vals), idle
        except Exception:
            return 0, 0

    def cpu_percent(self):
        total, idle = self._cpu_times()
        prev_total, prev_idle = self._cpu
        self._cpu = (total, idle)
        delta_total = total - prev_total
        delta_idle = idle - prev_idle
        if delta_total <= 0:
            return 0.0
        return max(0.0, min(100.0, 100.0 * (delta_total - delta_idle) / delta_total))

    @staticmethod
    def memory():
        info = {}
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as handle:
                for line in handle:
                    key, _, value = line.partition(":")
                    info[key] = int(value.split()[0]) * 1024
        except Exception:
            return 0, 0
        total = info.get("MemTotal", 0)
        available = info.get("MemAvailable", info.get("MemFree", 0))
        return total, total - available

    @staticmethod
    def disk(path="/"):
        try:
            stats = os.statvfs(path)
            total = stats.f_blocks * stats.f_frsize
            free = stats.f_bavail * stats.f_frsize
            return total, total - free
        except Exception:
            return 0, 0

    @staticmethod
    def uptime():
        try:
            with open("/proc/uptime", "r", encoding="utf-8") as handle:
                return float(handle.read().split()[0])
        except Exception:
            return 0.0

    @staticmethod
    def battery():
        for path in sorted(glob.glob("/sys/class/power_supply/BAT*")):
            try:
                with open(path + "/capacity", "r", encoding="utf-8") as handle:
                    capacity = int(handle.read().strip())
                status = ""
                try:
                    with open(path + "/status", "r", encoding="utf-8") as handle:
                        status = handle.read().strip()
                except Exception:
                    pass
                return capacity, status
            except Exception:
                continue
        return None


class Audio:
    """Volume de sortie via wpctl (PipeWire) ou pactl (PulseAudio)."""

    def __init__(self):
        if shutil.which("wpctl"):
            self.backend = "wpctl"
        elif shutil.which("pactl"):
            self.backend = "pactl"
        else:
            self.backend = None

    def get(self):
        if self.backend == "wpctl":
            out = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            match = re.search(r"Volume:\s*([\d.]+)", out)
            if not match:
                return None
            pct = max(0, min(100, round(float(match.group(1)) * 100)))
            return pct, "[MUTED]" in out
        if self.backend == "pactl":
            out = run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
            match = re.search(r"(\d+)%", out)
            if not match:
                return None
            mute_out = run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"]).lower()
            return max(0, min(100, int(match.group(1)))), "yes" in mute_out
        return None

    def set_volume(self, pct):
        pct = max(0, min(100, int(pct)))
        if self.backend == "wpctl":
            run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%.2f" % (pct / 100.0)])
        elif self.backend == "pactl":
            run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", "%d%%" % pct])

    def toggle_mute(self):
        if self.backend == "wpctl":
            run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        elif self.backend == "pactl":
            run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])

    # -- micros ----------------------------------------------------------
    def _source_key(self, source_id):
        out = run(["wpctl", "inspect", str(source_id)], timeout=1.0)
        match = re.search(r"node\.name\s*=\s*\"([^\"]+)\"", out)
        return match.group(1) if match else str(source_id)

    def sources(self):
        """Liste des micros : [{'key', 'id', 'name', 'default'}]."""
        result = []
        if self.backend == "wpctl":
            out = run(["wpctl", "status"], timeout=2.0)
            in_audio = False
            in_sources = False
            seen_audio = False
            for line in out.splitlines():
                stripped = line.strip()
                if stripped == "Audio":
                    in_audio = True
                    seen_audio = True
                    continue
                if not in_audio:
                    continue
                if stripped.startswith(("Video", "Clients")) or (seen_audio and stripped.endswith("Clients:")):
                    break
                if not in_sources:
                    if stripped.startswith("├─ Sources:") or stripped.startswith("└─ Sources:"):
                        in_sources = True
                    continue
                if stripped.startswith(("├─", "└─")):
                    break
                content = stripped.lstrip("│├└─ ").strip()
                match = re.match(
                    r"^(\*)?\s*(\d+)\.\s+(.+?)\s+\[vol:.*\]\s*$", content
                )
                if not match:
                    continue
                is_default = bool(match.group(1))
                source_id = match.group(2)
                name = match.group(3).strip()
                key = self._source_key(source_id)
                result.append(
                    {
                        "key": key,
                        "id": source_id,
                        "name": name,
                        "default": is_default,
                    }
                )
        elif self.backend == "pactl":
            out = run(["pactl", "list", "sources"], timeout=2.0)
            default = run(["pactl", "get-default-source"], timeout=1.0)
            current = None
            for line in out.splitlines():
                stripped = line.strip()
                if stripped.startswith("Name:"):
                    if current:
                        result.append(current)
                    current = {
                        "key": stripped.split(":", 1)[1].strip(),
                        "id": None,
                        "name": "",
                        "default": False,
                    }
                elif stripped.startswith("Description:") and current is not None:
                    current["name"] = stripped.split(":", 1)[1].strip()
            if current:
                result.append(current)
            for item in result:
                if not item["name"]:
                    item["name"] = item["key"]
                item["default"] = item["key"] == default
        return result

    def _source_target(self, key="default"):
        """Cible utilisable par wpctl/pactl pour un micro donne."""
        if not key or key == "default":
            if self.backend == "wpctl":
                return "@DEFAULT_AUDIO_SOURCE@"
            return "@DEFAULT_SOURCE@"
        if self.backend == "wpctl":
            if str(key).isdigit():
                return str(key)
            for item in self.sources():
                if item["key"] == key and item["id"]:
                    return item["id"]
        return key

    def source_get(self, key="default"):
        """(pourcentage, coupe) du micro choisi, ou None."""
        target = self._source_target(key)
        if target is None:
            return None
        if self.backend == "wpctl":
            out = run(["wpctl", "get-volume", target])
            match = re.search(r"Volume:\s*([\d.]+)", out)
            if not match:
                return None
            pct = max(0, min(100, round(float(match.group(1)) * 100)))
            return pct, "[MUTED]" in out
        if self.backend == "pactl":
            out = run(["pactl", "get-source-volume", target])
            match = re.search(r"(\d+)%", out)
            if not match:
                return None
            mute_out = run(["pactl", "get-source-mute", target]).lower()
            return max(0, min(100, int(match.group(1)))), "yes" in mute_out
        return None

    def source_set_volume(self, pct, key="default"):
        pct = max(0, min(100, int(pct)))
        target = self._source_target(key)
        if target is None:
            return
        if self.backend == "wpctl":
            run(["wpctl", "set-volume", target, "%.2f" % (pct / 100.0)])
        elif self.backend == "pactl":
            run(["pactl", "set-source-volume", target, "%d%%" % pct])

    def source_toggle_mute(self, key="default"):
        target = self._source_target(key)
        if target is None:
            return
        if self.backend == "wpctl":
            run(["wpctl", "set-mute", target, "toggle"])
        elif self.backend == "pactl":
            run(["pactl", "set-source-mute", target, "toggle"])

    def source_unmute(self, key="default"):
        target = self._source_target(key)
        if target is None:
            return
        if self.backend == "wpctl":
            run(["wpctl", "set-mute", target, "0"])
        elif self.backend == "pactl":
            run(["pactl", "set-source-mute", target, "0"])

    def source_set_default(self, key):
        """Fait du micro choisi le micro par defaut du systeme."""
        if not key or key == "default":
            return
        if self.backend == "wpctl":
            target = self._source_target(key)
            if target is not None:
                run(["wpctl", "set-default", str(target)])
        elif self.backend == "pactl":
            run(["pactl", "set-default-source", key])


def mounted_disks():
    """Liste des disques/partitions montes, proposes dans l'outil Systeme."""
    skip_fs = {
        "squashfs",
        "iso9660",
        "overlay",
        "tmpfs",
        "devtmpfs",
        "proc",
        "sysfs",
        "cgroup",
        "cgroup2",
        "autofs",
        "ramfs",
        "efivarfs",
        "fusectl",
    }
    disks = []
    seen = set()

    def add(mount, device="", fstype=""):
        if not mount or mount in seen:
            return
        seen.add(mount)
        disks.append({"mount": mount, "device": device, "fstype": fstype})

    try:
        with open("/proc/mounts", "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                parts = line.split()
                if len(parts) < 3:
                    continue
                device, mount, fstype = parts[0], parts[1], parts[2]
                mount = mount.replace("\\040", " ")
                if not device.startswith("/dev/"):
                    continue
                if device.startswith("/dev/loop"):
                    continue
                if fstype in skip_fs:
                    continue
                if mount.startswith(("/snap", "/var/lib/snapd", "/run", "/proc", "/sys")):
                    continue
                add(mount, device, fstype)
    except Exception:
        pass
    if not any(d["mount"] == "/" for d in disks):
        add("/")
    disks.sort(key=lambda d: (0 if d["mount"] == "/" else 1, len(d["mount"]), d["mount"]))
    return disks


def disk_label(disk):
    mount = disk.get("mount") or "/"
    device = disk.get("device") or ""
    fstype = disk.get("fstype") or ""
    text = mount
    if device:
        text += "  ·  " + os.path.basename(device)
    if fstype:
        text += " (" + fstype + ")"
    return text


def _accent_from_image(path, size=28):
    try:
        import gi

        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, False)
        if pix is None:
            return None
        pixels = pix.get_pixels()
        channels = pix.get_n_channels()
        rowstride = pix.get_rowstride()
        width = pix.get_width()
        height = pix.get_height()
    except Exception:
        return None
    buckets = {}
    for y in range(height):
        for x in range(width):
            off = y * rowstride + x * channels
            r, g, b = pixels[off], pixels[off + 1], pixels[off + 2]
            h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            if v < 0.18 or s < 0.18:
                continue
            key = int(h * 12) % 12
            weight = s * v
            entry = buckets.setdefault(key, [0.0, 0.0, 0.0, 0.0])
            entry[0] += r * weight
            entry[1] += g * weight
            entry[2] += b * weight
            entry[3] += weight
    if not buckets:
        return None
    best = max(buckets.values(), key=lambda e: e[3])
    if best[3] <= 0:
        return None
    total = best[3]
    r, g, b = best[0] / total, best[1] / total, best[2] / total
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    s = max(0.42, min(0.78, s))
    v = max(0.82, min(0.96, v + 0.15))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def wallpaper_accent():
    """Couleur dominante du fond d'ecran KDE courant (ou None)."""
    cfg = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
    paths = []
    try:
        with open(cfg, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not line.startswith("Image="):
                    continue
                value = line.split("=", 1)[1].strip()
                if value.startswith("file://"):
                    value = value[7:]
                if value and os.path.exists(value):
                    paths.append(value)
    except Exception:
        pass
    for path in reversed(paths):
        color = _accent_from_image(path)
        if color:
            return color
    return None


class Awakener:
    """Empeche la mise en veille via systemd-inhibit."""

    def __init__(self):
        self.proc = None

    def active(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        if self.active():
            return True
        if not shutil.which("systemd-inhibit"):
            return False
        try:
            self.proc = subprocess.Popen(
                [
                    "systemd-inhibit",
                    "--what=idle:sleep",
                    "--who=Pastille",
                    "--why=Garder l'ecran eveille",
                    "sleep",
                    "infinity",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:
            return False

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=1)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
