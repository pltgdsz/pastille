# Pastille

Pastille est une « dynamic island » pour Linux : une petite pilule en haut de l'écran, qui se
déplie en panneau avec plusieurs outils.

## Outils

- **Média** : lecteurs MPRIS (titre, lecture/pause, précédent/suivant, barre de progression).
- **Horloge** : heure, date et calendrier.
- **Minuteur** : minuteur avec alerte.
- **Calculatrice** : calcul rapide.
- **Notes** : notes enregistrées localement.
- **Système** : charge, mémoire, disque, batterie, connexion, temps de fonctionnement.
- **Contrôles** : volume de sortie, micro (périphérique, volume, coupure), maintien de l'écran éveillé.
- **Capture** : lance Spectacle (KDE).
- **Presse-papiers** : historique récent.

## Prérequis

- Linux avec Wayland et le protocole `wlr-layer-shell` (KDE Plasma, Sway, Hyprland…).
- GTK 3, PyGObject (`python3-gi`), `gtk-layer-shell` (`Gir1.0-GtkLayerShell-0.1`).
- Optionnel : `wpctl` (PipeWire) ou `pactl` (PulseAudio), `spectacle`, scripting KWin pour le
  masquage en plein écran, `systemd-inhibit`.

Sur Fedora/Bazzite :

```bash
sudo rpm-ostree install python3-gobject gtk3 gtk-layer-shell
```

## Lancement

Depuis les sources :

```bash
python3 -m pastille
```

Avec l'AppImage :

```bash
chmod +x Pastille-v1-x86_64.AppImage
./Pastille-v1-x86_64.AppImage
```

L'AppImage utilise le Python et les bibliothèques GTK du système (prérequis ci-dessus).

## Configuration

La configuration se trouve dans `~/.config/pastille/config.json`. Elle se modifie aussi depuis
la fenêtre **Réglages** (bouton ⚙ du panneau) : ouverture au clic ou au survol, onglet à
l'ouverture, langue, thème, accent, écran, masquage en plein écran, outils.

## Raccourcis

- Survol de la bande en haut : affiche la pilule.
- Clic sur la pilule : ouvre le panneau (en mode Clic).
- Mode Survol : le panneau s'ouvre après le délai réglé dans les Réglages.
- Échap ou clic à l'extérieur : ferme le panneau.

## Version

v1 (`0.1.0`).
