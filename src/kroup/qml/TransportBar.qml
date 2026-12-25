import QtQuick
import QtQuick.Layouts

Rectangle {
    id: bar

    required property Theme theme
    required property var session
    readonly property var transport: session.transport
    readonly property var rhythm: session.rhythm
    readonly property var trainer: session.trainer
    readonly property bool hasSong: transport.duration > 0

    signal stopRequested()
    signal onceRequested()
    signal openRequested()
    signal folderRequested()
    signal addRequested()

    color: theme.panel
    implicitHeight: 64

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12
        anchors.rightMargin: 12
        spacing: 8

        FlatButton {
            objectName: "playButton"
            theme: bar.theme
            enabled: bar.hasSong
            symbol: bar.transport.playing ? "pause" : "play"
            tip: bar.transport.playing ? qsTr("Pause (Space)") : qsTr("Play (Space)")
            onClicked: bar.transport.toggle()
        }
        FlatButton {
            theme: bar.theme
            enabled: bar.hasSong
            symbol: "stop"
            tip: qsTr("Stop and go back to the start (Home)")
            onClicked: bar.stopRequested()
        }
        FlatButton {
            objectName: "loopButton"
            theme: bar.theme
            enabled: bar.hasSong
            symbol: "loop"
            on: bar.transport.looping
            tip: bar.transport.hasSelection
                 ? qsTr("Loop the selection (L)")
                 : qsTr("Loop the song (L). Drag on the ruler to select a part.")
            onClicked: bar.transport.toggleLooping()
        }
        FlatButton {
            objectName: "onceButton"
            theme: bar.theme
            enabled: bar.transport.hasSelection
            symbol: "once"
            tip: qsTr("Play the selection once (%1)").arg(bar.theme.keys("Shift+Space"))
            onClicked: bar.onceRequested()
        }
        FlatButton {
            objectName: "clearButton"
            theme: bar.theme
            enabled: bar.transport.hasSelection
            symbol: "clear"
            tip: qsTr("Clear the selection (Escape)")
            onClicked: bar.transport.clearSelection()
        }
        Text {
            Layout.leftMargin: 8
            Layout.preferredWidth: 104
            horizontalAlignment: Text.AlignRight
            text: bar.theme.time(bar.transport.position, 1)
            color: bar.hasSong ? bar.theme.text : bar.theme.muted
            font.pixelSize: 30
            font.features: { "tnum": 1 }
        }
        Text {
            Layout.alignment: Qt.AlignBaseline
            text: "/ " + bar.theme.time(bar.transport.duration, 1)
            color: bar.theme.muted
            font.pixelSize: 15
            font.features: { "tnum": 1 }
        }
        MagnetSlider {
            objectName: "speedSlider"
            Layout.leftMargin: 8
            Layout.preferredWidth: 100
            theme: bar.theme
            from: bar.transport.minimumSpeed
            to: bar.transport.maximumSpeed
            target: bar.transport.speed
            marks: [0.5, 0.75, 1]
            onTargetRequested: target => bar.transport.setSpeed(target)
            Accessible.name: qsTr("Speed")
        }
        FlatButton {
            objectName: "speedLabel"
            implicitWidth: 52
            theme: bar.theme
            enabled: bar.hasSong
            text: qsTr("%1%").arg(Math.round(bar.transport.speed * 100))
            textColor: bar.transport.speed !== 1 ? bar.theme.accent : bar.theme.text
            tip: qsTr("Speed trainer: play a loop a little faster every few turns")
            on: trainerPanel.visible || bar.trainer.running
            onClicked: {
                beatPanel.close()
                practicePanel.close()
                trainerPanel.visible ? trainerPanel.close() : trainerPanel.open()
            }

            TrainerPanel {
                id: trainerPanel
                y: parent.height + 16
                theme: bar.theme
                trainer: bar.trainer
            }
        }
        FlatButton {
            objectName: "tempoButton"
            implicitWidth: 76
            theme: bar.theme
            enabled: bar.hasSong
            text: qsTr("%1 BPM").arg(bar.rhythm.tempo ? Math.round(bar.rhythm.tempo) : bar.rhythm.busy ? "…" : "–")
            tip: bar.rhythm.busy ? qsTr("Finding the beats") : qsTr("Tempo at the playhead. Click to correct the beats.")
            on: beatPanel.visible
            onClicked: {
                practicePanel.close()
                trainerPanel.close()
                beatPanel.visible ? beatPanel.close() : beatPanel.open()
            }

            BeatPanel {
                id: beatPanel
                y: parent.height + 16
                theme: bar.theme
                rhythm: bar.rhythm
                playing: bar.transport.playing
            }
        }
        FlatButton {
            objectName: "practiceButton"
            implicitWidth: 40
            theme: bar.theme
            enabled: bar.hasSong
            symbol: "metronome"
            tip: qsTr("Play in rhythm: metronome (K), count-in, pause on a beat")
            on: practicePanel.visible || bar.session.practice.metronome
            onClicked: {
                beatPanel.close()
                trainerPanel.close()
                practicePanel.visible ? practicePanel.close() : practicePanel.open()
            }

            PracticePanel {
                id: practicePanel
                y: parent.height + 16
                theme: bar.theme
                practice: bar.session.practice
                rhythm: bar.rhythm
                transport: bar.transport
            }
        }
        Text {
            objectName: "status"
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            maximumLineCount: 3  // some fonts are wide
            elide: Text.ElideRight
            text: bar.session.loading ? bar.session.loading
                : bar.transport.limited ? qsTr("Too loud, volume reduced")
                : bar.transport.stopping ? qsTr("Pausing on the beat")
                : bar.transport.counting ? qsTr("Count-in")
                : bar.trainer.progress
            color: bar.transport.limited && !bar.session.loading ? bar.theme.warning : bar.theme.muted
            font.pixelSize: 13
        }
        FlatButton {
            theme: bar.theme
            enabled: !bar.session.loading
            visible: bar.hasSong
            text: qsTr("Add tracks…")
            onClicked: bar.addRequested()
        }
        FlatButton {
            theme: bar.theme
            enabled: !bar.session.loading
            text: qsTr("Open song…")
            onClicked: bar.openRequested()
        }
        FlatButton {
            theme: bar.theme
            enabled: !bar.session.loading
            text: qsTr("Open folder…")
            onClicked: bar.folderRequested()
        }
    }
}
