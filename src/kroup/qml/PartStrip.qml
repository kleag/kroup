import QtQuick
import QtQuick.Controls.Basic

// The named parts of the song. Click one to select it, drag it to move it,
// drag its ends to change them, double-click it to edit it. What is dragged
// sticks to useful places.
// Between them, hollow, are the parts that Kroup suggests: click one to select it,
// drag it to move its start to another bar, name it or dismiss it.
Item {
    id: strip

    required property Theme theme
    required property var transport
    required property var parts
    required property var suggestions
    required property TimeView view
    required property Snap snap
    readonly property real shortest: 0.1 // seconds
    property bool held: false // true while the user drags a part
    signal editRequested(int row, string name, string color, string notes)
    signal nameRequested(real start, real end) // to make a part of a suggestion

    clip: true

    Rectangle {
        anchors.fill: parent
        color: strip.theme.window
    }
    Text {
        objectName: "partsHint"
        anchors.verticalCenter: parent.verticalCenter
        x: 8
        visible: repeater.count === 0 && suggested.count === 0 && strip.transport.duration > 0
        text: strip.transport.hasSelection ? qsTr("Press P to name the selected part")
                                           : qsTr("Drag on the ruler to select a part, then press P to name it")
        color: strip.theme.muted
        font.pixelSize: 12
    }

    Repeater {
        id: suggested
        model: strip.suggestions

        MouseArea {
            id: suggestion

            required property int index
            required property real start
            required property real end

            property bool dragging: false
            property real newStart: 0 // to show instead while dragging
            property real pressedAt: 0 // in pixels
            property real pressedSeconds: 0

            objectName: "suggestion" + index
            x: strip.view.xAt(dragging ? newStart : start)
            y: 2
            z: dragging ? 0.0005 : 0 // always below the parts
            width: Math.max(strip.view.xAt(end) - x, 6)
            height: strip.height - 4
            hoverEnabled: true
            preventStealing: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: dragging ? Qt.SizeHorCursor : Qt.ArrowCursor

            function stripX(mouse) { return mapToItem(strip, mouse.x, 0).x }
            function name() { strip.nameRequested(start, end) }

            onPressed: mouse => {
                pressedAt = stripX(mouse)
                pressedSeconds = strip.view.secondsAt(pressedAt)
                strip.held = true
            }
            onPositionChanged: mouse => {
                const x = stripX(mouse)
                if (pressedButtons & Qt.LeftButton
                        && (dragging || Math.abs(x - pressedAt) >= Application.styleHints.startDragDistance)) {
                    newStart = strip.suggestions.nearest(index, start + strip.view.secondsAt(x) - pressedSeconds)
                    dragging = true
                }
            }
            onReleased: mouse => {
                strip.held = false
                if (dragging) {
                    dragging = false
                    strip.suggestions.move(index, newStart) // may delete this item: do it last
                } else if (mouse.button === Qt.LeftButton) {
                    strip.transport.select(start, end)
                } else {
                    suggestionMenu.row = index
                    suggestionMenu.start = start
                    suggestionMenu.end = end
                    suggestionMenu.popup()
                }
            }
            onCanceled: {
                strip.held = false
                dragging = false
            }
            onDoubleClicked: mouse => { if (mouse.button === Qt.LeftButton) name() }
            Component.onDestruction: if (pressed) strip.held = false

            Rectangle {
                anchors.fill: parent
                radius: 3
                color: suggestion.containsMouse || suggestion.pressed ? strip.theme.selected : strip.theme.window
                border.color: strip.theme.muted
                border.width: 1
                opacity: 0.7
            }
            Text {
                x: Math.max(8, 8 - suggestion.x)
                anchors.verticalCenter: parent.verticalCenter
                width: Math.max(suggestion.width - x - (buttons.visible ? buttons.width : 0) - 4, 0)
                visible: width > 20
                text: qsTr("Part?")
                elide: Text.ElideRight
                color: strip.theme.muted
                font.pixelSize: 12
                font.italic: true
            }
            Row {
                id: buttons
                anchors.right: parent.right
                anchors.rightMargin: 2
                height: parent.height
                visible: suggestion.width >= 48

                component Mark: Text {
                    id: mark
                    property string tip
                    signal clicked()
                    width: 20
                    height: parent.height
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: area.containsMouse ? strip.theme.accent : strip.theme.muted
                    font.pixelSize: 13
                    MouseArea {
                        id: area
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: mark.clicked()
                    }
                    ToolTip.text: tip
                    ToolTip.visible: area.containsMouse
                    ToolTip.delay: 600
                }
                Mark {
                    objectName: "nameSuggestion" + suggestion.index
                    text: "✓"
                    tip: qsTr("Name this part")
                    onClicked: suggestion.name()
                }
                Mark {
                    objectName: "dismissSuggestion" + suggestion.index
                    text: "✕"
                    tip: qsTr("Dismiss this suggestion")
                    onClicked: strip.suggestions.dismiss(suggestion.index)
                }
            }
            ToolTip.text: qsTr("A part may start here, at %1. Drag to move its start, "
                               + "double-click to name it.").arg(strip.theme.time(start, 1))
            ToolTip.visible: containsMouse && !pressed
            ToolTip.delay: 600
        }
    }
    Menu {
        id: suggestionMenu
        property int row: -1
        property real start: 0
        property real end: 0

        objectName: "suggestionMenu"
        width: 260
        modal: true // blocks the shortcuts of the window
        dim: false
        background: Rectangle {
            radius: 4
            color: strip.theme.panel
            border.color: strip.theme.line
        }
        MenuEntry {
            objectName: "nameItem"
            theme: strip.theme
            text: qsTr("Name this part…")
            onTriggered: strip.nameRequested(suggestionMenu.start, suggestionMenu.end)
        }
        MenuEntry {
            objectName: "dismissItem"
            theme: strip.theme
            text: qsTr("Dismiss")
            onTriggered: strip.suggestions.dismiss(suggestionMenu.row)
        }
        MenuEntry {
            objectName: "dismissAllItem"
            theme: strip.theme
            text: qsTr("Dismiss all the suggestions")
            side: strip.theme.keys("Shift+P")
            onTriggered: strip.suggestions.setShown(false)
        }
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
