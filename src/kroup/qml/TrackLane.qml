import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kroup

Item {
    id: lane

    required property Theme theme
    required property var tracks
    required property TimeView view
    required property bool selected
    required property bool removable
    signal selectRequested()
    signal removeRequested()

    required property int index
    required property string name
    required property string path
    required property string details
    required property real duration
    required property bool muted
    required property bool soloed
    required property real gain
    required property bool audible
    required property var peaks

    readonly property color regionColor: theme.regions[Math.max(index, 0) % theme.regions.length] // -1 while being removed

    height: theme.laneHeight

    Rectangle {
        id: header
        width: lane.theme.headerWidth
        height: parent.height - 1
        color: lane.selected ? lane.theme.selected : lane.theme.panel

        TapHandler { onTapped: lane.selectRequested() }

        Rectangle {
            width: lane.selected ? 8 : 4
            height: parent.height
            color: lane.regionColor
        }
        ColumnLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 10
            anchors.topMargin: 8
            anchors.bottomMargin: 8
            spacing: 4

            RowLayout {
                spacing: 6

                Text {
                    Layout.fillWidth: true
                    text: lane.name
                    textFormat: Text.PlainText
                    elide: Text.ElideMiddle // the end tells the stems apart
                    color: lane.theme.text
                    font.pixelSize: 14

                    HoverHandler { id: hover }
                    ToolTip.text: lane.path + "\n" + lane.theme.time(lane.duration, 0) + ", " + lane.details
                    ToolTip.visible: hover.hovered
                    ToolTip.delay: 600
                }
                LetterButton {
                    objectName: "remove" + lane.index
                    implicitWidth: 22
                    implicitHeight: 20
                    theme: lane.theme
                    visible: lane.removable
                    text: "✕"
                    tip: qsTr("Remove from the song. The file is kept.")
                    on: false
                    onColor: lane.theme.muted
                    onClicked: lane.removeRequested() // deletes this item: do it last
                }
            }
            RowLayout {
                spacing: 6

                LetterButton {
                    objectName: "mute" + lane.index
                    theme: lane.theme
                    text: "M"
                    tip: qsTr("Mute (M)")
                    on: lane.muted
                    onColor: lane.theme.warning
                    onClicked: lane.tracks.toggleMuted(lane.index)
                }
                LetterButton {
                    objectName: "solo" + lane.index
                    theme: lane.theme
                    text: "S"
                    tip: qsTr("Solo (S)")
                    on: lane.soloed
                    onColor: lane.theme.solo
                    onClicked: lane.tracks.toggleSoloed(lane.index)
                }
                VolumeSlider {
                    objectName: "volume" + lane.index
                    Layout.fillWidth: true
                    Layout.leftMargin: 4
                    theme: lane.theme
                    gain: lane.gain
                    onGainRequested: gain => lane.tracks.setGain(lane.index, gain)
                }
                Text {
                    objectName: "level" + lane.index
                    Layout.preferredWidth: 36
                    horizontalAlignment: Text.AlignRight
                    text: lane.theme.decibels(lane.gain)
                    color: lane.theme.muted
                    font.pixelSize: 12
                    font.features: { "tnum": 1 }

                    HoverHandler { id: levelHover }
                    TapHandler { onTapped: lane.tracks.setGain(lane.index, 1) }
                    ToolTip.text: qsTr("Volume in dB. Click to go back to 0.")
                    ToolTip.visible: levelHover.hovered
                    ToolTip.delay: 600
                }
            }
        }
    }

    Rectangle {
        anchors.left: header.right
        anchors.right: parent.right
        height: parent.height - 1
        color: lane.theme.lane
        clip: true

        Rectangle {
            // Hides its ends a little out of sight when they are not visible.
            readonly property real end: Math.min(lane.view.xAt(lane.duration), parent.width + 8)
            x: Math.max(lane.view.xAt(0), -8)
            y: 6
            width: Math.max(end - x, 0)
            height: parent.height - 12
            radius: 3
            opacity: lane.audible ? 1 : 0.3
            color: Qt.alpha(lane.regionColor, 0.25)
            border.color: Qt.alpha(lane.regionColor, 0.6)
        }
        Waveform {
            objectName: "waveform" + lane.index
            y: 9
            width: parent.width
            height: parent.height - 18
            opacity: lane.audible ? 1 : 0.3
            peaks: lane.peaks
            start: lane.view.start
            span: lane.view.span
            color: Qt.lighter(lane.regionColor, 1.25)
        }
    }
}
