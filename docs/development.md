# Development

Kroup is developed with the aid of AI: much of its code and documentation is written
with [Claude Code](https://claude.com/claude-code), under the direction of its author.
The commits made with it name it as co-author.

## Run from the sources

```bash
git clone https://github.com/kleag/kroup.git && cd kroup
uv venv
uv pip install -e . --group dev
.venv/bin/kroup
```

On Linux, the [system libraries](installation.md#linux) are needed too. On Windows, the commands
are in `.venv\Scripts` instead of `.venv/bin`.

`python -m kroup.audio.play FILE...` plays files without the interface.

## Test

```bash
.venv/bin/python -m pytest
.venv/bin/flake8 src tests tools --max-line-length=110
```

GitHub runs them on each pull request, on the built package: on PC with each version of
Python, and on ARM, also in a Debian 13 like Raspberry Pi OS. Windows and macOS are only tested
once it is merged into `main`, and before a release. `tools/test_on_debian.sh`
does the latter, and checks that the libraries run on the processor of a Raspberry Pi 4.

## The Windows and macOS applications

[PyInstaller](https://pyinstaller.org/) makes them from the installed package, with Python and
all the libraries inside. It only works for the system it runs on:

```bash
uv pip install . pyinstaller
.venv/bin/pyinstaller --distpath bundle tools/bundle/kroup.spec
```

GitHub makes them when `main` changes, and for a release, but not for pull requests. They are at the
bottom of the page of the CI run.
To check that nothing is missing, it runs `Kroup --self-test report.txt` on what is in the archive.
This hidden option of `kroup` opens the window, plays a sound if there is an output, finds its
beats, and writes what it did in the file (`self_test.py`).

They are not signed: this needs a paid Apple account, and a certificate for Windows.

## How it is made

- `kroup/audio/` does not depend on Qt. `mixer.py` sums the tracks from a single
  position, counted in frames of the song. It also makes a loop, as an endless
  sound. A count-in is silence before the position it leads to, so that it follows
  the speed like the rest. The clicks are added last, at the frame of each beat.
  The speed trainer is there too: a block is split where the loop starts again, to
  change the speed exactly there.
  `pulse.py` tells the mixer where the beats are, and the interface which one is heard. `stretcher.py` changes the speed of the mix, looped or not.
  `engine.py` runs it in a separate process, because a busy interface would
  otherwise make the sound drop out.
  `outputs.py` lists the audio outputs and opens the chosen one, through PipeWire if it runs.
  `client.py` controls that process; `loader.py` decodes files into shared memory.
  `cuts.py` leaves parts of the tracks out: everything else only knows the song that
  remains, whose frame 0 is its new start.
  `peaks.py` summarizes each track when it is loaded, to draw its waveform.
- `beat_detector.py` finds the beats in the mix of all tracks, with the small
  model of [Beat This!](https://github.com/CPJKU/beat_this) (`beat_this.onnx`,
  made by `tools/export_beat_model.py`). `beats.py` turns its output into a list
  of positions, in frames of the song, and corrects them. `rhythm.py`,
  `practice.py` and `beat_grid.py` connect it to the interface. `trainer.py` plans the
  speeds of the trainer.
- `sections.py` guesses where the parts start, with numpy only: it compares how the bars
  sound in the mix, looks for those that differ from what comes before, and prefers parts
  of 8 or 16 bars. `suggestions.py` runs it again when the beats change, and
  remembers what the user moved or dismissed. A suggestion only becomes a part, in
  `part_model.py`, when the user names it.
- `lrc.py` reads lyrics with the time of each line, and tells which ones are those of a song.
  `lrclib.py` downloads them. Only `app.py` uses it: a `Session` made without it, as in the
  tests, stays offline. `lyrics.py` connects them to the interface. Their times are those of
  the files, not of the song once cut, so that nothing is lost when a part is cut.
- `splitter.py` runs Yaas, without its window, to split a song. Yaas is optional, so it is a separate
  program that `yaas.py` looks for, never a dependency nor an import. It connects to a local socket to
  tell its progress, and stops when it is disconnected: see `remote.py` in Yaas. `split_waves.py`
  draws the tracks being made. The tests replace Yaas with `tests/fake_yaas.py`.
- `songs.py` recognizes the stems of a song from their names.
- `project.py` reads and writes project files; `library.py` remembers them, with
  their labels, in the user's application data folder.
- `settings.py` keeps the preferences in the user's configuration folder.
- `session.py`, `transport.py`, `track_model.py`, `part_model.py` and `suggestions.py` connect it to the QML
  interface in `qml/`. `waveform.py` draws the tracks. `TimeView.qml` holds the
  visible part of the song: everything along the time axis is placed by it.
  `WorkNotice.qml` tells what is done in the background.
  `Snap.qml` attracts what is dragged to the beats or the time marks.

- `i18n.py` chooses the language and loads the translations, for the texts of QML and Python. The
  audio package sends its messages in English, with what is needed to translate them (`messages.py`).

## Translate

Kroup is in English in the code, and translated with the tools of Qt. Other languages are very
welcome. To start one, for example German:

```bash
.venv/bin/python tools/translate.py de
.venv/bin/pyside6-linguist src/kroup/translations/kroup_de.ts  # or a text editor
.venv/bin/python tools/translate.py
LANGUAGE=de .venv/bin/kroup  # on Linux
```

Commit both files, `kroup_de.ts` and `kroup_de.qm`. Keep `%1`, `{}` and the like, and the letters of the
shortcuts. Many buttons are narrow: look at all the panels.

Run `tools/translate.py` again whenever a text changes in the code: GitHub checks that the
translations are complete. In QML, texts are in `qsTr()`. In Python, they are in `self.tr()` or
`translate()`, without an f-string: `self.tr("{}: already exists").format(path)`.

To translate a page of the documentation, such as `usage.md`, write `usage.de.md` next to it, and add
the language to `mkdocs.yml`. A page that is not translated is shown in English. Give the titles
the anchors of the English page, as in `## Réglages { #settings }`.

## Documentation

It is in `docs/`, made with [MkDocs](https://www.mkdocs.org/), and published when it
changes on the `main` branch. To see it while writing:

```bash
uv pip install --group docs
.venv/bin/mkdocs serve
```

`tools/screenshot.py` makes the picture of the window again, and
`tools/screenshot.py fr` the one for the French pages.

## Release a version

[BumpVer](https://github.com/mbarkhau/bumpver) changes the version everywhere it is
written. Add `--dry` to see what it would do:

| Command | From | To |
| --- | --- | --- |
| `uvx bumpver update --tag-num` | 0.1.0b1 | 0.1.0b2 |
| `uvx bumpver update --tag final` | 0.1.0b2 | 0.1.0 |
| `uvx bumpver update --patch` | 0.1.0 | 0.1.1 |
| `uvx bumpver update --minor --tag beta` | 0.1.0 | 0.2.0b0 |
| `uvx bumpver update --set-version 0.2.0` | any | 0.2.0 |

1. Describe the changes in `docs/changelog.md` and `docs/changelog.fr.md`, where the number of the
   version replaces "Next version" and "Prochaine version", then make a pull request with the new
   version, because the `main` branch takes nothing else:

    ```bash
    git switch -c release origin/main
    # edit and commit docs/changelog.md and docs/changelog.fr.md
    uvx bumpver update --tag-num
    git push -u origin release && gh pr create --fill
    ```

2. Once it is merged, push a tag named after the version:

    ```bash
    git switch main && git pull
    git tag 0.1.0b2 && git push origin 0.1.0b2
    ```

GitHub then tests the package, publishes it on [PyPI](https://pypi.org/project/kroup/) and
makes a GitHub release, with the Windows and macOS applications. A version published on PyPI can never be replaced: if it is wrong,
publish the next one.

### Set up once

- GitHub, *Settings > Pages > Source*: **GitHub Actions**.
- PyPI, *Your account > Publishing*: a trusted publisher for the project `kroup`, owner
  `kleag`, repository `kroup`, workflow `release.yml`, environment `pypi`.
