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

    width: 1240
    height: 560
    minimumWidth: 1240
    minimumHeight: 320
    visible: true
    title: session.title || "Kroup"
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

    function seekBy(seconds) {
        const target = Math.max(0, Math.min(transport.position + seconds, transport.duration))
        transport.seek(target)
        timeView.reveal(target)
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
        held: seekArea.pressed || selection.held
    }

    FileDialog {
        id: fileDialog
        objectName: "fileDialog"
        property bool adding: false
        title: adding ? qsTr("Add tracks") : qsTr("Open the tracks of a song")
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTr("Audio files") + " (*.wav *.flac *.ogg *.mp3 *.aif *.aiff *.WAV *.FLAC *.OGG *.MP3)",
                      qsTr("All files") + " (*)"]
        onAccepted: adding ? window.session.addFiles(selectedFiles)
                           : window.session.openFiles(selectedFiles)
    }

    FolderDialog {
        id: folderDialog
        title: qsTr("Open a folder of songs")
        onAccepted: window.session.openFiles([selectedFolder])
    }

    SongList {
        theme: appTheme
        session: window.session
    }

    Shortcut { sequence: "Space"; enabled: window.hasSong; autoRepeat: false; onActivated: window.transport.toggle() }
    Shortcut { sequence: "Shift+Space"; autoRepeat: false; onActivated: window.playSelection() }
    Shortcut { sequence: "L"; enabled: window.hasSong; autoRepeat: false; onActivated: window.transport.toggleLooping() }
    Shortcut { sequence: "Escape"; onActivated: window.transport.clearSelection() }
    Shortcut { sequence: "Home"; onActivated: window.stop() }
    Shortcut { sequence: "Left"; onActivated: window.seekBy(-5) }
    Shortcut { sequence: "Right"; onActivated: window.seekBy(5) }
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
    Shortcut { sequences: [StandardKey.Open]; onActivated: window.chooseFiles(false) }
    Shortcut { sequence: "Ctrl+Shift+O"; onActivated: window.chooseFolder() }
    Shortcut { sequences: [StandardKey.Quit]; onActivated: window.close() }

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
                    tip: qsTr("Show the whole song (Ctrl+0)")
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
                anchors.top: ruler.bottom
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
                    onSelectRequested: ListView.view.currentIndex = index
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
                height: ruler.height + Math.min(lanes.contentHeight, lanes.height)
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
                }
            }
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
        enabled: !window.session.loading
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
