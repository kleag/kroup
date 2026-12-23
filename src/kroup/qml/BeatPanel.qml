import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Corrects the beats that were found. It stays open, without taking the
// keyboard, so that the song can be played and moved meanwhile.
Popup {
    id: panel

    required property Theme theme
    required property var rhythm
    required property bool playing
    readonly property bool ready: rhythm.found && !rhythm.busy

    objectName: "beatPanel"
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
        enabled: panel.ready
        implicitHeight: 30
        Layout.fillWidth: true
    }

    contentItem: GridLayout {
        columns: 3
        columnSpacing: 8
        rowSpacing: 8

        Text {
            objectName: "barLabel"
            Layout.columnSpan: 3
            text: panel.rhythm.busy ? qsTr("Finding the beats…")
                : !panel.rhythm.found ? qsTr("No beat was found. Tap the tempo while playing.")
                : panel.rhythm.bar ? qsTr("%1 beats per bar").arg(panel.rhythm.bar)
                : qsTr("No bar was found")
            color: panel.theme.text
            font.pixelSize: 14
        }

        Label { text: qsTr("Tempo") }
        Action {
            objectName: "halveButton"
            text: qsTr("Half")
            tip: qsTr("Keep one beat out of two")
            onClicked: panel.rhythm.halve()
        }
        Action {
            objectName: "doubleButton"
            text: qsTr("Double")
            tip: qsTr("Add a beat between each two")
            onClicked: panel.rhythm.double()
        }

        Label { text: qsTr("First beat of the bar") }
        Action {
            objectName: "earlierFirstButton"
            text: qsTr("← 1 beat")
            tip: qsTr("Start the bars a beat earlier")
            enabled: panel.ready && panel.rhythm.bar > 0
            onClicked: panel.rhythm.moveFirsts(-1)
        }
        Action {
            objectName: "laterFirstButton"
            text: qsTr("1 beat →")
            tip: qsTr("Start the bars a beat later")
            enabled: panel.ready && panel.rhythm.bar > 0
            onClicked: panel.rhythm.moveFirsts(1)
        }

        Label { text: qsTr("All the beats") }
        Action {
            objectName: "earlierButton"
            text: qsTr("← 10 ms")
            tip: qsTr("Move all the beats earlier")
            autoRepeat: true
            onClicked: panel.rhythm.shift(-0.01)
        }
        Action {
            objectName: "laterButton"
            text: qsTr("10 ms →")
            tip: qsTr("Move all the beats later")
            autoRepeat: true
            onClicked: panel.rhythm.shift(0.01)
        }

        Action {
            objectName: "tapButton"
            Layout.columnSpan: 2
            text: qsTr("Tap the tempo (T)")
            tip: qsTr("Tap on at least 4 beats while playing, then stop: all the beats follow")
            enabled: panel.playing && !panel.rhythm.busy
            onPressed: panel.rhythm.tap()
        }
        Action {
            objectName: "resetButton"
            text: qsTr("Undo all")
            tip: qsTr("Go back to the beats that were found")
            enabled: panel.rhythm.corrected && !panel.rhythm.busy
            onClicked: panel.rhythm.reset()
        }
    }
}
