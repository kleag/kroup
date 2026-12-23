import QtQuick

// The selected part of the song. Drag on the ruler to select, drag an edge
// anywhere to move it, click to seek. Edges stick to useful places. The transport is told when the drag ends.
Item {
    id: selection

    required property Theme theme
    required property var transport
    required property TimeView view
    required property Snap snap
    required property real rulerHeight
    readonly property real reach: 6 // how close to an edge to grab it, in pixels

    // While dragging: from the edge that stays to the one that moves, in song
    // seconds because the view may move meanwhile.
    property real anchor: 0
    property real moving: 0
    property bool dragging: false

    readonly property bool held: area.pressed || firstEdge.pressed || lastEdge.pressed
    readonly property bool shown: dragging || transport.hasSelection
    readonly property real first: dragging ? view.xAt(Math.min(anchor, moving))
                                           : view.xAt(transport.selectionStart)
    readonly property real last: dragging ? view.xAt(Math.max(anchor, moving))
                                          : view.xAt(transport.selectionEnd)

    clip: true // the edges may be out of view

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
    function dragTo(x, modifiers) {
        moving = snap.at(view.secondsAt(x), modifiers)
        dragging = true
    }
    function endDrag() {
        transport.select(anchor, moving)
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
            selection.anchor = selection.snap.at(selection.view.secondsAt(mouse.x), mouse.modifiers)
        }
        onPositionChanged: mouse => {
            if (selection.dragging || Math.abs(mouse.x - pressedAt) >= Application.styleHints.startDragDistance)
                selection.dragTo(mouse.x, mouse.modifiers)
        }
        onReleased: mouse => {
            if (selection.dragging)
                selection.endDrag()
            else
                selection.transport.seek(selection.view.secondsAt(mouse.x))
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
            selection.anchor = isFirst ? selection.transport.selectionEnd
                                       : selection.transport.selectionStart
        }
        onPositionChanged: mouse => {
            if (pressed && (selection.dragging || Math.abs(songX(mouse) - pressedAt) >= 2))
                selection.dragTo(songX(mouse) + offset, mouse.modifiers)
        }
        onReleased: mouse => {
            if (selection.dragging)
                selection.endDrag()
            else
                selection.transport.seek(selection.view.secondsAt(songX(mouse)))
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
        id: firstEdge
        objectName: "firstEdge"
        edgeX: selection.first
        opposite: selection.last
    }
    Edge {
        id: lastEdge
        objectName: "lastEdge"
        edgeX: selection.last
        opposite: selection.first
    }
}
