"""Traductions FR / EN de Pastille.

Les chaines source sont en francais ; tr() renvoie l'anglais si la langue
courante est l'anglais.
"""
import datetime
import os

_LANG = "fr"

_EN = {
    # Onglets / outils
    "Média": "Media",
    "Horloge": "Clock",
    "Minuteur": "Timer",
    "Calculatrice": "Calculator",
    "Notes": "Notes",
    "Système": "System",
    "Contrôles": "Controls",
    "Capture": "Screenshot",
    "Presse-papiers": "Clipboard",
    "Capture d'écran": "Screenshot",

    # En-tete / panneau
    "Épingler": "Pin",
    "Épinglé": "Pinned",
    "Réduire": "Collapse",
    "Réglages": "Settings",
    "Ouvrir Pastille": "Open Pastille",
    "Ouvrir le panneau": "Open panel",
    "Quitter": "Quit",

    # Media
    "Aucun lecteur en cours": "No player running",
    "Ouvre Spotify, Firefox ou VLC pour voir la musique ici.":
        "Open Spotify, Firefox or VLC to see music here.",
    "Sans titre": "Untitled",
    "Artiste inconnu": "Unknown artist",
    "Commandes MPRIS · Spotify, Firefox, VLC, Rhythmbox…":
        "MPRIS controls · Spotify, Firefox, VLC, Rhythmbox…",

    # Horloge
    "CALENDRIER": "CALENDAR",
    "Aujourd'hui": "Today",
    "Agenda": "Agenda",

    # Minuteur
    "MINUTEUR": "TIMER",
    "CHRONOMÈTRE": "STOPWATCH",
    "Démarrer": "Start",
    "Pause": "Pause",
    "Reprendre": "Resume",
    "Arrêter": "Stop",
    "Réinitialiser": "Reset",
    "Durée": "Duration",
    "min": "min",
    "Minuteur terminé": "Timer finished",
    "Le temps est écoulé.": "Time is up.",
    "⏱ Terminé": "⏱ Done",

    # Systeme
    "Processeur": "Processor",
    "Mémoire": "Memory",
    "Disque": "Disk",
    "Batterie": "Battery",
    "Temps de marche": "Uptime",
    "libres sur": "free of",
    "en charge": "charging",
    "sur batterie": "on battery",
    "pleine": "full",
    "branchée": "plugged in",
    "j": "d",
    "h": "h",

    # Controles
    "VOLUME DE SORTIE": "OUTPUT VOLUME",
    "Son du système": "System sound",
    "Couper le son": "Mute",
    "Rétablir le son": "Unmute",
    "Garder l'écran éveillé": "Keep screen awake",
    "Empêche l'écran et l'ordinateur de se mettre en veille.":
        "Prevents the screen and computer from sleeping.",
    "Inactif.": "Inactive.",
    "Actif : l'écran reste allumé.": "Active: the screen stays on.",
    "Impossible de démarrer systemd-inhibit.":
        "Could not start systemd-inhibit.",

    # Calculatrice
    "Ex. : 15% de 80   ·   2^10/3   ·   (3+4)×2":
        "E.g. 15% of 80   ·   2^10/3   ·   (3+4)×2",
    "Entrée pour copier le résultat": "Enter to copy the result",
    "Copié !": "Copied!",

    # Notes
    "Enregistré automatiquement": "Saved automatically",
    "Modification…": "Editing…",
    "Enregistré": "Saved",
    "Échec de l'enregistrement": "Save failed",

    # Capture
    "CAPTURE D'ÉCRAN": "SCREENSHOT",
    "Capturer": "Capture",
    "Lance l'outil Spectacle de KDE (région, fenêtre, écran…).":
        "Launches KDE Spectacle (region, window, screen…).",
    "Spectacle est introuvable. Installe le paquet spectacle.":
        "Spectacle not found. Install the spectacle package.",
    "Impossible de lancer Spectacle.": "Could not launch Spectacle.",

    # Presse-papiers
    "PRESSE-PAPIERS": "CLIPBOARD",
    "Vider": "Clear",
    "Historique en mémoire seulement · clique pour recopier":
        "In-memory history only · click to copy",
    "Copie du texte ou une image pour la retrouver ici.":
        "Copy text or an image to find it here.",
    "Image": "Image",
    "wl-clipboard (wl-paste) est requis.": "wl-clipboard (wl-paste) is required.",
    "Impossible de lire le presse-papiers.": "Could not read the clipboard.",
    "Élément copié introuvable.": "Item not found.",

    # Reglages
    "Outils": "Tools",
    "Apparence": "Appearance",
    "Général": "General",
    "À propos": "About",
    "Ordre des onglets": "Tab order",
    "Monter": "Up",
    "Descendre": "Down",
    "Thème": "Theme",
    "Suivre le système": "Follow system",
    "Sombre": "Dark",
    "Clair": "Light",
    "Accent": "Accent",
    "Depuis le fond d'écran": "From wallpaper",
    "Personnalisé": "Custom",
    "Langue": "Language",
    "Automatique": "Automatic",
    "Français": "Français",
    "Démarrage automatique": "Autostart",
    "Écran": "Screen",
    "Écran principal": "Primary screen",
    "Masquer en plein écran": "Hide in fullscreen",
    "Disque affiché": "Displayed disk",
    "Pastille — dynamic island pour Linux": "Pastille — dynamic island for Linux",
    "Version": "Version",
    "Licence": "License",
    "Il faut garder au moins un outil actif.": "At least one tool must stay enabled.",
    "Préférences enregistrées.": "Preferences saved.",
    "Ouverture": "Opening",
    "Clic": "Click",
    "Survol": "Hover",
    "Onglet à l'ouverture": "Tab on open",
    "Dernier utilisé": "Last used",
    "Délai d'ouverture au survol": "Hover open delay",
    "Clique ou glisse sur la barre pour avancer.":
        "Click or drag the bar to seek.",
    "VOLUME DU MICRO": "MICROPHONE VOLUME",
    "Micro": "Microphone",
    "Micro par défaut": "Default microphone",
    "Couper le micro": "Mute microphone",
    "Rétablir le micro": "Unmute microphone",
    "coupé": "muted",
    "Aucun micro détecté": "No microphone found",
    "Contrôle du micro indisponible (wpctl ou pactl manquant)":
        "Microphone control unavailable (wpctl or pactl missing)",
    "Au clic : le survol montre la pilule, un clic ouvre le panneau.":
        "On click: hovering shows the pill, a click opens the panel.",
    "Au survol : survoler la pilule ouvre directement le panneau.":
        "On hover: hovering the pill opens the panel directly.",
    "Bientôt": "Coming soon",
    "Couleur personnalisée": "Custom color",
    "L'accent automatique prend la couleur dominante du fond d'écran KDE.":
        "Automatic accent takes the dominant color of the KDE wallpaper.",
    "Le disque affiché dans l'outil Système se choisit directement dans l'onglet.":
        "The disk shown in the System tool is chosen directly in the tab.",

    # Bientot
    "Calendrier / Agenda": "Calendar / Agenda",
    "Lanceur rapide": "Quick launcher",
    "QR code": "QR code",
    "bientôt": "soon",
}

_DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MONTHS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]
_SHORT_DAYS_FR = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
_SHORT_MONTHS_FR = [
    "janv.", "févr.", "mars", "avr.", "mai", "juin",
    "juil.", "août", "sept.", "oct.", "nov.", "déc.",
]
_DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTHS_EN = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
_SHORT_DAYS_EN = ["Mon.", "Tue.", "Wed.", "Thu.", "Fri.", "Sat.", "Sun."]
_SHORT_MONTHS_EN = [
    "Jan.", "Feb.", "Mar.", "Apr.", "May", "Jun.",
    "Jul.", "Aug.", "Sep.", "Oct.", "Nov.", "Dec.",
]


def set_language(lang):
    global _LANG
    if lang == "auto":
        env = (
            os.environ.get("LC_ALL")
            or os.environ.get("LC_MESSAGES")
            or os.environ.get("LANG")
            or ""
        ).lower()
        if env.startswith("fr"):
            lang = "fr"
        elif env:
            lang = "en"
        else:
            lang = "fr"
    _LANG = "en" if lang == "en" else "fr"


def get_language():
    return _LANG


def tr(text):
    if _LANG == "en":
        return _EN.get(text, text)
    return text


def weekday_names():
    return _DAYS_EN if _LANG == "en" else _DAYS_FR


def month_names():
    return _MONTHS_EN if _LANG == "en" else _MONTHS_FR


def short_day_names():
    return _SHORT_DAYS_EN if _LANG == "en" else _SHORT_DAYS_FR


def short_day(now):
    names = short_day_names()
    return names[now.weekday()]


def short_month(now):
    names = _SHORT_MONTHS_EN if _LANG == "en" else _SHORT_MONTHS_FR
    return names[now.month - 1]


def format_date_full(now, with_year=False):
    day = weekday_names()[now.weekday()]
    month = month_names()[now.month - 1]
    if _LANG == "en":
        text = "%s, %s %d" % (day, month, now.day)
    else:
        text = "%s %d %s" % (day, now.day, month)
    if with_year:
        text += " %d" % now.year
    return text


def format_date_short(now):
    return "%s %d %s" % (short_day(now), now.day, short_month(now))


def format_month(year, month):
    return "%s %d" % (month_names()[month - 1], year)


def format_time(seconds_or_dt, fmt="%H:%M"):
    if isinstance(seconds_or_dt, datetime.datetime):
        return seconds_or_dt.strftime(fmt)
    return "%d:%02d" % (int(seconds_or_dt) // 60, int(seconds_or_dt) % 60)
