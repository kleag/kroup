# Installation

Choose your system: [Windows](#windows), [macOS](#macos) or [Linux](#linux). On Windows and macOS,
Kroup is an application to download: there is nothing else to install, and nothing to type.

## What you need

| Computer | System |
| --- | --- |
| PC (x86-64) | Windows 10 (1809) or later, 64-bit |
| Mac with Apple Silicon (M1 or later) | macOS 15 (Sequoia) or later |
| PC (x86-64) | Linux with glibc 2.34 or later: Ubuntu 22.04, Debian 12, Fedora 35… |
| Raspberry Pi 4 or 5, other 64-bit ARM | Linux with glibc 2.39 or later: **64-bit** Raspberry Pi OS 13 (Trixie), Ubuntu 24.04… |

The window is at least 1264 pixels wide.

You also need a song as separate tracks, one audio file for each instrument.
[Yaas](https://kleag.github.io/yaas/) can make them from a normal recording.

!!! warning "Windows and macOS are new"
    These versions are tested automatically, but nobody has played with them yet:
    [tell us](https://github.com/kleag/kroup/issues) how they work on yours.

## Windows

### Download it

1. Open the [page of the latest version](https://github.com/kleag/kroup/releases/latest).
2. Under **Assets**, at the bottom, click the file whose name ends with **`windows-x64.zip`**. You do
   not need the others. It is about 100 MB.

### Install it

1. Open your **Downloads** folder, right-click on the file and choose **Extract All…**, then
   **Extract**. Do not skip this: Kroup does not start from inside the zip file.
2. In the new folder is one named `Kroup`. Move it where you want to keep it, for example in
   your **Documents**.

### Start it

1. Open the `Kroup` folder and double-click on **Kroup** (or `Kroup.exe`). Leave the `_internal`
   folder next to it: Kroup needs it.
2. The first time, Windows may show a blue window, *Windows protected your PC*, because Kroup does not
   have a paid certificate. Click **More info**, then **Run anyway**.

To find it more easily, right-click on `Kroup.exe`, then **Show more options** on Windows 11, and
choose **Send to > Desktop (create shortcut)**.

Now [open a song](usage.md#open-a-song).

### Update or remove it

To update Kroup, close it, delete the `Kroup` folder and install the new version in the same place.
To remove it, delete the folder. Your projects are not in it: see
[where your data is](#where-your-data-is).

## macOS

### Check your Mac

Open the Apple menu, at the top left of the screen, and choose **About This Mac**:

- **Chip** must be *Apple M1* or later. If you see **Processor** and *Intel* instead, Kroup does not
  work on your Mac: a library it needs is no longer made for these.
- **macOS** must be 15 or later.

### Download it

1. Open the [page of the latest version](https://github.com/kleag/kroup/releases/latest).
2. Under **Assets**, at the bottom, click the file whose name ends with **`macos-arm64.zip`**. You do
   not need the others. It is about 90 MB.

### Install it

1. Open your **Downloads** folder. If you see a zip file and not **Kroup**, double-click on it.
2. Drag **Kroup** to the **Applications** folder, in the sidebar of the Finder.

### Start it

The first time, macOS refuses to open Kroup, because it is not signed with a paid Apple account. You
only have to allow it once:

1. In **Applications**, double-click on **Kroup**. A message says that it was not opened. Click
   **Done**, not **Move to Trash**.
2. Open **System Settings** from the Apple menu, choose **Privacy & Security**, and scroll down to
   **Security**.
3. Next to the message about Kroup, click **Open Anyway**, then confirm, with your password if it is asked.

From then on, open it like any other application. If macOS asks whether Kroup can access the files of
a folder, allow it: your songs are there.

Now [open a song](usage.md#open-a-song). In this documentation, ++ctrl++ is the ++cmd++ key of your Mac:
see the [shortcuts](shortcuts.md).

### Update or remove it

To update Kroup, quit it, then install the new version the same way and choose **Replace**. macOS may ask
you to allow it again. To remove it, drag it from **Applications** to the Trash. Your projects are kept:
see [where your data is](#where-your-data-is).

## Linux

First install PortAudio, which plays the sound, and the libraries Qt needs on X11. On
Debian, Ubuntu and Raspberry Pi OS:

```bash
sudo apt install libportaudio2 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0
```

On Fedora, `sudo dnf install portaudio xcb-util-cursor xcb-util-wm xcb-util-keysyms libxkbcommon-x11`.

Kroup runs on Python 3.12 to 3.14. If your system has another version, uv downloads a
suitable one.

Install Kroup with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv tool install kroup
```

or, if your system has Python 3.12 or later, with [pipx](https://pipx.pypa.io/):

```bash
pipx install kroup
```

Start it with `kroup`. You can also give it audio files, a project or a folder:

```bash
kroup song_*.wav
```

It is in the language of your system, if it knows it. `LANGUAGE=en kroup` starts it in English.

If you are used to Python, this also works on Windows and macOS, without installing any library
first, and without the warnings about the application.

### Update or remove

```bash
uv tool upgrade kroup       # or: pipx upgrade kroup
uv tool uninstall kroup     # or: pipx uninstall kroup
```

### Raspberry Pi

- The system must be the 64-bit Raspberry Pi OS 13 (Trixie) or later. Qt does not
  provide its Python packages for the 32-bit system, nor for version 12 (Bookworm).
  `uname -m` must print `aarch64`, and `grep VERSION= /etc/os-release` version 13.
- Also run `sudo apt install pipewire-alsa`. It sends the sound to the output chosen in the
  volume menu. Without it, the sound may go to HDMI, even with a USB audio interface.
- The window is too wide for the small touch screens:
  use a monitor.
- The Raspberry Pi 5 has no headphone output: use HDMI, Bluetooth or a USB
  audio interface.
- All the tracks are kept in memory, uncompressed: about 20 MB per minute for each
  one. A song of 5 minutes with 6 tracks takes about 600 MB, so 4 GB of memory are
  comfortable.

!!! note "Tried on a Raspberry Pi 400"
    Kroup plays songs on a Raspberry Pi 400, which has the processor of the Raspberry Pi 4 and 4 GB of
    memory, with Raspberry Pi OS 13 and a USB audio interface. Nobody has told us about the Raspberry
    Pi 5 yet: [tell us](https://github.com/kleag/kroup/issues) how it works on yours.

## Where your data is

Your projects are where you saved them. The list of songs and the settings are kept when Kroup is
updated or removed:

| System | List of songs | Settings |
| --- | --- | --- |
| Linux | `~/.local/share/kroup` | `~/.config/kroup` |
| Windows | `%APPDATA%\kroup` | `%LOCALAPPDATA%\kroup` |
| macOS | `~/Library/Application Support/kroup` | `~/Library/Preferences/kroup` |

To open one of these folders, on Windows, paste its name in the address bar of the File Explorer. On
macOS, choose **Go > Go to Folder…** in the Finder, and paste it there.

## If something goes wrong

**Windows: nothing happens, or `Failed to load Python DLL`**
:   `Kroup.exe` was started from inside the zip file, or moved out of its folder.
    [Extract everything](#install-it), and leave `Kroup.exe` next to `_internal`.

**macOS: Kroup cannot be opened, and there is no Open Anyway button**
:   The button is only there for about an hour after you tried to open Kroup. Try again, then go back
    to **Privacy & Security**.

**`Cannot open the audio output: Error querying device -1`**
:   The computer has no sound output. Connect speakers or headphones, then press play again.

**`Cannot open the audio output: PortAudio library not found`**
:   Install `libportaudio2` as shown above.

**Linux: Kroup plays, but there is no sound, although other applications have some**
:   Kroup may be playing on another output, such as HDMI. If your system uses PipeWire, as Raspberry Pi
    OS does, run `sudo apt install pipewire-alsa`, then start Kroup again. Otherwise, choose the audio
    output in the [settings](usage.md#settings).

**`Could not load the Qt platform plugin "xcb"`**
:   Install the `libxcb` packages as shown above.

**`No solution found` or `No matching distribution`**
:   Your system or its Python is not supported: see
    [what you need](#what-you-need).

**`error: externally-managed-environment`**
:   `pip` does not install programs in the system's Python. Use uv or pipx.
