import QtQuick
import QtQuick.Controls.Basic

// Volume up to +6 dB. The cubic law gives the useful levels most of the travel.
Slider {
    id: slider

    required property Theme theme
    required property real gain
    signal gainRequested(real gain)

    readonly property real unity: Math.cbrt(1 / 2)

    focusPolicy: Qt.NoFocus
    implicitHeight: 24
    padding: 0
    value: Math.cbrt(gain / 2)
    onMoved: {
        const snapped = Math.abs(value - unity) < 0.015 ? unity : value
        gainRequested(snapped === unity ? 1 : 2 * Math.pow(snapped, 3))
    }
    Accessible.name: qsTr("Volume")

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
        Rectangle { // 0 dB
            x: slider.handle.width / 2 + slider.unity * (slider.width - slider.handle.width)
            y: 7
            width: 1
            height: 4
            color: slider.theme.muted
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
