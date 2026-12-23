import QtQuick
import QtQuick.Controls.Basic

// The named parts of the song. Click one to select it, drag it to move it,
// drag its ends to change them, double-click it to edit it. What is dragged
// sticks to useful places.
Item {
    id: strip

    required property Theme theme
    required property var transport
    required property var parts
    required property TimeView view
    required property Snap snap
    readonly property real shortest: 0.1 // seconds
    property bool held: false // true while the user drags a part
    signal editRequested(int row, string name, string color, string notes)

    clip: true

    Rectangle {
        anchors.fill: parent
        color: strip.theme.window
    }
    Text {
        objectName: "partsHint"
        anchors.verticalCenter: parent.verticalCenter
        x: 8
        visible: repeater.count === 0 && strip.transport.duration > 0
        text: strip.transport.hasSelection ? qsTr("Press P to name the selected part")
                                           : qsTr("Drag on the ruler to select a part, then press P to name it")
        color: strip.theme.muted
        font.pixelSize: 12
    }

    Repeater {
        id: repeater
        model: strip.parts

        MouseArea {
            id: part

            required property int index
            required property string name
            required property string color
            required property string notes
            required property real start
            required property real end

            // While dragging, the times to show instead.
            property bool dragging: false
            property real newStart: 0
            property real newEnd: 0
            property int grabbed: 0 // -1: the start, 0: the whole part, 1: the end
            property real pressedAt: 0 // in pixels
            property real pressedSeconds: 0 // the view may move during a drag

            readonly property real shownStart: dragging ? newStart : start
            readonly property real shownEnd: dragging ? newEnd : end
            readonly property bool selected: strip.transport.hasSelection
                && Math.abs(strip.transport.selectionStart - Math.min(start, strip.transport.duration)) < 0.001
                && Math.abs(strip.transport.selectionEnd - Math.min(end, strip.transport.duration)) < 0.001
            readonly property real reach: Math.min(6, width / 4) // of the ends

            objectName: "part" + index
            x: strip.view.xAt(shownStart)
            y: 2
            z: 1 / Math.max(end - start, 0.001) // the shorter ones on top
            width: Math.max(strip.view.xAt(shownEnd) - x, 6)
            height: strip.height - 4
            hoverEnabled: true
            preventStealing: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: (pressed ? grabbed !== 0 : endAt(mouseX) !== 0) ? Qt.SizeHorCursor : Qt.ArrowCursor

            function endAt(x) { return x < reach ? -1 : x > width - reach ? 1 : 0 }
            // The part moves under the mouse: measure from what does not.
            function stripX(mouse) { return mapToItem(strip, mouse.x, 0).x }

            function dragTo(x, modifiers) {
                const moved = strip.view.secondsAt(x) - pressedSeconds
                const duration = strip.transport.duration
                const to = strip.snap.at((grabbed > 0 ? end : start) + moved, modifiers)
                newStart = start
                newEnd = end
                if (grabbed < 0) {
                    newStart = Math.max(0, Math.min(to, end - strip.shortest))
                } else if (grabbed > 0) {
                    newEnd = Math.max(start + strip.shortest, Math.min(to, Math.max(duration, end)))
                } else {
                    newStart = Math.max(0, Math.min(to, Math.max(duration - (end - start), start)))
                    newEnd = newStart + (end - start)
                }
                dragging = true
            }
            function endDrag() {
                const wasSelected = selected
                const from = newStart, to = newEnd
                strip.parts.move(index, from, to)
                dragging = false
                if (wasSelected)
                    strip.transport.select(from, to)
            }
            function edit() { strip.editRequested(index, name, color, notes) }

            onPressed: mouse => {
                pressedAt = stripX(mouse)
                pressedSeconds = strip.view.secondsAt(pressedAt)
                grabbed = endAt(mouse.x)
                strip.held = true
            }
            onPositionChanged: mouse => {
                if (pressedButtons & Qt.LeftButton
                        && (dragging || Math.abs(stripX(mouse) - pressedAt) >= Application.styleHints.startDragDistance))
                    dragTo(stripX(mouse), mouse.modifiers)
            }
            onReleased: mouse => {
                strip.held = false
                if (dragging)
                    endDrag()
                else if (mouse.button === Qt.LeftButton)
                    strip.transport.select(start, end)
                else
                    edit()
            }
            onCanceled: {
                strip.held = false
                dragging = false
            }
            onDoubleClicked: mouse => { if (mouse.button === Qt.LeftButton) edit() }

            Rectangle {
                anchors.fill: parent
                radius: 3
                color: Qt.darker(part.color, part.containsMouse || part.pressed ? 1.15 : 1.4)
                border.color: part.selected ? strip.theme.accent : part.color
                border.width: part.selected ? 2 : 1
            }
            Row {
                // Stays in sight when the start of the part is not.
                x: Math.max(8, 8 - part.x)
                anchors.verticalCenter: parent.verticalCenter
                width: Math.max(part.width - x - 6, 0)
                spacing: 8
                clip: true

                Text {
                    id: label
                    width: Math.min(implicitWidth, parent.width)
                    text: part.name
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: strip.theme.text
                    font.pixelSize: 13
                }
                Text {
                    anchors.baseline: label.baseline
                    width: Math.max(parent.width - label.width - parent.spacing, 0)
                    visible: width > 20
                    text: part.notes.replace(/\s+/g, " ")
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: Qt.alpha(strip.theme.text, 0.7)
                    font.pixelSize: 12
                }
            }
            ToolTip {
                id: tip
                visible: part.containsMouse && !part.pressed
                delay: 600
                contentWidth: Math.min(tipText.implicitWidth, 400)
                contentItem: Text {
                    id: tipText
                    text: part.name + "\n" + strip.theme.time(part.start, 1) + " – " + strip.theme.time(part.end, 1)
                          + (part.notes ? "\n\n" + part.notes : "")
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    color: tip.palette.toolTipText
                }
            }
        }
    }
}
