import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// How to play a loop a little faster every few turns. It stays open, like the
// panel of the beats, and leaves the keyboard to the window.
Popup {
    id: panel

    required property Theme theme
    required property var trainer
    readonly property string unit: trainer.inTempo ? qsTr("%1 BPM") : qsTr("%1%")

    objectName: "trainerPanel"
    padding: 16
    closePolicy: Popup.NoAutoClose

    background: Rectangle {
        radius: 4
        color: panel.theme.panel
        border.color: panel.theme.line
    }

    component Label: Text {
        color: panel.theme.muted
        font.pixelSize: 13
        Layout.rightMargin: 8
    }
    component Action: FlatButton {
        theme: panel.theme
        implicitHeight: 30
        Layout.fillWidth: true
        Layout.preferredWidth: Math.max(84, implicitWidth - 16) // some languages need more
    }
    // What is chosen before starting.
    component Choice: Action {
        enabled: !panel.trainer.running
    }
    component Stepper: RowLayout {
        id: stepper
        required property string name
        required property string shown
        Layout.columnSpan: 2
        Layout.fillWidth: true
        spacing: 8

        Choice {
            objectName: stepper.name + "Less"
            Layout.preferredWidth: 40
            text: "−"
            autoRepeat: true
            onClicked: panel.trainer.add(stepper.name, -1)
        }
        Text {
            objectName: stepper.name + "Value"
            Layout.fillWidth: true
            Layout.preferredWidth: 80
            horizontalAlignment: Text.AlignHCenter
            text: stepper.shown
            color: panel.theme.text
            font.pixelSize: 14
            font.features: { "tnum": 1 }
        }
        Choice {
            objectName: stepper.name + "More"
            Layout.preferredWidth: 40
            text: "+"
            autoRepeat: true
            onClicked: panel.trainer.add(stepper.name, 1)
        }
    }

    contentItem: GridLayout {
        columns: 3
        columnSpacing: 8
        rowSpacing: 8

        Label { text: qsTr("Speed trainer") }
        Action {
            objectName: "trainerButton"
            Layout.columnSpan: 2
            text: panel.trainer.running ? qsTr("On") : qsTr("Off")
            tip: panel.trainer.running
                 ? qsTr("Go back to the speed there was before")
                 : qsTr("Loop the selection, or the song, from the first speed")
            on: panel.trainer.running
            onClicked: panel.trainer.toggle()
        }

        Label { text: qsTr("In") }
        Choice {
            objectName: "inPercent"
            text: qsTr("Percent")
            on: !panel.trainer.inTempo
            onClicked: panel.trainer.setInTempo(false)
        }
        Choice {
            objectName: "inTempo"
            enabled: !panel.trainer.running && panel.trainer.tempoKnown
            text: qsTr("BPM")
            tip: qsTr("The tempo of the selection, or of the song, once the beats are known")
            on: panel.trainer.inTempo
            onClicked: panel.trainer.setInTempo(true)
        }

        Label { text: qsTr("From") }
        Stepper { name: "first"; shown: panel.unit.arg(panel.trainer.first) }
        Label { text: qsTr("To") }
        Stepper { name: "last"; shown: panel.unit.arg(panel.trainer.last) }
        Label { text: qsTr("Faster by") }
        Stepper { name: "step"; shown: panel.unit.arg(panel.trainer.step) }
        Label { text: qsTr("Every") }
        Stepper {
            name: "turns"
            shown: panel.trainer.turns > 1 ? qsTr("%1 turns").arg(panel.trainer.turns) : qsTr("1 turn")
        }

        Label { text: qsTr("At the final speed") }
        Choice {
            objectName: "keepLooping"
            text: qsTr("Keep looping")
            Layout.preferredWidth: Math.max(104, implicitWidth - 16)
            on: !panel.trainer.stopAtEnd
            onClicked: panel.trainer.setStopAtEnd(false)
        }
        Choice {
            objectName: "stopAtEnd"
            text: qsTr("Stop")
            Layout.preferredWidth: Math.max(104, implicitWidth - 16)
            tip: qsTr("After as many turns as for the other speeds")
            on: panel.trainer.stopAtEnd
            onClicked: panel.trainer.setStopAtEnd(true)
        }
    }
}
