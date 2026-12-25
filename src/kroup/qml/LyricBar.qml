import QtQuick

// What is sung now, to be read from a distance, and what comes next.
Item {
    id: bar

    required property Theme theme
    required property var lyrics
    required property real margin // on each side

    function lineAt(index) { return lyrics.lines[index]?.text ?? "" }

    objectName: "lyricBar"
    visible: lyrics.known

    Column {
        anchors.centerIn: parent
        width: parent.width - 2 * bar.margin
        spacing: 4

        Text {
            objectName: "sungLine"
            width: parent.width
            height: 32
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: bar.lineAt(bar.lyrics.current)
            textFormat: Text.PlainText
            elide: Text.ElideRight
            fontSizeMode: Text.HorizontalFit
            minimumPixelSize: 13
            color: bar.theme.accent
            font.pixelSize: 24
        }
        Text {
            objectName: "nextLine"
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: bar.lineAt(bar.lyrics.next)
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: bar.theme.muted
            font.pixelSize: 15
        }
    }
}
