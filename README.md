# Kroup

Play along with the separate tracks (stems) of a song, for example the ones
made by [Yaas](https://github.com/kleag/yaas).

![The Kroup window](https://raw.githubusercontent.com/kleag/kroup/main/docs/images/kroup.png)

**[Watch the video](https://youtu.be/S7sNS8xCpx8)** (80 seconds), also [in French](https://youtu.be/sdhQ2BP_w80).

Kroup opens several audio files and plays them together, in sync.
Each track can be muted, soloed and turned up or down, and the song can be
slowed down or sped up without changing its pitch. The waveforms show where the
parts start, and a difficult part can be played in a loop, at any speed, or a
little faster every few turns.
The beats and bars are found and shown, to pause, move, loop and count in rhythm.
The lyrics are downloaded and shown when they are sung.
The song can start later than its files, and any part of it can be cut, without changing
them.
The parts can be named and annotated, and everything is found again in a project
file.

A kroup is a *group*, as in a rock band, with the K of Kleag instead of the G.

**[Documentation](https://kleag.github.io/kroup/)**:
[installation](https://kleag.github.io/kroup/installation/),
[usage](https://kleag.github.io/kroup/usage/),
[development](https://kleag.github.io/kroup/development/)

**[Documentation en français](https://kleag.github.io/kroup/fr/)**

## Install

On **Windows** (64-bit) and **macOS** 15 or later (Apple Silicon), download the application from the
[latest release](https://github.com/kleag/kroup/releases/latest). The system warns about it the
first time. The documentation explains each step, for
[Windows](https://kleag.github.io/kroup/installation/#windows) and
[macOS](https://kleag.github.io/kroup/installation/#macos).

On **Linux**, Kroup runs on a PC or a Raspberry Pi 4 or 5 with the 64-bit Raspberry Pi OS 13.
On Debian, Ubuntu and Raspberry Pi OS, with [uv](https://docs.astral.sh/uv/):

```bash
sudo apt install libportaudio2 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 \
    libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0
uv tool install kroup
kroup
```

On Raspberry Pi OS, also run `sudo apt install pipewire-alsa`: without it, the sound may go to HDMI
instead of the output you chose.

The [documentation](https://kleag.github.io/kroup/installation/) tells about the other
systems, and what to do if it does not start.

## Questions and feedback

Tell how you use Kroup, ask a question or suggest an idea in the
[Discussions](https://github.com/kleag/kroup/discussions), in English or in French.
To report a bug, open an [issue](https://github.com/kleag/kroup/issues).

## Made with the aid of AI

Kroup is developed with the aid of AI: much of its code and documentation is written
with [Claude Code](https://claude.com/claude-code), under the direction of its author.

## License

MIT. The dependencies keep their own licenses; PySide6 and soxr are LGPL.
The model that finds the beats is MIT, by the Institute of Computational
Perception, JKU Linz: see
[its license](https://github.com/kleag/kroup/blob/main/src/kroup/audio/beat_this.LICENSE).
