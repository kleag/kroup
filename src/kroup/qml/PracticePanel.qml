import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// How to play in rhythm. Like the panel of the beats, it stays open and leaves
// the keyboard to the window, except while a tempo is typed.
Popup {
    id: panel

    required property Theme theme
    required property var practice
    required property var rhythm
    required property var transport
    readonly property bool ready: rhythm.found

    objectName: "practicePanel"
    padding: 16
    closePolicy: Popup.NoAutoClose
    onClosed: tempoField.focus = false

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
        Layout.preferredWidth: Math.max(84, implicitWidth - 16) // some languages need more
    }

    component Resize: RowLayout {
        id: resize
        required property string unit
        required property string name
        required property string keys
        Layout.columnSpan: 3
        Layout.fillWidth: true
        spacing: 8

        Action {
            objectName: "shorter" + resize.unit
            enabled: panel.ready && panel.transport.hasSelection
            text: "− " + resize.name
            tip: qsTr("Make the selection shorter (%1)").arg(panel.theme.keys(resize.keys + "+Left"))
            onClicked: panel.practice.resizeSelection(-1, resize.unit)
        }
        Action {
            objectName: "longer" + resize.unit
            text: "+ " + resize.name
            tip: qsTr("Make the selection longer (%1)").arg(panel.theme.keys(resize.keys + "+Right"))
            onClicked: panel.practice.resizeSelection(1, resize.unit)
        }
    }

    // A click anywhere else gives the keyboard back. This only watches: whatever
    // is below gets the click. The panel and the window get theirs separately.
    component Watcher: MouseArea {
        anchors.fill: parent
        z: 1
        visible: tempoField.activeFocus
        onPressed: mouse => {
            mouse.accepted = false
            if (!tempoField.contains(mapToItem(tempoField, mouse.x, mouse.y)))
                tempoField.focus = false
        }
    }
    contentItem: Item {
        implicitWidth: grid.implicitWidth
        implicitHeight: grid.implicitHeight

        Watcher {}
        Watcher { parent: panel.parent.Window.contentItem }

        GridLayout {
            id: grid
            anchors.fill: parent
            columns: 4
            columnSpacing: 8
            rowSpacing: 8

            Text {
                Layout.columnSpan: 4
                visible: !panel.ready
                text: panel.rhythm.busy ? qsTr("Finding the beats…")
                                        : qsTr("No beat was found. Tap the tempo (T) while playing.")
                color: panel.theme.text
                font.pixelSize: 14
            }

            Label { text: qsTr("Tempo (BPM)") }
            Action {
                objectName: "slowerButton"
                text: "−"
                tip: qsTr("Slower by 1 BPM")
                autoRepeat: true
                onClicked: panel.practice.setTempo(Math.round(panel.rhythm.tempo) - 1)
            }
            TextField {
                id: tempoField
                objectName: "tempoField"

                readonly property string shown: panel.rhythm.tempo ? Math.round(panel.rhythm.tempo) : "–"

                Layout.fillWidth: true
                Layout.preferredWidth: Math.max(84, implicitWidth - 16) // some languages need more
                implicitHeight: 30
                padding: 0
                enabled: panel.ready
                opacity: enabled ? 1 : 0.4
                focusPolicy: Qt.ClickFocus
                horizontalAlignment: TextInput.AlignHCenter
                verticalAlignment: TextInput.AlignVCenter
                validator: IntValidator { bottom: 1; top: 999 }
                color: panel.theme.text
                selectionColor: panel.theme.accent
                font.pixelSize: 14
                Accessible.name: qsTr("Tempo")
                background: Rectangle {
                    radius: 4
                    color: panel.theme.window
                    border.color: tempoField.activeFocus ? panel.theme.accent : panel.theme.line
                }
                // It follows the playhead, except while typing.
                Binding on text {
                    when: !tempoField.activeFocus
                    value: tempoField.shown
                    restoreMode: Binding.RestoreNone
                }
                onActiveFocusChanged: if (activeFocus) Qt.callLater(selectAll) // after the click that moves the cursor
                onAccepted: {
                    panel.practice.setTempo(parseInt(text))
                    focus = false
                }
                Keys.onEscapePressed: focus = false
            }
            Action {
                objectName: "fasterButton"
                text: "+"
                tip: qsTr("Faster by 1 BPM")
                autoRepeat: true
                onClicked: panel.practice.setTempo(Math.round(panel.rhythm.tempo) + 1)
            }

            Label { text: qsTr("Metronome") }
            Action {
                objectName: "metronomeButton"
                text: panel.practice.metronome ? qsTr("On") : qsTr("Off")
                tip: qsTr("Click on each beat (K)")
                on: panel.practice.metronome
                onClicked: panel.practice.toggleMetronome()
            }
            VolumeSlider {
                objectName: "clickSlider"
                Layout.columnSpan: 2
                Layout.fillWidth: true
                theme: panel.theme
                gain: panel.practice.clickGain
                onGainRequested: gain => panel.practice.setClickGain(gain)
                Accessible.name: qsTr("Volume of the metronome and the count-in")
            }

            Label { text: qsTr("Count-in") }
            Repeater {
                model: [qsTr("None"), qsTr("1 bar"), qsTr("2 bars")]
                Action {
                    required property int index
                    required property string modelData
                    objectName: "countIn" + index
                    enabled: true  // it is silent without beats
                    text: modelData
                    on: panel.practice.countIn === index
                    onClicked: panel.practice.setCountIn(index)
                }
            }
            Item {}
            Action {
                objectName: "countTurnsButton"
                Layout.columnSpan: 3
                enabled: panel.ready && panel.practice.countIn > 0
                text: qsTr("Before each turn of a loop")
                on: panel.practice.countTurns
                onClicked: panel.practice.toggleCountTurns()
            }

            Label { text: qsTr("Pause") }
            Repeater {
                model: [{ unit: "", name: qsTr("At once") }, { unit: "beat", name: qsTr("On a beat") },
                        { unit: "bar", name: qsTr("On a bar") }]
                Action {
                    required property var modelData
                    objectName: "stopOn" + modelData.unit
                    text: modelData.name
                    tip: modelData.unit ? qsTr("Go on until then when pausing. Pause again to stop at once.") : text
                    on: panel.transport.stopOn === modelData.unit
                    onClicked: panel.transport.setStopOn(modelData.unit)
                }
            }

            Label { text: qsTr("Selection") }
            Action {
                objectName: "selectBarsButton"
                Layout.columnSpan: 3
                text: qsTr("Whole bars (B)")
                tip: qsTr("Select the bar at the playhead, or move the edges of the selection to the nearest bars")
                onClicked: panel.practice.selectBars()
            }
            Item {}
            Resize { unit: "beat"; name: qsTr("1 beat"); keys: "Ctrl+Shift" }
            Item {}
            Resize { unit: "bar"; name: qsTr("1 bar"); keys: "Alt+Shift" }
        }
    }
}
