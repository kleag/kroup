# Usage

Kroup is shown in the language of your system, if it knows it, otherwise in English.

## Open a song

Kroup reads WAV, FLAC, OGG, MP3 and AIFF. Files with different sample rates are
converted to the rate of the first one.

- **Open song…** (++ctrl+o++) replaces the song. Dropping files does the same.
- **Open folder…** (++ctrl+shift+o++), or dropping a folder, lists the songs it
  contains, without looking into its subfolders.
- When you open a single stem, Kroup offers to add the others of the same song.
- **Add tracks…** adds files to the open song.
- **✕**, next to the name of a track, removes it from the song, for instance when it was
  added by mistake. Its file is not deleted. The last track cannot be removed: open another
  song instead.

Songs are recognized from the file names Yaas gives: `Song title_bass.wav` or
`Song title_(bass)_BS-Roformer-SW.wav`. Tracks are then named after the
instrument. Stems made by different models, or in different formats, are listed
as separate songs. Other files can still be opened together.

The two mono files Ardour makes of a stereo one (`…%L.wav` and `…%R.wav`) are
played as a single stereo track.

What Kroup still looks for in the background, the beats, the parts and the lyrics, is told at the
bottom right of the tracks until it is done. The song can be played meanwhile.

## Split a song into tracks

With only the recording of a song, Kroup can make its tracks with
[Yaas](https://github.com/kleag/yaas), which separates the instruments. Yaas is optional:
without it, everything else works the same. To use it from here,
[install](https://kleag.github.io/yaas/installation/) Yaas 1.2 or later.

When the recording is already open, choose **Split this song into tracks** in the **Project** menu.
Otherwise, **Split a song…**, or **Split a song into tracks…** in the same menu, asks for a sound or
video file.

It can take several minutes, more without a graphics card, and the first time Yaas also
downloads its model. Meanwhile, the bottom of the window shows the tracks replacing the recording, and
you can go on playing the recording or another song: then only the progress is shown, unless the
window is high enough. The tracks are then opened, or, when a song is already open, once you click
**Open the tracks**. They open as a new song, without the parts named on the recording. **Cancel**,
or closing Kroup, stops it.

The output folder, `yaas_tracks` in your home folder by default, and the model are those of the
settings of Yaas. If Kroup does not find Yaas, tell where it is in the [settings](#settings).

## Mix the tracks

++m++ and ++s++ mute and solo the selected track, ++ctrl+up++ and ++ctrl+down++ change
its volume by 1 dB. ++up++ and ++down++, or a click, select a track. Several tracks can
be soloed; a muted track stays silent even when soloed.

## Move along the song

- ++space++ plays and pauses, ++home++ stops and goes back to the start, ++left++ and
  ++right++ move by 5 seconds. Click on the timeline, or drag over the tracks, to seek.
- ++space++ can also go back to the start of the current part when it pauses: see the
  [settings](#settings).
- **Ctrl+wheel** zooms around the mouse pointer, ++ctrl+plus++ and ++ctrl+minus++ around
  the playhead. **Shift+wheel**, a sideways wheel or the scroll bar moves along
  the song. **Fit** (++ctrl+0++) shows the whole song.
- **Follow** (++f++) turns the page when the playhead leaves the view.

## Change the speed

The slider next to the time changes the speed, from 25% to 125%, at the same pitch.

## Cut a part

When a recording starts long before the music, choose where the song really starts:

- put the playhead there and press ++ctrl+home++. All that is before is cut, and the
  song now starts at 0:00;
- or select any part, at the start, in the middle or at the end, and press ++delete++
  to cut it.

The **Cut** menu, below **Project**, does the same. It also restores all that was cut:
your files are never changed. The project keeps the cuts.

The named parts and the corrected beats stay with the music, but those that are entirely
inside what is cut are removed, and do not come back when it is restored.

## Loop a part

- Drag on the ruler to select a part, then drag its edges, there or over the
  tracks, to move them.
- ++l++ switches looping on and off: only the selection is played, or the whole song when
  nothing is selected. ++shift+space++ plays the selection once, and ++escape++ clears it.
- The edges of the selection, and of the parts, stick to the beats, or to the
  bars when the beats are too close to each other to be drawn. ++g++, or the
  **Snap** button, changes to the time marks of the ruler, then to nothing. Hold
  ++shift++ while dragging to place an edge freely.

## Bring a part up to speed

Click on the speed, next to its slider, to open the **speed trainer**. It plays the loop a
little faster every few turns:

- choose the first speed, the last one, how much faster to go each time, and after how
  many turns: by default from 70% to 100%, by 5% every 2 turns;
- give the speeds as percentages, or as tempos (**BPM**) once the beats are known;
- at the final speed, keep looping, or stop after as many turns as for the others.

Switch it **On**: the selection, or the whole song, is looped from the first speed. Press
++space++ to play. The speed changes exactly when the loop starts again, count-in
included, and what comes next is shown in the bar: *Faster in 2 turns*.

Pausing does not lose the turns already played, but ++home++ starts again from the first
speed. When the trainer stops by itself, or when you switch it off, or the loop, the speed
goes back to what it was before, which is also the one saved in the project. Moving the speed
slider ends the training too. Switch the trainer off to change its speeds or turns.

## Play in rhythm

### Beats and bars

They are found in the background when a song is opened, which takes a few seconds,
or longer on a slow computer. A project keeps them, once it is saved after they were found: it
then opens without looking for them again. They are drawn over the tracks when there is enough room.

The tempo at the playhead is shown next to the speed, which it follows. Click
on it to correct the beats: half or double tempo, first beat of the bar, small
shifts. Or tap ++t++ on at least 4 beats while playing: once you stop, all the beats
follow. The project keeps the corrected beats.

++ctrl+left++ and ++ctrl+right++ move by a beat, ++alt+left++ and ++alt+right++ by a bar.
With ++shift++ too, they make the selection shorter or longer. ++b++ selects the bar at the
playhead, or moves the edges of the selection to the nearest bars.

Below the tracks, large enough to be read while playing, the number of the bar is followed
by its beats, with the one being heard highlighted. They count during the count-in too,
without a bar number.

### Metronome and count-in

The metronome button opens what helps to play in rhythm, mostly once the beats are known:

- a **metronome** (++k++) that follows the speed, with its own volume, which is also that of
  the count-in;
- a **count-in** before playing, to have time to put the hands on the guitar: one bar
  by default, two, or none; and before each turn of a loop if wanted. While the beats
  are not known, it is a silence of 2 seconds for each bar;
- **pausing on a beat** or a bar: playback goes on until then, and starts again
  exactly there. Pause again to stop at once;
- the speed as a **tempo**, in beats per minute at the playhead.

## Name the parts

++p++ names the selected part: it is then shown above the tracks, with its color and
notes. Click a part to select it, ready to loop. Drag it, or its ends, to change it:
this does not happen when moving the selection on the ruler. Double-click it to edit or
delete it.

### Suggested parts

Kroup suggests where the parts of the song may start, on its bars, once they are known.
The suggestions are shown hollow, with the name *Part?*, above the tracks. They are only
guesses from the sound: many are right, some are not, and some parts are missed.

- Click one to select it and listen to it.
- **✓**, or a double-click, names it: it then becomes a part like the others.
- Drag it to move its start to another bar.
- **✕** dismisses it. A right-click offers the same, and to dismiss them all.

++shift+p++, or the **Project** menu, hides them all or shows them again, even those that
were dismissed. They follow the bars when you correct the beats, and never change the
parts you made. They are not saved in the project. When you open a project that already
has parts, press ++shift+p++ to see them.

## Read the lyrics

When a song is opened, Kroup looks for its lyrics on [LRCLIB](https://lrclib.net), a free
database. They are shown above the tracks, where they are sung: click a line to go there.
The line being sung, and the next one, are also shown larger at the bottom.

This works best when the files are named after the artist and the title, such as
`Artist - Title_vocals.wav`. Lyrics are taken only if they are those of a recording that
lasts as long, within 3 seconds, because another one is not sung at the same times.
Otherwise, or if they are wrong, press ++y++ to look for others and choose.

When they are not in time, press ++y++, or click **Lyrics**, to move all the lines earlier or
later, or to put the first one at the playhead. **Remove** shows no lyrics for this song.

The project keeps the lyrics, which are then not downloaded again. They stay with the music
when a part is cut, and come back when it is restored.

## Save a project

++ctrl+s++ saves the project: the tracks with their mute, solo and volume, the speed, the
parts, the cuts, the lyrics and the beats, found or corrected. **Open song…** also opens projects, and the **Project**
menu lists the last ones. The loop, the metronome, the count-in and the speed trainer are
not saved.

A project is a JSON file, `Song title.kroup`. It does not contain the audio, only
the paths of the tracks, relative to it: move them together. When a file is
missing, Kroup asks where it is, then looks for the others from there. A project
opened without some of its files still remembers them. Kroup 0.1.0b1
cannot open the project of a song that was cut.

## The library

++ctrl+l++ opens the library: all the songs that were saved as projects, or
opened from one. Click a song to open it. Sort by name, label or date last used. A song that was moved is
shown as such, and can be located again. Removing a song from the library does
not delete any file.

A song can have several labels, such as its style and whether you know it. Click **Labels…**, or the labels it
has: type a new one then ++enter++, and click those shown to add or remove them. **OK**
keeps the changes. Sorted by label, a song is shown under each of its labels.

## Settings

++ctrl+comma++, or **Settings…** in the **Project** menu, opens the settings. They apply
to all songs.

**Audio output** is where the sound is played. **Automatic** follows the choice of the system. If the
chosen output is not connected, Kroup says it and plays on that of the system. What you connect is
found when the settings are opened, but on some systems only once the song is paused.

**When pausing**, playback can stay there, or go back to the start of the current part, or
of the song outside of any named part. When looping, it does not go back before the loop.

**Lyrics** are looked for when a song is opened, or only when you ask. To find them, the title
of the song, taken from the names of its files or of its project, is sent to lrclib.net, with the
version of Kroup. So is what you type to look for others. Kroup uses the network for nothing else.

**Yaas**, which is optional, [splits songs into tracks](#split-a-song-into-tracks). Kroup looks for it
where it is usually installed; **Locate…** chooses another one.
