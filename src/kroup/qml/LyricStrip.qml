import QtQuick
import QtQuick.Controls.Basic

// The lines of the lyrics, where they are sung. Click one to go there.
// The button at the left finds and moves them.
Item {
    id: strip

    required property Theme theme
    required property var lyrics
    required property var transport
    required property TimeView view
    signal searchRequested()

    objectName: "lyricStrip"

    // Without lyrics, there is nothing to correct.
    function toggle() {
        if (!lyrics.known)
            searchRequested()
        else if (panel.visible)
            panel.close()
        else
            panel.open()
    }

    LetterButton {
        objectName: "lyricsButton"
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        implicitWidth: 76
        implicitHeight: 20
        theme: strip.theme
        on: panel.visible
        onColor: strip.theme.muted
        text: strip.lyrics.known ? qsTr("Lyrics ▾") : qsTr("Lyrics…")
        tip: strip.lyrics.known ? qsTr("Move the lyrics, or choose others (Y)") : qsTr("Look for the lyrics (Y)")
        onClicked: strip.toggle()

        LyricPanel {
            id: panel
            y: parent.height + 6
            theme: strip.theme
            lyrics: strip.lyrics
            onSearchRequested: strip.searchRequested()
        }
    }

    Item {
        id: area
        x: strip.theme.headerWidth
        width: parent.width - x
        height: parent.height
        clip: true

        Rectangle {
            anchors.fill: parent
            color: strip.theme.window
        }
        Text {
            objectName: "lyricsHint"
            anchors.verticalCenter: parent.verticalCenter
            x: 8
            width: parent.width - 16
            visible: !strip.lyrics.known
            text: strip.lyrics.state === "searching" ? qsTr("Looking for the lyrics…")
                : strip.lyrics.state === "unsure" ? qsTr("Some lyrics may be those of this song: press Y to choose")
                : strip.lyrics.state === "failed" ? strip.lyrics.problem
                : strip.lyrics.state === "nothing" ? qsTr("No lyrics were found. Press Y to look for another title.")
                : qsTr("Press Y to look for the lyrics")
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: strip.theme.muted
            font.pixelSize: 12
        }

        Repeater {
            model: strip.lyrics.lines

            MouseArea {
                id: line

                required property int index
                required property var modelData
                readonly property bool sung: strip.lyrics.current === index

                objectName: "lyric" + index
                x: strip.view.xAt(modelData.start)
                width: Math.max(strip.view.xAt(modelData.end) - x, 2)
                height: area.height
                visible: x < area.width && x + width > 0
                hoverEnabled: true
                onClicked: strip.transport.seek(modelData.start)

                Rectangle {
                    anchors.fill: parent
                    anchors.topMargin: 2
                    anchors.bottomMargin: 2
                    anchors.rightMargin: line.width > 4 ? 1 : 0
                    radius: 2
                    color: line.sung || line.containsMouse ? strip.theme.selected : strip.theme.lane
                    border.color: line.sung ? strip.theme.accent : strip.theme.line
                }
                Text {
                    // Stays in sight when the start of the line is not.
                    x: Math.max(5, 5 - line.x)
                    width: line.width - x - 5
                    visible: width > 20
                    anchors.verticalCenter: parent.verticalCenter
                    text: line.modelData.text
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: line.sung ? strip.theme.accent : strip.theme.text
                    font.pixelSize: 12
                }
                ToolTip {
                    id: tip
                    visible: line.containsMouse && !line.pressed
                    delay: 400
                    contentItem: Text {
                        text: line.modelData.text
                        textFormat: Text.PlainText
                        color: tip.palette.toolTipText
                    }
                }
            }
        }
    }
}
