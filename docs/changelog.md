# Changelog

## Next version

- a project keeps the beats that were found, to open without looking for them again. Those saved with
  an older version need to be saved once more.

## 0.7.0

- a song can have several labels, and each of them can be removed. Sorted by label, the library shows it
  under each one. Kroup 0.6.2 and older cannot read the library once a song has several labels;
- a notice tells what is still being looked for in the background when a song is opened: the beats, the
  parts and the lyrics;
- on Linux, the name proposed to save a song is no longer the one of the song saved before.

## 0.6.2

- the **audio output** can be chosen in the settings;
- on Linux, Kroup tells when the package `pipewire-alsa` is missing, instead of maybe playing where
  nobody hears it;
- Kroup no longer freezes when Yaas ends very quickly.

## 0.6.1

- **Split this song into tracks**, in the **Project** menu, splits the recording that is open.

## 0.6.0

- **Split a song…** makes the tracks of a song from its recording with Yaas 1.2 or later, if it is
  installed, and shows them while they are separated.

## 0.5.0

- **Give feedback…**, in the **Project** menu, opens the discussions about Kroup.

## 0.4.0

- the interface and the documentation in French. The interface follows the language of the system.

## 0.3.0

- applications for Windows and for the Macs with Apple Silicon;
- the shortcuts are shown with the keys of a Mac on macOS, where Backspace also cuts the selection;
- a track added by mistake can be removed from the song;
- the bar and the beat being played are shown below the tracks, count-in included.

## 0.2.0

- a song can start later than its files, and any part of it can be cut, without changing them;
- one bar is counted before playing, by default, or 2 seconds of silence without beats;
- the starts of the parts are suggested, to name, move or dismiss;
- a Settings page, where pausing can be made to go back to the start of the part;
- a speed trainer, which plays a loop a little faster every few turns;
- the metronome no longer clicks on the beat just before a loop when it starts again;
- the lyrics, downloaded from LRCLIB and shown when they are sung.

## 0.1.0b1

First beta version, for Linux on PC and Raspberry Pi 4 and 5:

- the tracks of a song played in sync, with mute, solo and volume;
- speed from 25% to 125% at the same pitch;
- waveforms, zoom, and a selection to loop;
- beats and bars found automatically, with a metronome, a count-in and pauses in rhythm;
- named parts, projects and a library of songs.
