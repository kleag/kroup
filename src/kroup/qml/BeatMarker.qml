import QtQuick

// The number of the bar, then its beats, with the one being heard highlighted.
Item {
    id: marker

    required property Theme theme
    required property var rhythm
    required property real maximumWidth
    readonly property int beats: rhythm.barBeats
    readonly property int beat: rhythm.beatNumber
    readonly property int spacing: 4
    readonly property int widest: 40
    readonly property real cellWidth: Math.min(widest, Math.floor((maximumWidth - cells.x + spacing)
                                                              / Math.max(beats, 1)) - spacing)
    readonly property bool crowded: cellWidth < 18 // no room for the digits

    // With enough room
    function widthOf(beats) { return cells.x + beats * (widest + spacing) - spacing }

    implicitWidth: cells.x + cells.width
    implicitHeight: 40
    Accessible.role: Accessible.StaticText
    Accessible.name: qsTr("Bar %1, beat %2 of %3").arg(rhythm.barNumber).arg(beat).arg(beats)

    Text {
        objectName: "barNumber"
        width: 50 // 3 digits
        height: parent.height
        horizontalAlignment: Text.AlignRight
        verticalAlignment: Text.AlignVCenter
        text: marker.rhythm.barNumber || "–"
        color: marker.theme.text
        font.pixelSize: 26
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 13
        font.features: { "tnum": 1 }
    }

    Row {
        id: cells
        x: 62
        height: parent.height
        spacing: marker.spacing

        Repeater {
            model: marker.crowded ? 0 : marker.beats

            Rectangle {
                id: cell

                required property int index
                readonly property bool current: index + 1 === marker.beat

                objectName: "beat" + (index + 1)
                width: marker.cellWidth
                height: cells.height
                radius: 4
                color: current ? marker.theme.accent : marker.theme.lane
                border.color: current ? marker.theme.accent : marker.theme.line

                Text {
                    anchors.centerIn: parent
                    text: cell.index + 1
                    color: cell.current ? marker.theme.window : marker.theme.muted
                    font.pixelSize: cell.width < 28 ? 14 : 22
                    font.bold: cell.current
                }
            }
        }
        Text {
            objectName: "crowdedBeats"
            visible: marker.crowded
            height: parent.height
            verticalAlignment: Text.AlignVCenter
            text: (marker.beat || "–") + " / " + marker.beats
            color: marker.theme.accent
            font.pixelSize: 26
            font.features: { "tnum": 1 }
        }
    }
}
