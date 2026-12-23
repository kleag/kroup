import QtQuick
import QtQuick.Controls.Basic

Item {
    id: lane

    required property Theme theme
    required property real songDuration

    required property int index
    required property string name
    required property string path
    required property string details
    required property real duration

    readonly property color regionColor: theme.regions[Math.max(index, 0) % theme.regions.length] // -1 while being removed

    height: theme.laneHeight

    Rectangle {
        id: header
        width: lane.theme.headerWidth
        height: parent.height - 1
        color: lane.theme.panel

        Rectangle {
            width: 4
            height: parent.height
            color: lane.regionColor
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 16
            anchors.rightMargin: 12
            spacing: 4

            Text {
                width: parent.width
                text: lane.name
                textFormat: Text.PlainText
                elide: Text.ElideMiddle // the end tells the stems apart
                color: lane.theme.text
                font.pixelSize: 14
            }
            Text {
                width: parent.width
                text: lane.theme.time(lane.duration, 0) + "  " + lane.details
                elide: Text.ElideRight
                color: lane.theme.muted
                font.pixelSize: 12
            }
        }
        HoverHandler { id: hover }
        ToolTip.text: lane.path
        ToolTip.visible: hover.hovered
        ToolTip.delay: 600
    }

    Rectangle {
        anchors.left: header.right
        anchors.right: parent.right
        height: parent.height - 1
        color: lane.theme.lane

        Rectangle {
            y: 6
            width: lane.songDuration > 0 ? parent.width * Math.min(1, lane.duration / lane.songDuration) : 0
            height: parent.height - 12
            radius: 3
            color: Qt.alpha(lane.regionColor, 0.45)
            border.color: lane.regionColor
        }
    }
}
