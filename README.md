# Kroup

Play along with the separate tracks (stems) of a song, for example the ones
made by [Yaas](https://github.com/kleag/yaas).

This first version opens several audio files and plays them together, in sync.
Muting tracks, looping a part, slowing down and annotating will come later.

## Install and run

Kroup needs Python 3.12 to 3.14. On Linux it also needs PortAudio
(`sudo apt install libportaudio2`). It is developed on Linux; Windows and macOS
are untested.

```bash
uv venv
uv pip install -e . --group dev
.venv/bin/kroup                  # or: .venv/bin/kroup song_*.wav
```

It reads WAV, FLAC, OGG, MP3 and AIFF. Files with different sample rates are
converted to the rate of the first one.

- **Open song…** (Ctrl+O) replaces the song. Dropping files does the same.
- **Add tracks…** adds files to the open song.
- **Space** plays and pauses, **Home** stops and goes back to the start,
  **Left** and **Right** move by 5 seconds. Click or drag on the timeline to seek.

`python -m kroup.audio.play FILE...` plays files without the interface.

## Development

```bash
.venv/bin/python -m pytest
.venv/bin/flake8 src tests --max-line-length=110
```

- `kroup/audio/` does not depend on Qt. `mixer.py` sums the tracks from a single
  position, counted in frames of the song. `engine.py` runs it in a separate
  process, because a busy interface would otherwise make the sound drop out.
  `client.py` controls that process; `loader.py` decodes files into shared memory.
- `session.py`, `transport.py` and `track_model.py` connect it to the QML
  interface in `qml/`.

## License

MIT. The dependencies keep their own licenses; PySide6 and soxr are LGPL.
