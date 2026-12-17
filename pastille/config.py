"""Configuration persistante de Pastille (~/.config/pastille/config.json)."""
import copy
import json
import os
import tempfile

TOOLS = [
    "media",
    "clock",
    "timer",
    "calc",
    "notes",
    "system",
    "controls",
    "screenshot",
    "clipboard",
]
LATER_TOOLS = ["calendar", "launcher", "qrcode"]
DEFAULT_ORDER = list(TOOLS)


def defaults():
    tools = {key: {"enabled": True} for key in TOOLS}
    tools.update({key: {"enabled": False} for key in LATER_TOOLS})
    return {
        "language": "auto",
        "theme": "system",
        "accent": {"mode": "wallpaper", "color": "#8ea6ff"},
        "screen": "primary",
        "hide_fullscreen": True,
        "autostart": False,
        "last_tab": "media",
        "open_tab": "media",
        "open_mode": "click",
        "hover_delay": 0.6,
        "mic_source": "default",
        "disk": "/",
        "tools": tools,
        "order": list(DEFAULT_ORDER),
    }


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "pastille")


def config_path():
    return os.path.join(config_dir(), "config.json")


def _merge(base, data):
    out = copy.deepcopy(base)
    if isinstance(data, dict):
        for key, value in data.items():
            if key in out and isinstance(out[key], dict) and isinstance(value, dict):
                out[key] = _merge(out[key], value)
            else:
                out[key] = copy.deepcopy(value)
    return out


def _normalize(cfg):
    base = defaults()
    tools = cfg.get("tools") if isinstance(cfg.get("tools"), dict) else {}
    merged = base["tools"]
    for key in merged:
        entry = tools.get(key)
        if isinstance(entry, dict):
            merged[key]["enabled"] = bool(entry.get("enabled", merged[key]["enabled"]))
    cfg["tools"] = merged

    order = cfg.get("order") if isinstance(cfg.get("order"), list) else []
    seen = []
    for key in order:
        if key in TOOLS and key not in seen:
            seen.append(key)
    for key in TOOLS:
        if key not in seen:
            seen.append(key)
    cfg["order"] = seen

    if cfg.get("theme") not in ("system", "dark", "light"):
        cfg["theme"] = "system"
    if cfg.get("language") not in ("auto", "fr", "en"):
        cfg["language"] = "auto"
    accent = cfg.get("accent")
    if not isinstance(accent, dict):
        accent = copy.deepcopy(base["accent"])
    if accent.get("mode") not in ("wallpaper", "custom"):
        accent["mode"] = "wallpaper"
    color = str(accent.get("color") or base["accent"]["color"])
    if not (len(color) == 7 and color.startswith("#")):
        color = base["accent"]["color"]
    accent["color"] = color
    cfg["accent"] = accent
    if not isinstance(cfg.get("screen"), str) or not cfg["screen"]:
        cfg["screen"] = "primary"
    cfg["hide_fullscreen"] = bool(cfg.get("hide_fullscreen", True))
    cfg["autostart"] = bool(cfg.get("autostart", False))
    if cfg.get("last_tab") not in TOOLS:
        cfg["last_tab"] = "media"
    if cfg.get("open_mode") not in ("click", "hover"):
        cfg["open_mode"] = "click"
    if cfg.get("open_tab") not in TOOLS and cfg.get("open_tab") != "last":
        cfg["open_tab"] = "media"
    try:
        delay = float(cfg.get("hover_delay", 0.6))
    except (TypeError, ValueError):
        delay = 0.6
    cfg["hover_delay"] = max(0.2, min(2.0, round(delay, 2)))
    mic = cfg.get("mic_source")
    if not isinstance(mic, str) or not mic:
        cfg["mic_source"] = "default"
    cfg["disk"] = str(cfg.get("disk") or "/")
    return cfg


def load():
    path = config_path()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return _normalize(_merge(defaults(), data))


def save(cfg):
    """Ecriture atomique : fichier temporaire puis renommage."""
    folder = config_dir()
    try:
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix="config.", suffix=".tmp", dir=folder)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(cfg, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp, config_path())
        return True
    except Exception:
        return False


def enabled_tools(cfg):
    return [
        key for key in cfg.get("order", [])
        if key in TOOLS and cfg["tools"].get(key, {}).get("enabled")
    ]
