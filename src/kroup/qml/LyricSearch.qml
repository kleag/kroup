import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Looks for lyrics, to choose those of the song.
ModalPopup {
    id: popup

    required property var lyrics
    required property real duration // of the song
    readonly property int rowHeight: 56

    objectName: "lyricSearch"
    width: Math.min(640, parent.width - 48)
    height: parent.height - 48

    function start() {
        field.text = lyrics.title
        open()
        field.forceActiveFocus()
        field.selectAll()
        if (field.text && lyrics.results.length === 0 && lyrics.state !== "searching")
            lyrics.search(field.text)
    }
    function choose(index) {
        lyrics.choose(index)
        close()
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            text: qsTr("Artist and title of the song")
            color: popup.theme.muted
            font.pixelSize: 14
        }
        RowLayout {
            spacing: 8

            TextField {
                id: field
                objectName: "lyricField"
                Layout.fillWidth: true
                color: popup.theme.text
                selectionColor: popup.theme.accent
                selectedTextColor: popup.theme.window
                font.pixelSize: 15
                maximumLength: 200
                background: Rectangle {
                    radius: 3
                    color: popup.theme.lane
                    border.color: field.activeFocus ? popup.theme.accent : popup.theme.line
                }
                Keys.onReturnPressed: popup.lyrics.search(text)
                Keys.onEnterPressed: popup.lyrics.search(text)
            }
            FlatButton {
                objectName: "searchLyrics"
                implicitHeight: 32
                theme: popup.theme
                text: qsTr("Search")
                onClicked: popup.lyrics.search(field.text)
            }
        }
        Text {
            objectName: "searchState"
            Layout.fillWidth: true
            text: popup.lyrics.state === "searching" ? qsTr("Looking for the lyrics…")
                : popup.lyrics.state === "failed" ? popup.lyrics.problem
                : popup.lyrics.state === "nothing" ? qsTr("No lyrics were found.")
                : popup.lyrics.results.length > 0
                    ? qsTr("This song lasts %1. Lyrics of a recording as long are more likely to be in time.")
                      .arg(popup.theme.time(popup.duration, 0))
                : qsTr("The title is sent to lrclib.net, a free database of lyrics.")
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            color: popup.theme.muted
            font.pixelSize: 13
        }
        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: popup.lyrics.results
            ScrollBar.vertical: ScrollBar {}

            delegate: Rectangle {
                id: result

                required property int index
                required property var modelData

                objectName: "result" + index
                width: ListView.view.width
                height: popup.rowHeight
                radius: 4
                color: hover.hovered ? popup.theme.selected : "transparent"

                HoverHandler { id: hover }
                TapHandler { onTapped: popup.choose(result.index) }

                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 12
                    width: parent.width - 100
                    spacing: 4

                    Text {
                        width: parent.width
                        text: result.modelData.artist + " – " + result.modelData.title
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: popup.theme.text
                        font.pixelSize: 14
                    }
                    Text {
                        width: parent.width
                        text: result.modelData.start
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                        color: popup.theme.muted
                        font.pixelSize: 12
                    }
                }
                Text {
                    anchors.right: parent.right
                    anchors.rightMargin: 16
                    anchors.verticalCenter: parent.verticalCenter
                    text: popup.theme.time(result.modelData.duration, 0)
                    color: Math.abs(result.modelData.duration - popup.duration) <= 3 ? popup.theme.accent
                                                                                      : popup.theme.muted
                    font.pixelSize: 14
                }
            }
        }
        FlatButton {
            objectName: "closeLyricSearch"
            Layout.alignment: Qt.AlignRight
            implicitHeight: 32
            theme: popup.theme
            text: qsTr("Close")
            onClicked: popup.close()
        }
    }
}
