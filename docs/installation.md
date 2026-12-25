# Installation

## What you need

| Computer | System |
| --- | --- |
| PC (x86-64) | Linux with glibc 2.34 or later: Ubuntu 22.04, Debian 12, Fedora 35… |
| Raspberry Pi 4 or 5, other 64-bit ARM | Linux with glibc 2.39 or later: **64-bit** Raspberry Pi OS 13 (Trixie), Ubuntu 24.04… |

Kroup runs on Python 3.12 to 3.14. If your system has another version, uv downloads a
suitable one: see below.

## Install

First install PortAudio, which plays the sound, and the libraries Qt needs on X11. On
Debian, Ubuntu and Raspberry Pi OS:

```bash
sudo apt install libportaudio2 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0
```

On Fedora, `sudo dnf install portaudio xcb-util-cursor xcb-util-wm xcb-util-keysyms libxkbcommon-x11`.

Then install Kroup with [uv](https://docs.astral.sh/uv/getting-started/installation/):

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

## Update or remove

```bash
uv tool upgrade kroup       # or: pipx upgrade kroup
uv tool uninstall kroup     # or: pipx uninstall kroup
```

Your projects are kept, and so are the list of songs, in `~/.local/share/kroup`, and the
settings, in `~/.config/kroup`.

## Raspberry Pi

- The system must be the 64-bit Raspberry Pi OS 13 (Trixie) or later. Qt does not
  provide its Python packages for the 32-bit system, nor for version 12 (Bookworm).
  `uname -m` must print `aarch64`, and `grep VERSION= /etc/os-release` version 13.
- The window is at least 1264 pixels wide, too much for the small touch screens:
  use a monitor.
- The Raspberry Pi 5 has no headphone output: use HDMI, Bluetooth or a USB
  audio interface.
- All the tracks are kept in memory, uncompressed: about 20 MB per minute for each
  one. A song of 5 minutes with 6 tracks takes about 600 MB, so 4 GB of memory are
  comfortable.

!!! warning "Not tried on a real one yet"
    The package is tested automatically on Debian 13 for ARM, and its libraries on an
    imitation of the processor of the Raspberry Pi 4. The smoothness of the sound and of
    the display is still to be confirmed: [tell us](https://github.com/kleag/kroup/issues) how it
    works on yours.

## If something goes wrong

**`Cannot open the audio output: PortAudio library not found`**
:   Install `libportaudio2` as shown above.

**`Could not load the Qt platform plugin "xcb"`**
:   Install the `libxcb` packages as shown above.

**`No solution found` or `No matching distribution`**
:   Your system or its Python is not supported: see
    [what you need](#what-you-need).

**`error: externally-managed-environment`**
:   `pip` does not install programs in the system's Python. Use uv or pipx.
