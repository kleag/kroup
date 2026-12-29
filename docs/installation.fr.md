# Installation

Choisissez votre système : [Windows](#windows), [macOS](#macos) ou [Linux](#linux). Sur Windows et
macOS, Kroup est une application à télécharger : il n'y a rien d'autre à installer, et rien à taper.

## Ce qu'il vous faut { #what-you-need }

| Ordinateur | Système |
| --- | --- |
| PC (x86-64) | Windows 10 (1809) ou plus récent, 64 bits |
| Mac avec une puce Apple (M1 ou plus récente) | macOS 15 (Sequoia) ou plus récent |
| PC (x86-64) | Linux avec la glibc 2.34 ou plus récente : Ubuntu 22.04, Debian 12, Fedora 35… |
| Raspberry Pi 4 ou 5, autre ARM 64 bits | Linux avec la glibc 2.39 ou plus récente : Raspberry Pi OS 13 (Trixie) **64 bits**, Ubuntu 24.04… |

La fenêtre fait au moins 1264 pixels de large.

Il vous faut aussi un morceau en pistes séparées, un fichier audio par instrument.
[Yaas](https://kleag.github.io/yaas/) peut les faire à partir d'un enregistrement normal.

!!! warning "Windows et macOS sont nouveaux"
    Ces versions sont testées automatiquement, mais personne n'a encore joué avec :
    [dites-nous](https://github.com/kleag/kroup/issues) comment elles marchent chez vous.

## Windows

### Le télécharger { #download-it }

1. Ouvrez la [page de la dernière version](https://github.com/kleag/kroup/releases/latest) (en anglais).
2. Sous **Assets**, en bas, cliquez sur le fichier dont le nom finit par **`windows-x64.zip`**. Vous
   n'avez pas besoin des autres. Il fait environ 100 Mo.

### L'installer { #install-it }

1. Ouvrez votre dossier **Téléchargements**, faites un clic droit sur le fichier et choisissez
   **Extraire tout…**, puis **Extraire**. Ne sautez pas cette étape : Kroup ne démarre pas depuis
   l'intérieur du fichier zip.
2. Le nouveau dossier en contient un nommé `Kroup`. Déplacez-le où vous voulez le garder, par exemple
   dans vos **Documents**.

### Le démarrer { #start-it }

1. Ouvrez le dossier `Kroup` et double-cliquez sur **Kroup** (ou `Kroup.exe`). Laissez le dossier
   `_internal` à côté : Kroup en a besoin.
2. La première fois, Windows peut afficher une fenêtre bleue, *Windows a protégé votre PC*, parce que
   Kroup n'a pas de certificat payant. Cliquez sur **Informations complémentaires**, puis sur
   **Exécuter quand même**.

Pour le retrouver plus facilement, faites un clic droit sur `Kroup.exe`, puis **Afficher d'autres
options** sur Windows 11, et choisissez **Envoyer vers > Bureau (créer un raccourci)**.

Maintenant, [ouvrez un morceau](usage.md#open-a-song).

### Le mettre à jour ou le supprimer { #update-or-remove-it }

Pour mettre à jour Kroup, fermez-le, supprimez le dossier `Kroup` et installez la nouvelle version au
même endroit. Pour le supprimer, supprimez le dossier. Vos projets n'y sont pas : voir
[où sont vos données](#where-your-data-is).

## macOS

### Vérifier votre Mac { #check-your-mac }

Ouvrez le menu Pomme, en haut à gauche de l'écran, et choisissez **À propos de ce Mac** :

- la **puce** doit être une *Apple M1* ou plus récente. Si vous voyez **Processeur** et *Intel* à la
  place, Kroup ne marche pas sur votre Mac : une bibliothèque dont il a besoin n'est plus faite pour
  ceux-là ;
- **macOS** doit être en version 15 ou plus récente.

### Le télécharger { #download-it_1 }

1. Ouvrez la [page de la dernière version](https://github.com/kleag/kroup/releases/latest) (en anglais).
2. Sous **Assets**, en bas, cliquez sur le fichier dont le nom finit par **`macos-arm64.zip`**. Vous
   n'avez pas besoin des autres. Il fait environ 90 Mo.

### L'installer { #install-it_1 }

1. Ouvrez votre dossier **Téléchargements**. Si vous voyez un fichier zip et non **Kroup**,
   double-cliquez dessus.
2. Faites glisser **Kroup** dans le dossier **Applications**, dans la barre latérale du Finder.

### Le démarrer { #start-it_1 }

La première fois, macOS refuse d'ouvrir Kroup, parce qu'il n'est pas signé avec un compte Apple payant.
Il suffit de l'autoriser une fois :

1. Dans **Applications**, double-cliquez sur **Kroup**. Un message dit qu'il n'a pas été ouvert. Cliquez
   sur **Terminé**, et non sur **Placer dans la corbeille**.
2. Ouvrez **Réglages Système** dans le menu Pomme, choisissez **Confidentialité et sécurité**, et
   descendez jusqu'à **Sécurité**.
3. À côté du message sur Kroup, cliquez sur **Ouvrir quand même**, puis confirmez, avec votre mot de
   passe s'il est demandé.

Ensuite, ouvrez-le comme n'importe quelle application. Si macOS demande si Kroup peut accéder aux
fichiers d'un dossier, autorisez-le : vos morceaux y sont.

Maintenant, [ouvrez un morceau](usage.md#open-a-song). Dans cette documentation, ++ctrl++ est la touche
++cmd++ de votre Mac : voir les [raccourcis](shortcuts.md).

### Le mettre à jour ou le supprimer { #update-or-remove-it_1 }

Pour mettre à jour Kroup, quittez-le, puis installez la nouvelle version de la même façon et choisissez
**Remplacer**. macOS peut vous demander de l'autoriser à nouveau. Pour le supprimer, faites-le glisser
d'**Applications** à la corbeille. Vos projets sont conservés : voir
[où sont vos données](#where-your-data-is).

## Linux

Installez d'abord PortAudio, qui joue le son, et les bibliothèques dont Qt a besoin sur X11. Sur Debian,
Ubuntu et Raspberry Pi OS :

```bash
sudo apt install libportaudio2 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0
```

Sur Fedora, `sudo dnf install portaudio xcb-util-cursor xcb-util-wm xcb-util-keysyms libxkbcommon-x11`.

Kroup fonctionne avec Python 3.12 à 3.14. Si votre système a une autre version, uv en télécharge une qui
convient.

Installez Kroup avec [uv](https://docs.astral.sh/uv/getting-started/installation/) :

```bash
uv tool install kroup
```

ou, si votre système a Python 3.12 ou plus récent, avec [pipx](https://pipx.pypa.io/) :

```bash
pipx install kroup
```

Démarrez-le avec `kroup`. Vous pouvez aussi lui donner des fichiers audio, un projet ou un dossier :

```bash
kroup morceau_*.wav
```

Il est dans la langue de votre système. `LANGUAGE=en kroup` le démarre en anglais.

Si vous avez l'habitude de Python, cela marche aussi sur Windows et macOS, sans installer d'abord de
bibliothèque, et sans les avertissements sur l'application.

### Mettre à jour ou supprimer { #update-or-remove }

```bash
uv tool upgrade kroup       # ou : pipx upgrade kroup
uv tool uninstall kroup     # ou : pipx uninstall kroup
```

### Raspberry Pi

- Le système doit être Raspberry Pi OS 13 (Trixie) 64 bits ou plus récent. Qt ne fournit pas ses paquets
  Python pour le système 32 bits, ni pour la version 12 (Bookworm). `uname -m` doit afficher `aarch64`,
  et `grep VERSION= /etc/os-release` la version 13.
- Lancez aussi `sudo apt install pipewire-alsa`. Ce paquet envoie le son vers la sortie choisie dans le
  menu du volume. Sans lui, le son peut aller vers le HDMI, même avec une interface audio USB.
- La fenêtre est trop large pour les petits écrans tactiles : utilisez un moniteur.
- Le Raspberry Pi 5 n'a pas de sortie casque : utilisez le HDMI, le Bluetooth ou une interface audio USB.
- Toutes les pistes sont gardées en mémoire, sans compression : environ 20 Mo par minute pour chacune. Un
  morceau de 5 minutes avec 6 pistes prend environ 600 Mo, donc 4 Go de mémoire sont confortables.

!!! note "Essayé sur un Raspberry Pi 400"
    Kroup joue des morceaux sur un Raspberry Pi 400, qui a le processeur du Raspberry Pi 4 et 4 Go de
    mémoire, avec Raspberry Pi OS 13 et une interface audio USB. Personne ne nous a encore parlé du
    Raspberry Pi 5 : [dites-nous](https://github.com/kleag/kroup/issues) comment il marche chez vous.

## Où sont vos données { #where-your-data-is }

Vos projets sont là où vous les avez enregistrés. La liste des morceaux et les réglages sont conservés
quand Kroup est mis à jour ou supprimé :

| Système | Liste des morceaux | Réglages |
| --- | --- | --- |
| Linux | `~/.local/share/kroup` | `~/.config/kroup` |
| Windows | `%APPDATA%\kroup` | `%LOCALAPPDATA%\kroup` |
| macOS | `~/Library/Application Support/kroup` | `~/Library/Preferences/kroup` |

Pour ouvrir l'un de ces dossiers, sur Windows, collez son nom dans la barre d'adresse de l'Explorateur de
fichiers. Sur macOS, choisissez **Aller > Aller au dossier…** dans le Finder, et collez-le là.

## Si quelque chose ne va pas { #if-something-goes-wrong }

**Windows : rien ne se passe, ou `Failed to load Python DLL`**
:   `Kroup.exe` a été démarré depuis l'intérieur du fichier zip, ou sorti de son dossier.
    [Extrayez tout](#install-it), et laissez `Kroup.exe` à côté de `_internal`.

**macOS : Kroup ne s'ouvre pas, et il n'y a pas de bouton Ouvrir quand même**
:   Le bouton n'est là que pendant environ une heure après que vous avez essayé d'ouvrir Kroup.
    Réessayez, puis retournez dans **Confidentialité et sécurité**.

**`Impossible d’ouvrir la sortie audio : Error querying device -1`**
:   L'ordinateur n'a pas de sortie audio. Branchez des enceintes ou un casque, puis relancez la lecture.

**`Impossible d’ouvrir la sortie audio : PortAudio library not found`**
:   Installez `libportaudio2` comme indiqué plus haut.

**Linux : Kroup joue, mais sans aucun son, alors que d'autres applications en ont**
:   Kroup joue peut-être sur une autre sortie, comme le HDMI. Si votre système utilise PipeWire, comme
    Raspberry Pi OS, lancez `sudo apt install pipewire-alsa`, puis redémarrez Kroup. Sinon, choisissez la
    sortie audio dans les [réglages](usage.md#settings).

**`Could not load the Qt platform plugin "xcb"`**
:   Installez les paquets `libxcb` comme indiqué plus haut.

**`No solution found` ou `No matching distribution`**
:   Votre système ou son Python n'est pas pris en charge : voir [ce qu'il vous faut](#what-you-need).

**`error: externally-managed-environment`**
:   `pip` n'installe pas de programmes dans le Python du système. Utilisez uv ou pipx.
