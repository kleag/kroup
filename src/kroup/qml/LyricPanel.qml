import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Moves the lyrics. It stays open, without taking the keyboard, so that the song
// can be played meanwhile.
Popup {
    id: panel

    required property Theme theme
    required property var lyrics
    signal searchRequested()

    objectName: "lyricPanel"
    padding: 16
    closePolicy: Popup.NoAutoClose

    Connections {
        target: panel.lyrics
        function onChanged() {
            if (!panel.lyrics.known)
                panel.close()
        }
    }

    background: Rectangle {
        radius: 4
        color: panel.theme.panel
        border.color: panel.theme.line
    }

    component Action: FlatButton {
        theme: panel.theme
        implicitHeight: 30
        Layout.fillWidth: true
    }

    contentItem: GridLayout {
        columns: 4
        columnSpacing: 8
        rowSpacing: 8

        Text {
            objectName: "lyricsName"
            Layout.columnSpan: 4
            Layout.fillWidth: true
            Layout.preferredWidth: 1 // does not make the panel wider
            text: panel.lyrics.name
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: panel.theme.text
            font.pixelSize: 14
        }

        Repeater {
            model: [{ by: -1, text: qsTr("← 1 s") }, { by: -0.1, text: qsTr("← 0.1 s") },
                    { by: 0.1, text: qsTr("0.1 s →") }, { by: 1, text: qsTr("1 s →") }]

            Action {
                required property var modelData
                objectName: "shift" + modelData.by
                text: modelData.text
                tip: modelData.by < 0 ? qsTr("Show all the lines earlier") : qsTr("Show all the lines later")
                autoRepeat: true
                onClicked: panel.lyrics.shift(modelData.by)
            }
        }

        Action {
            objectName: "firstLineButton"
            Layout.columnSpan: 4
            text: qsTr("The first line is sung at the playhead")
            tip: qsTr("Move all the lines, so that the first one is there")
            onClicked: panel.lyrics.startHere()
        }
        Action {
            objectName: "otherLyricsButton"
            Layout.columnSpan: 2
            text: qsTr("Choose others…")
            onClicked: panel.searchRequested()
        }
        Action {
            objectName: "removeLyricsButton"
            Layout.columnSpan: 2
            text: qsTr("Remove")
            tip: qsTr("Show no lyrics for this song")
            onClicked: panel.lyrics.remove()
        }
    }
}
