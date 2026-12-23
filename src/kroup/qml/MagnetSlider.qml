import QtQuick
import QtQuick.Controls.Basic

// A slider whose handle is attracted by marks. It shows `target` and asks for
// changes with targetRequested(), so that the model keeps the real value.
Slider {
    id: slider

    required property Theme theme
    required property real target
    property list<real> marks: []
    property real reach: 5 // attraction distance, in pixels
    signal targetRequested(real target)

    readonly property real travel: width - handle.width

    function attract(value) {
        const distance = mark => Math.abs(mark - value) / (to - from) * travel
        return marks.find(mark => distance(mark) <= reach) ?? value
    }

    focusPolicy: Qt.NoFocus
    implicitHeight: 24
    padding: 0
    value: target
    onMoved: {
        targetRequested(attract(value))
        // Put the handle where the model says, even if that did not change.
        value = Qt.binding(() => target)
    }

    background: Rectangle {
        y: (slider.height - height) / 2
        width: slider.width
        height: 4
        radius: 2
        color: slider.theme.line

        Rectangle {
            width: slider.handle.x + slider.handle.width / 2
            height: parent.height
            radius: 2
            color: slider.theme.muted
        }
        Repeater {
            model: slider.marks

            Rectangle {
                required property real modelData
                x: slider.handle.width / 2 + slider.travel
                   * (modelData - slider.from) / (slider.to - slider.from)
                y: 7
                width: 1
                height: 4
                color: slider.theme.muted
            }
        }
    }
    handle: Rectangle {
        x: slider.visualPosition * (slider.width - width)
        y: (slider.height - height) / 2
        width: 10
        height: 16
        radius: 3
        color: slider.pressed || slider.hovered ? "white" : slider.theme.text
    }
}
