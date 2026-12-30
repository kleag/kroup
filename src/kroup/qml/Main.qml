import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import Kroup

ApplicationWindow {
    id: window

    required property var session
    readonly property var transport: session.transport
    readonly property var rhythm: session.rhythm
    readonly property bool hasSong: transport.duration > 0

    width: 1264
    height: 560
    minimumWidth: 1264
    minimumHeight: 420
    visible: true
    title: (session.modified ? "*" : "") + (session.title || "Kroup")
    color: appTheme.window

    function chooseFiles(adding) {
        if (session.loading)
            return
        fileDialog.adding = adding
        fileDialog.open()
    }

    function chooseFolder() {
        if (!session.loading)
            folderDialog.open()
    }

    function openLibrary() {
        if (!session.loading)
            library.open()
    }

    // Split the song that is open, or a file to choose.
    function split(open) {
        if (session.splitter.state === "running")
            return
        yaasFinder.forOpenSong = open
        if (!session.splitter.available())
            yaasFinder.open()
        else if (open)
            session.splitSong()
        else
            recordingDialog.open()
    }

    function save() {
        if (session.hasProject)
            session.save()
        else
            saveAs()
    }

    // A new dialog each time: the one of the Linux desktops proposes its previous answer again.
    property FileDialog saveDialog: null
    function saveAs() {
        if (!hasSong || saveDialog?.visible)
            return
        saveDialog?.destroy()
        saveDialog = newSaveDialog.createObject(window, { selectedFile: session.suggestedProject })
        saveDialog.open()
    }

    function createPart() {
        if (transport.hasSelection && !session.loading)
            partEditor.create(transport.selectionStart, transport.selectionEnd)
    }

    function toggleSuggestions() { session.suggestions.setShown(!session.suggestions.shown) }

    property bool leaving: false
    onClosing: close => {
        if (session.modified && !leaving) {
            close.accepted = false
            session.requestClose()
        }
    }
    Connections {
        target: window.session
        function onCloseConfirmed() {
            window.leaving = true
            window.close()
        }
    }
    Connections {
        target: window.transport
        function onReturned(seconds) { timeView.reveal(seconds) }
    }

    function seekBy(seconds) {
        const target = Math.max(0, Math.min(transport.position + seconds, transport.duration))
        transport.seek(target)
        timeView.reveal(target)
    }

    function moveBy(step, unit) {
        const target = session.practice.move(step, unit)
        if (target >= 0)
            timeView.reveal(target)
    }

    // After a change of the cuts, which gives where the playhead is now.
    function showCut(position) {
        if (position >= 0)
            timeView.reveal(position)
    }

    function stop() {
        transport.stop()
        timeView.reveal(0)
    }

    function playSelection() {
        if (!transport.hasSelection)
            return
        transport.playSelection()
        timeView.reveal(transport.selectionStart)
    }

    Theme { id: appTheme }

    TimeView {
        id: timeView
        objectName: "timeView"
        duration: window.transport.duration
        position: window.transport.position
        playing: window.transport.playing
        width: seekArea.width
        held: seekArea.pressed || selection.held || partStrip.held
    }

    Snap {
        id: snapping
        objectName: "snap"
        view: timeView
        rhythm: window.rhythm
        step: ruler.step
    }

    FileDialog {
        id: fileDialog
        objectName: "fileDialog"
        property bool adding: false
        title: adding ? qsTr("Add tracks") : qsTr("Open the tracks of a song, or a project")
        fileMode: FileDialog.OpenFiles
        nameFilters: [(adding ? qsTr("Audio files") + " (" : qsTr("Audio files and projects") + " (*.kroup ")
                      + "*.wav *.flac *.ogg *.mp3 *.aif *.aiff *.WAV *.FLAC *.OGG *.MP3)",
                      qsTr("All files") + " (*)"]
        onAccepted: adding ? window.session.addFiles(selectedFiles)
                           : window.session.openFiles(selectedFiles)
    }

    FolderDialog {
        id: folderDialog
        title: qsTr("Open a folder of songs")
        onAccepted: window.session.openFiles([selectedFolder])
    }

    FileDialog {
        id: recordingDialog
        objectName: "recordingDialog"
        title: qsTr("Split a song into tracks")
        nameFilters: [qsTr("Audio and video files") + " (" + ["aac", "aif", "aiff", "flac", "m4a", "mp3", "oga",
                          "ogg", "opus", "wav", "wma", "avi", "mkv", "mov", "mp4", "webm"]
                          .map(suffix => "*." + suffix + " *." + suffix.toUpperCase()).join(" ") + ")",
                      qsTr("All files") + " (*)"]
        onAccepted: window.session.splitter.start(selectedFile)
    }

    FileDialog {
        id: yaasDialog
        objectName: "yaasDialog"
        title: qsTr("Locate Yaas")
        onAccepted: {
            const found = window.session.splitter.locate(selectedFile)
            yaasFinder.wrong = settingsView.wrongYaas = !found
            if (found && yaasFinder.visible) {
                yaasFinder.close()
                window.split(yaasFinder.forOpenSong)
            }
        }
    }

    Component {
        id: newSaveDialog

        FileDialog {
            objectName: "saveDialog"
            parentWindow: window
            title: qsTr("Save the project")
            fileMode: FileDialog.SaveFile
            defaultSuffix: "kroup"
            nameFilters: [qsTr("Kroup projects") + " (*.kroup)"]
            onAccepted: window.session.saveAs(selectedFile)
            onRejected: window.session.cancelPending()
        }
    }

    SongList {
        id: songList
        theme: appTheme
        session: window.session
    }
    LibraryView {
        id: library
        theme: appTheme
        session: window.session
    }
    SettingsView {
        id: settingsView
        theme: appTheme
        settings: window.session.settings
        splitter: window.session.splitter
        soundOutput: window.session.soundOutput
        onLocateYaasRequested: yaasDialog.open()
    }
    YaasFinder {
        id: yaasFinder
        theme: appTheme
        splitter: window.session.splitter
        onLocateRequested: yaasDialog.open()
    }
    LyricSearch {
        id: lyricSearch
        theme: appTheme
        lyrics: window.session.lyrics
        duration: window.transport.duration
    }
    PartEditor {
        id: partEditor
        theme: appTheme
        parts: window.session.parts
    }
    MissingFiles {
        id: missingFiles
        theme: appTheme
        session: window.session
    }
    UnsavedPrompt {
        id: unsavedPrompt
        theme: appTheme
        session: window.session
        onSaveRequested: {
            close() // makes room for the file dialog
            window.save()
        }
    }

    Shortcut { sequence: "Space"; enabled: window.hasSong; autoRepeat: false; onActivated: window.transport.toggle() }
    Shortcut { sequence: "Shift+Space"; autoRepeat: false; onActivated: window.playSelection() }
    Shortcut { sequence: "L"; enabled: window.hasSong; autoRepeat: false; onActivated: window.transport.toggleLooping() }
    Shortcut { sequence: "Escape"; onActivated: window.transport.clearSelection() }
    Shortcut { sequence: "Home"; onActivated: window.stop() }
    Shortcut { sequence: "Ctrl+Home"; autoRepeat: false; onActivated: window.showCut(window.session.startHere()) }
    // The key named Delete on a Mac is Backspace.
    Shortcut { sequences: appTheme.mac ? ["Delete", "Backspace"] : ["Delete"]; autoRepeat: false; onActivated: window.showCut(window.session.cutSelection()) }
    Shortcut { sequence: "Left"; onActivated: window.seekBy(-5) }
    Shortcut { sequence: "Right"; onActivated: window.seekBy(5) }
    Shortcut { sequence: "Ctrl+Left"; onActivated: window.moveBy(-1, "beat") }
    Shortcut { sequence: "Ctrl+Right"; onActivated: window.moveBy(1, "beat") }
    Shortcut { sequence: "Alt+Left"; onActivated: window.moveBy(-1, "bar") }
    Shortcut { sequence: "Alt+Right"; onActivated: window.moveBy(1, "bar") }
    Shortcut { sequence: "Ctrl+Shift+Left"; onActivated: window.session.practice.resizeSelection(-1, "beat") }
    Shortcut { sequence: "Ctrl+Shift+Right"; onActivated: window.session.practice.resizeSelection(1, "beat") }
    Shortcut { sequence: "Alt+Shift+Left"; onActivated: window.session.practice.resizeSelection(-1, "bar") }
    Shortcut { sequence: "Alt+Shift+Right"; onActivated: window.session.practice.resizeSelection(1, "bar") }
    Shortcut { sequence: "B"; autoRepeat: false; onActivated: window.session.practice.selectBars() }
    Shortcut { sequence: "K"; autoRepeat: false; onActivated: window.session.practice.toggleMetronome() }
    Shortcut { sequence: "T"; autoRepeat: false; onActivated: window.rhythm.tap() }
    Shortcut { sequence: "Up"; onActivated: lanes.decrementCurrentIndex() }
    Shortcut { sequence: "Down"; onActivated: lanes.incrementCurrentIndex() }
    Shortcut { sequence: "M"; autoRepeat: false; onActivated: window.session.tracks.toggleMuted(lanes.currentIndex) }
    Shortcut { sequence: "S"; autoRepeat: false; onActivated: window.session.tracks.toggleSoloed(lanes.currentIndex) }
    Shortcut { sequence: "Ctrl+Up"; onActivated: window.session.tracks.stepGain(lanes.currentIndex, 1) }
    Shortcut { sequence: "Ctrl+Down"; onActivated: window.session.tracks.stepGain(lanes.currentIndex, -1) }
    Shortcut { sequences: [StandardKey.ZoomIn]; onActivated: timeView.zoom(1.5) }
    Shortcut { sequences: [StandardKey.ZoomOut]; onActivated: timeView.zoom(1 / 1.5) }
    Shortcut { sequence: "Ctrl+0"; onActivated: timeView.fit() }
    Shortcut { sequence: "F"; autoRepeat: false; onActivated: timeView.following = !timeView.following }
    Shortcut { sequence: "G"; enabled: window.hasSong; autoRepeat: false; onActivated: snapping.nextMode() }
    Shortcut { sequence: "P"; autoRepeat: false; onActivated: window.createPart() }
    Shortcut { sequence: "Shift+P"; enabled: window.hasSong; autoRepeat: false; onActivated: window.toggleSuggestions() }
    Shortcut { sequence: "Y"; enabled: window.hasSong; autoRepeat: false; onActivated: lyricStrip.toggle() }
    Shortcut { sequence: "Ctrl+S"; enabled: window.hasSong; autoRepeat: false; onActivated: window.save() }
    Shortcut { sequence: "Ctrl+Shift+S"; autoRepeat: false; onActivated: window.saveAs() }
    Shortcut { sequences: [StandardKey.Open]; onActivated: window.chooseFiles(false) }
    Shortcut { sequence: "Ctrl+Shift+O"; onActivated: window.chooseFolder() }
    Shortcut { sequence: "Ctrl+L"; autoRepeat: false; onActivated: window.openLibrary() }
    Shortcut { sequence: "Ctrl+,"; autoRepeat: false; onActivated: settingsView.open() }
    Shortcut { sequence: "Ctrl+Q"; onActivated: window.close() }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        TransportBar {
            Layout.fillWidth: true
            theme: appTheme
            session: window.session
            onStopRequested: window.stop()
            onOnceRequested: window.playSelection()
            onOpenRequested: window.chooseFiles(false)
            onFolderRequested: window.chooseFolder()
            onAddRequested: window.chooseFiles(true)
        }

        Item {
            id: timeline
            Layout.fillWidth: true
            Layout.fillHeight: true

            Row {
                x: 16
                height: ruler.height
                spacing: 6

                LetterButton {
                    objectName: "fitButton"
                    anchors.verticalCenter: parent.verticalCenter
                    implicitWidth: 44
                    implicitHeight: 20
                    theme: appTheme
                    enabled: window.hasSong
                    text: qsTr("Fit")
                    tip: qsTr("Show the whole song (%1)").arg(appTheme.keys("Ctrl+0"))
                    on: timeView.fitted
                    onColor: appTheme.muted
                    onClicked: timeView.fit()
                }
                LetterButton {
                    objectName: "followButton"
                    anchors.verticalCenter: parent.verticalCenter
                    implicitWidth: 60
                    implicitHeight: 20
                    theme: appTheme
                    enabled: window.hasSong
                    text: qsTr("Follow")
                    tip: qsTr("Follow the playhead (F)")
                    on: timeView.following
                    onColor: appTheme.accent
                    onClicked: timeView.following = !timeView.following
                }
                LetterButton {
                    id: projectButton
                    objectName: "projectButton"
                    anchors.verticalCenter: parent.verticalCenter
                    implicitWidth: 84
                    implicitHeight: 20
                    theme: appTheme
                    on: false
                    onColor: appTheme.accent
                    text: qsTr("Project ▾")
                    tip: qsTr("Save the project, open a known song or change the settings")
                    onClicked: projectMenu.popup(projectButton, 0, projectButton.height + 4)

                    ProjectMenu {
                        id: projectMenu
                        theme: appTheme
                        session: window.session
                        onSaveRequested: window.save()
                        onSaveAsRequested: window.saveAs()
                        onSuggestionsRequested: window.toggleSuggestions()
                        onSplitSongRequested: window.split(true)
                        onSplitRequested: window.split(false)
                        onLibraryRequested: window.openLibrary()
                        onSettingsRequested: settingsView.open()
                    }
                }
            }

            LetterButton {
                objectName: "newPartButton"
                x: 16
                y: ruler.height + 4
                implicitWidth: 76
                implicitHeight: 20
                theme: appTheme
                enabled: window.transport.hasSelection && !window.session.loading
                opacity: enabled ? 1 : 0.4
                on: false
                onColor: appTheme.accent
                text: qsTr("Name part")
                tip: qsTr("Create a part from the selection (P)")
                onClicked: window.createPart()
            }
            LetterButton {
                objectName: "snapButton"
                x: 96
                y: ruler.height + 4
                implicitWidth: 96
                implicitHeight: 20
                theme: appTheme
                enabled: window.hasSong
                on: snapping.mode !== "off"
                onColor: appTheme.muted
                text: snapping.mode === "beats" ? qsTr("Snap: beats")
                    : snapping.mode === "time" ? qsTr("Snap: time") : qsTr("Snap: off")
                tip: qsTr("What the edges of the selection and the parts stick to: the beats, "
                          + "the time marks or nothing (G). Hold Shift to place them freely.")
                onClicked: snapping.nextMode()
            }
            LetterButton {
                id: cutButton
                objectName: "cutButton"
                x: 196
                y: ruler.height + 4
                implicitWidth: 56
                implicitHeight: 20
                theme: appTheme
                enabled: window.hasSong && !window.session.loading
                opacity: enabled ? 1 : 0.4
                on: window.session.cutDuration > 0
                onColor: appTheme.muted
                text: qsTr("Cut ▾")
                tip: qsTr("Choose where the song starts, or cut a part of it. The files are not changed.")
                onClicked: cutMenu.popup(cutButton, 0, cutButton.height + 4)

                CutMenu {
                    id: cutMenu
                    theme: appTheme
                    session: window.session
                    onStartRequested: window.showCut(window.session.startHere())
                    onCutRequested: window.showCut(window.session.cutSelection())
                    onRestoreRequested: window.showCut(window.session.restoreCuts())
                }
            }

            Ruler {
                id: ruler
                x: appTheme.headerWidth
                width: parent.width - x
                theme: appTheme
                view: timeView
            }

            ListView {
                id: lanes
                objectName: "lanes"
                highlightMoveDuration: 100
                anchors.top: lyricStrip.bottom
                anchors.bottom: scrollBar.top
                width: parent.width
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                interactive: contentHeight > height
                model: window.session.tracks
                Connections { // a new song: show it whole, select its first track
                    target: window.session.tracks
                    function onModelReset() {
                        timeView.fit()
                        Qt.callLater(() => { lanes.currentIndex = 0 })
                    }
                }
                delegate: TrackLane {
                    width: ListView.view.width
                    theme: appTheme
                    tracks: window.session.tracks
                    view: timeView
                    selected: ListView.isCurrentItem
                    removable: ListView.view.count > 1 && !window.session.loading
                    onSelectRequested: ListView.view.currentIndex = index
                    onRemoveRequested: window.session.removeTrack(index)
                }
                ScrollBar.vertical: ScrollBar {}
            }

            BeatGrid {
                objectName: "beatGrid"
                x: appTheme.headerWidth
                y: ruler.timesHeight
                width: parent.width - x
                height: seekArea.height - y
                rowHeight: ruler.barsHeight
                beats: window.rhythm.beats
                rate: window.rhythm.rate
                start: timeView.start
                span: timeView.span
                color: appTheme.text
            }

            MouseArea {
                id: seekArea
                objectName: "seekArea"
                x: appTheme.headerWidth
                width: parent.width - x
                height: lanes.y + Math.min(lanes.contentHeight, lanes.height)
                enabled: window.hasSong
                preventStealing: true
                function seekTo(x) { window.transport.seek(timeView.secondsAt(x)) }
                onPressed: mouse => seekTo(mouse.x)
                onPositionChanged: mouse => seekTo(mouse.x)
                onWheel: wheel => {
                    const delta = wheel.angleDelta
                    const sideways = Math.abs(delta.x) > Math.abs(delta.y)
                    if (wheel.modifiers & Qt.ControlModifier)
                        timeView.zoomAt(wheel.x, Math.pow(1.25, delta.y / 120))
                    else if (sideways || wheel.modifiers & Qt.ShiftModifier)
                        timeView.scrollTo(timeView.start - (sideways ? delta.x : delta.y) / 120 * timeView.span / 10)
                    else
                        wheel.accepted = false // scrolls the lanes
                }
            }

            Selection {
                id: selection
                x: appTheme.headerWidth
                width: parent.width - x
                height: scrollBar.y
                rulerHeight: ruler.height
                theme: appTheme
                transport: window.transport
                view: timeView
                snap: snapping
            }

            PartStrip { // above the edges of the selection, to be grabbed first
                id: partStrip
                objectName: "partStrip"
                anchors.top: ruler.bottom
                x: appTheme.headerWidth
                width: parent.width - x
                height: 28
                enabled: !window.session.loading
                theme: appTheme
                transport: window.transport
                parts: window.session.parts
                suggestions: window.session.suggestions
                view: timeView
                snap: snapping
                onNameRequested: (start, end) => partEditor.create(start, end)
                onEditRequested: (row, name, color, notes) => partEditor.edit(row, name, color, notes)
            }

            LyricStrip {
                id: lyricStrip
                anchors.top: partStrip.bottom
                width: parent.width
                visible: window.hasSong
                height: visible ? 26 : 0
                theme: appTheme
                lyrics: window.session.lyrics
                transport: window.transport
                view: timeView
                onSearchRequested: lyricSearch.start()
            }

            Rectangle {
                objectName: "playhead"
                visible: window.hasSong && timeView.contains(window.transport.position)
                x: seekArea.x + Math.min(timeView.xAt(window.transport.position), seekArea.width - width)
                width: 2
                height: scrollBar.y
                color: appTheme.accent
            }

            ScrollBar {
                id: scrollBar
                objectName: "scrollBar"
                x: appTheme.headerWidth
                anchors.bottom: parent.bottom
                width: parent.width - x
                height: 12
                orientation: Qt.Horizontal
                policy: ScrollBar.AlwaysOn
                visible: !timeView.fitted
                focusPolicy: Qt.NoFocus
                minimumSize: 0.03
                size: timeView.duration > 0 ? timeView.span / timeView.duration : 1
                onPositionChanged: if (pressed) timeView.scrollTo(position * timeView.duration)
                Binding on position {
                    when: !scrollBar.pressed
                    value: timeView.start / Math.max(timeView.duration, 0.001)
                    restoreMode: Binding.RestoreNone
                }
            }

            WorkNotice {
                anchors.right: parent.right
                anchors.bottom: scrollBar.top
                anchors.margins: 12
                theme: appTheme
                session: window.session
            }

            Column {
                anchors.centerIn: parent
                visible: !window.hasSong
                spacing: 16

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: window.session.loading ? window.session.loading
                        : qsTr("Open the tracks of a song or a folder, or drop them here")
                    color: appTheme.muted
                    font.pixelSize: 17
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    visible: !window.session.loading
                    spacing: 8
                    FlatButton {
                        theme: appTheme
                        text: qsTr("Open song…")
                        onClicked: window.chooseFiles(false)
                    }
                    FlatButton {
                        theme: appTheme
                        text: qsTr("Open folder…")
                        onClicked: window.chooseFolder()
                    }
                    FlatButton {
                        objectName: "splitButton"
                        theme: appTheme
                        enabled: window.session.splitter.state !== "running"
                        text: qsTr("Split a song…")
                        tip: qsTr("Make the tracks of a song from its recording, with Yaas")
                        onClicked: window.split(false)
                    }
                    FlatButton {
                        objectName: "libraryButton"
                        visible: window.session.recents.length > 0
                        theme: appTheme
                        text: qsTr("Library…")
                        tip: qsTr("All the known songs (%1)").arg(appTheme.keys("Ctrl+L"))
                        onClicked: window.openLibrary()
                    }
                }
                Column {
                    anchors.horizontalCenter: parent.horizontalCenter
                    visible: !window.session.loading && window.session.recents.length > 0
                    spacing: 6

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: qsTr("Recent projects")
                        color: appTheme.muted
                        font.pixelSize: 13
                    }
                    Repeater {
                        model: window.session.recents.slice(0, 4)

                        Text {
                            required property int index
                            required property var modelData
                            objectName: "recent" + index
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.min(implicitWidth, 600)
                            text: modelData.name
                            textFormat: Text.PlainText
                            elide: Text.ElideMiddle
                            color: recentHover.hovered ? appTheme.accent : appTheme.text
                            font.pixelSize: 14
                            HoverHandler {
                                id: recentHover
                                cursorShape: Qt.PointingHandCursor
                            }
                            TapHandler { onTapped: window.session.openKnown(modelData.path) }
                            ToolTip.text: modelData.path
                            ToolTip.visible: recentHover.hovered
                            ToolTip.delay: 600
                        }
                    }
                }
            }
        }

        PlayingBar {
            Layout.fillWidth: true
            theme: appTheme
            session: window.session
        }

        SplitBar {
            Layout.fillWidth: true
            theme: appTheme
            session: window.session
        }

        OthersBar {
            Layout.fillWidth: true
            theme: appTheme
            session: window.session
        }

        Rectangle {
            Layout.fillWidth: true
            visible: window.session.message
            implicitHeight: Math.min(messageText.implicitHeight, 120) + 24
            color: appTheme.panel
            clip: true

            Rectangle {
                width: 4
                height: parent.height
                color: appTheme.warning
            }
            Text {
                id: messageText
                objectName: "message"
                anchors.left: parent.left
                anchors.right: dismiss.left
                anchors.top: parent.top
                anchors.margins: 12
                anchors.leftMargin: 16
                text: window.session.message
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: appTheme.text
                font.pixelSize: 13
            }
            FlatButton {
                id: dismiss
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                implicitHeight: 28
                theme: appTheme
                text: qsTr("Dismiss")
                onClicked: window.session.dismissMessage()
            }
        }
    }

    DropArea {
        id: dropArea
        anchors.fill: parent
        enabled: !window.session.loading && !partEditor.visible && !missingFiles.visible
                 && !unsavedPrompt.visible && !songList.visible && !library.visible
                 && !settingsView.visible && !lyricSearch.visible && !yaasFinder.visible
                 && !window.session.confirming
        onEntered: drag => drag.accepted = drag.hasUrls
        onDropped: drop => {
            window.session.openFiles(drop.urls)
            drop.accept(Qt.CopyAction)
        }
        Rectangle {
            anchors.fill: parent
            visible: dropArea.containsDrag
            color: "transparent"
            border.color: appTheme.accent
            border.width: 3
        }
    }
}
