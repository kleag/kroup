import QtQuick

// Time marks, spaced to stay readable at any width and zoom. The numbers of the
// bars go below them: see beat_grid.py.
Item {
    id: ruler

    required property Theme theme
    required property TimeView view

    readonly property real step: {
        const wanted = view.span * 70 / Math.max(width, 1)
        const steps = [0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600]
        return steps.find(s => s >= wanted) ?? Math.ceil(wanted / 600) * 600
    }
    readonly property int first: Math.floor(view.start / step)

    readonly property int barsHeight: 16
    readonly property int timesHeight: 28

    implicitHeight: timesHeight + barsHeight
    clip: true

    Repeater {
        // Does not depend on the start: scrolling only moves the marks.
        model: ruler.view.duration > 0 ? Math.floor(ruler.view.span / ruler.step) + 2 : 0

        Item {
            id: mark
            required property int index
            readonly property real seconds: (ruler.first + index) * ruler.step

            objectName: "mark" + index
            x: ruler.view.xAt(seconds)
            height: ruler.timesHeight
            visible: seconds <= ruler.view.duration

            Rectangle {
                width: 1
                height: 8
                anchors.bottom: parent.bottom
                color: ruler.theme.muted
            }
            Text {
                x: 4
                y: 5
                visible: mark.x + width + 4 < ruler.width
                text: ruler.theme.time(mark.seconds, ruler.step < 1 ? 1 : 0)
                color: ruler.theme.muted
                font.pixelSize: 12
            }
        }
    }
}
