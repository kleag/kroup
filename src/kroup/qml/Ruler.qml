import QtQuick

// Time marks, spaced to stay readable at any width.
Item {
    id: ruler

    required property Theme theme
    required property real duration

    readonly property real step: {
        const wanted = duration * 70 / Math.max(width, 1)
        const steps = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600]
        return steps.find(s => s >= wanted) ?? Math.ceil(wanted / 600) * 600
    }

    implicitHeight: 28

    Repeater {
        model: ruler.duration > 0 ? Math.floor(ruler.duration / ruler.step) + 1 : 0

        Item {
            id: mark
            required property int index
            readonly property real seconds: index * ruler.step

            x: seconds / ruler.duration * ruler.width
            height: ruler.height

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
                text: ruler.theme.time(mark.seconds, 0)
                color: ruler.theme.muted
                font.pixelSize: 12
            }
        }
    }
}
