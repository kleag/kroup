# Installation

## What you need

| Computer | System |
| --- | --- |
| PC (x86-64) | Linux with glibc 2.34 or later: Ubuntu 22.04, Debian 12, Fedora 35… |
| PC (x86-64) | Windows 10 (1809) or later, 64-bit |
| Mac with Apple Silicon (M1 or later) | macOS 14.4 (Sonoma) or later; tested on macOS 15 |
| Raspberry Pi 4 or 5, other 64-bit ARM | Linux with glibc 2.39 or later: **64-bit** Raspberry Pi OS 13 (Trixie), Ubuntu 24.04… |

Macs with an Intel processor are not supported, because a library that Kroup needs to find
the beats is no longer made for them. The window is at least 1264 pixels wide.

!!! warning "Windows and macOS are new"
    These versions are tested automatically, but on computers without speakers, and nobody
    has played with them yet: [tell us](https://github.com/kleag/kroup/issues) how they work
    on yours.

## Windows

1. Download `Kroup-…-windows-x64.zip` from the
   [latest release](https://github.com/kleag/kroup/releases/latest).
2. Right-click on it, choose **Extract All…**, and put the `Kroup` folder where you want.
3. Start `Kroup.exe` in this folder. It needs the other files next to it.

The application is not signed, so Windows may show *Windows protected your PC* the first time:
click **More info**, then **Run anyway**.

To update it, replace the folder. To remove it, delete the folder.

## macOS

1. Download `Kroup-…-macos-arm64.zip` from the
   [latest release](https://github.com/kleag/kroup/releases/latest), and open it if your
   browser did not.
2. Move `Kroup` to the **Applications** folder, and open it.

The application is not signed by a developer known to Apple, so macOS refuses to open it the first
time. Open **System Settings > Privacy & Security**, and click **Open Anyway** next to the message
about Kroup. On macOS 14, you can also hold ++ctrl++, click on Kroup and choose **Open**.

To update it, replace the application. To remove it, move it to the Trash.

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

This also works on Windows and macOS, without installing any library first, and without the
warnings about the application.

### Update or remove

```bash
uv tool upgrade kroup       # or: pipx upgrade kroup
uv tool uninstall kroup     # or: pipx uninstall kroup
```

### Raspberry Pi

- The system must be the 64-bit Raspberry Pi OS 13 (Trixie) or later. Qt does not
  provide its Python packages for the 32-bit system, nor for version 12 (Bookworm).
  `uname -m` must print `aarch64`, and `grep VERSION= /etc/os-release` version 13.
- The window is too wide for the small touch screens:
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

## Where your data is

Your projects are where you saved them. The list of songs and the settings are kept when Kroup is
updated or removed:

| System | List of songs | Settings |
| --- | --- | --- |
| Linux | `~/.local/share/kroup` | `~/.config/kroup` |
| Windows | `%APPDATA%\kroup` | `%LOCALAPPDATA%\kroup` |
| macOS | `~/Library/Application Support/kroup` | `~/Library/Preferences/kroup` |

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
