# Kroup

Play along with the separate tracks (stems) of a song, for example the ones
made by [Yaas](https://github.com/kleag/yaas).

Kroup opens several audio files and plays them together, in sync.
Each track can be muted, soloed and turned up or down, and the song can be
slowed down or sped up without changing its pitch. The waveforms show where the
parts start, and a difficult part can be played in a loop, at any speed.
The beats and bars are found and shown, to pause, move, loop and count in rhythm.
The parts can be named and annotated, and everything is found again in a project
file.

## Install and run

Kroup needs Python 3.12 to 3.14. On Linux it also needs PortAudio
(`sudo apt install libportaudio2`). It is developed on Linux; Windows and macOS
are untested.

```bash
uv venv
uv pip install -e . --group dev
.venv/bin/kroup                  # or: .venv/bin/kroup song_*.wav, a project or a folder
```

It reads WAV, FLAC, OGG, MP3 and AIFF. Files with different sample rates are
converted to the rate of the first one.

- **Open song…** (Ctrl+O) replaces the song. Dropping files does the same.
- **Open folder…** (Ctrl+Shift+O), or dropping a folder, lists the songs it
  contains, without looking into its subfolders.
- When you open a single stem, Kroup offers to add the others of the same song.
- **Add tracks…** adds files to the open song.
- **Space** plays and pauses, **Home** stops and goes back to the start,
  **Left** and **Right** move by 5 seconds. Click on the timeline, or drag over
  the tracks, to seek.
- **Ctrl+wheel** zooms around the mouse pointer, **Ctrl++** and **Ctrl+-** around
  the playhead. **Shift+wheel**, a sideways wheel or the scroll bar moves along
  the song. **Fit** (Ctrl+0) shows the whole song.
- **Follow** (F) turns the page when the playhead leaves the view.
- The slider next to the time changes the speed, from 25% to 125%, at the same
  pitch.
- The beats and bars are found in the background when a song is opened, which
  takes a few seconds. They are drawn over the tracks when there is enough room.
- The tempo at the playhead is shown next to the speed, which it follows. Click
  on it to correct the beats: half or double tempo, first beat of the bar, small shifts.
  Or tap **T** on at least 4 beats while playing: once you stop, all the beats
  follow. The project keeps the corrected beats.
- The metronome button opens what helps to play in rhythm, once the beats are known:
  - a **metronome** (**K**) that follows the speed, with its own volume;
  - a **count-in** of one or two bars before playing, and before each turn of a
    loop if wanted;
  - **pausing on a beat** or a bar: playback goes on until then, and starts again
    exactly there. Pause again to stop at once;
  - the speed as a **tempo**, in beats per minute at the playhead.
- **Ctrl+Left** and **Ctrl+Right** move by a beat, **Alt+Left** and **Alt+Right**
  by a bar. With **Shift** too, they make the selection shorter or longer.
  **B** selects the bar at the playhead, or moves the edges of the selection to
  the nearest bars.
- Drag on the ruler to select a part, then drag its edges, there or over the
  tracks, to move them.
  **L** switches looping on and off: only the selection is played, or the whole
  song when nothing is selected. **Shift+Space** plays the selection once, and
  **Escape** clears it.
- The edges of the selection, and of the parts, stick to the beats, or to the
  bars when the beats are too close to each other to be drawn. **G**, or the
  **Snap** button, changes to the time marks of the ruler, then to nothing. Hold
  **Shift** while dragging to place an edge freely.
- **P** names the selected part: it is then shown above the tracks, with its
  color and notes. Click a part to select it, ready to loop. Drag it, or its
  ends, to change it: this does not happen when moving the selection on the
  ruler. Double-click it to edit or delete it.
- **Ctrl+S** saves the project: the tracks with their mute, solo and volume, the
  speed, the parts and the corrected beats. **Open song…** also opens projects, and the **Project**
  menu lists the last ones.
- **Ctrl+L** opens the library: all the songs that were saved as projects, or
  opened from one. Click a song to open it. Give it a label to group it with
  others, and sort by name, label or date last used. A song that was moved is
  shown as such, and can be located again. Removing a song from the library does
  not delete any file.
- **M** and **S** mute and solo the selected track, **Ctrl+Up** and **Ctrl+Down**
  change its volume by 1 dB. **Up** and **Down**, or a click, select a track.
  Several tracks can be soloed; a muted track stays silent even when soloed.

Songs are recognized from the file names Yaas gives: `Song title_bass.wav` or
`Song title_(bass)_BS-Roformer-SW.wav`. Tracks are then named after the
instrument. Stems made by different models, or in different formats, are listed
as separate songs. Other files can still be opened together.

The two mono files Ardour makes of a stereo one (`…%L.wav` and `…%R.wav`) are
played as a single stereo track.

A project is a JSON file, `Song title.kroup`. It does not contain the audio, only
the paths of the tracks, relative to it: move them together. When a file is
missing, Kroup asks where it is, then looks for the others from there. A project
opened without some of its files still remembers them.

`python -m kroup.audio.play FILE...` plays files without the interface.

## Development

```bash
.venv/bin/python -m pytest
.venv/bin/flake8 src tests --max-line-length=110
```

- `kroup/audio/` does not depend on Qt. `mixer.py` sums the tracks from a single
  position, counted in frames of the song. It also makes a loop, as an endless
  sound. A count-in is silence before the position it leads to, so that it follows
  the speed like the rest. The clicks are added last, at the frame of each beat.
  `pulse.py` tells the mixer where the beats are. `stretcher.py` changes the speed of the mix, looped or not.
  `engine.py` runs it in a separate process, because a busy interface would
  otherwise make the sound drop out.
  `client.py` controls that process; `loader.py` decodes files into shared memory.
  `peaks.py` summarizes each track when it is loaded, to draw its waveform.
- `beat_detector.py` finds the beats in the mix of all tracks, with the small
  model of [Beat This!](https://github.com/CPJKU/beat_this) (`beat_this.onnx`,
  made by `tools/export_beat_model.py`). `beats.py` turns its output into a list
  of positions, in frames of the song, and corrects them. `rhythm.py`,
  `practice.py` and `beat_grid.py` connect it to the interface.
- `songs.py` recognizes the stems of a song from their names.
- `project.py` reads and writes project files; `library.py` remembers them, with
  their labels, in the user's application data folder.
- `session.py`, `transport.py`, `track_model.py` and `part_model.py` connect it to the QML
  interface in `qml/`. `waveform.py` draws the tracks. `TimeView.qml` holds the
  visible part of the song: everything along the time axis is placed by it.
  `Snap.qml` attracts what is dragged to the beats or the time marks.

## License

MIT. The dependencies keep their own licenses; PySide6 and soxr are LGPL.
The model that finds the beats is MIT, by the Institute of Computational
Perception, JKU Linz: see `src/kroup/audio/beat_this.LICENSE`.
