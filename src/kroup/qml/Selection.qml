import QtQuick

// The selected part of the song. Drag on the ruler to select, drag an edge
// anywhere to move it, click to seek. The transport is told when the drag ends.
Item {
    id: selection

    required property Theme theme
    required property var transport
    required property real rulerHeight
    readonly property real reach: 6 // how close to an edge to grab it, in pixels

    // While dragging: from the edge that stays to the one that moves, in pixels.
    property real anchor: 0
    property real moving: 0
    property bool dragging: false

    readonly property bool shown: dragging || transport.hasSelection
    readonly property real first: dragging ? Math.min(anchor, moving) : toX(transport.selectionStart)
    readonly property real last: dragging ? Math.max(anchor, moving) : toX(transport.selectionEnd)

    function toX(seconds) { return seconds / Math.max(transport.duration, 0.001) * width }
    function toSeconds(x) { return x / width * transport.duration }

    Rectangle { // on the ruler
        visible: selection.shown
        x: selection.first
        width: selection.last - selection.first
        height: selection.rulerHeight
        color: Qt.alpha(selection.theme.accent, selection.transport.looping ? 0.45 : 0.2)
    }
    Rectangle { // over the tracks
        visible: selection.shown
        x: selection.first
        y: selection.rulerHeight
        width: selection.last - selection.first
        height: selection.height - y
        color: Qt.alpha(selection.theme.text, 0.1)
    }

    // Follows a drag, from the edge or the point that stays.
    function dragTo(x) {
        moving = Math.min(Math.max(x, 0), width)
        dragging = true
    }
    function endDrag() {
        transport.select(toSeconds(anchor), toSeconds(moving))
        dragging = false
    }

    MouseArea {
        id: area
        objectName: "rulerArea"

        property real pressedAt: 0

        width: parent.width
        height: selection.rulerHeight
        enabled: selection.transport.duration > 0
        preventStealing: true

        onPressed: mouse => {
            pressedAt = mouse.x
            selection.anchor = mouse.x
        }
        onPositionChanged: mouse => {
            if (selection.dragging || Math.abs(mouse.x - pressedAt) >= Application.styleHints.startDragDistance)
                selection.dragTo(mouse.x)
        }
        onReleased: mouse => {
            if (selection.dragging)
                selection.endDrag()
            else
                selection.transport.seek(selection.toSeconds(mouse.x))
        }
        onCanceled: selection.dragging = false
    }

    // An edge, to grab anywhere along its height.
    component Edge: MouseArea {
        id: edge

        required property real edgeX
        required property real opposite
        property real pressedAt: 0
        property real offset: 0 // from the mouse to the edge

        // Both edges of a narrow selection stay within reach: they share its inside.
        readonly property real inside: Math.min(selection.reach, Math.abs(opposite - edgeX) / 2)
        readonly property bool isFirst: edgeX < opposite

        x: edgeX - (isFirst ? selection.reach : inside)
        width: selection.reach + inside
        height: selection.height
        visible: selection.shown
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.SizeHorCursor

        // The edge moves under the mouse: measure from what does not.
        function songX(mouse) { return mapToItem(selection, mouse.x, 0).x }

        onPressed: mouse => {
            pressedAt = songX(mouse)
            offset = edgeX - pressedAt
            selection.anchor = opposite
        }
        onPositionChanged: mouse => {
            if (pressed && (selection.dragging || Math.abs(songX(mouse) - pressedAt) >= 2))
                selection.dragTo(songX(mouse) + offset)
        }
        onReleased: mouse => {
            if (selection.dragging)
                selection.endDrag()
            else
                selection.transport.seek(selection.toSeconds(songX(mouse)))
        }
        onCanceled: selection.dragging = false

        Rectangle {
            readonly property bool wide: edge.containsMouse || edge.pressed
            x: edge.edgeX - edge.x - width / 2
            width: wide ? 4 : 2
            height: parent.height
            color: wide ? selection.theme.accent : selection.theme.text
        }
    }

    Edge {
        objectName: "firstEdge"
        edgeX: selection.first
        opposite: selection.last
    }
    Edge {
        objectName: "lastEdge"
        edgeX: selection.last
        opposite: selection.first
    }
}
