import QtQuick
import QtQuick.Controls.Basic

// The songs of a folder, to choose one. Being modal, it also blocks the
// shortcuts of the window.
Popup {
    id: popup

    required property Theme theme
    required property var session
    readonly property var songs: session.songs
    readonly property int rowHeight: 56

    objectName: "songList"
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(640, parent.width - 48)
    height: Math.min(heading.height + songs.length * rowHeight + 2 * padding, parent.height - 48)
    padding: 12
    modal: true
    focus: true

    onSongsChanged: {
        if (songs.length > 0) {
            list.currentIndex = 0
            open()
        } else {
            close()
        }
    }
    onClosed: if (songs.length > 0) session.dismissSongs()

    background: Rectangle {
        radius: 4
        color: popup.theme.panel
        border.color: popup.theme.line
    }

    contentItem: Item {
        Text {
            id: heading
            height: 36
            leftPadding: 12
            text: qsTr("Choose a song")
            color: popup.theme.muted
            font.pixelSize: 14
        }
        ListView {
            id: list
            objectName: "songs"
            anchors.fill: parent
            anchors.topMargin: heading.height
            clip: true
            focus: true
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: 100
            model: popup.songs
            Keys.onReturnPressed: popup.session.openSong(currentIndex)
            Keys.onEnterPressed: popup.session.openSong(currentIndex)
            ScrollBar.vertical: ScrollBar {}

            delegate: Rectangle {
                id: song

                required property int index
                required property var modelData

                objectName: "song" + index
                width: ListView.view.width
                height: popup.rowHeight
                radius: 4
                color: ListView.isCurrentItem ? popup.theme.selected
                     : hover.hovered ? popup.theme.lane : "transparent"

                HoverHandler { id: hover }
                TapHandler { onTapped: popup.session.openSong(song.index) }

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 12
                    width: parent.width - 24
                    spacing: 4

                    Text {
                        width: parent.width
                        text: song.modelData.title
                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle
                        color: popup.theme.text
                        font.pixelSize: 14
                    }
                    Text {
                        width: parent.width
                        text: song.modelData.instruments
                              + (song.modelData.variant ? "  (" + song.modelData.variant + ")" : "")
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: popup.theme.muted
                        font.pixelSize: 12
                    }
                }
            }
        }
    }
}
