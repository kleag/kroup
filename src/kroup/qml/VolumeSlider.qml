import QtQuick

// Volume up to +6 dB. The cubic law gives the useful levels most of the travel.
MagnetSlider {
    id: slider

    required property real gain
    signal gainRequested(real gain)

    readonly property real unity: Math.cbrt(1 / 2) // 0 dB

    target: Math.cbrt(gain / 2)
    marks: [unity]
    onTargetRequested: target => gainRequested(target === unity ? 1 : 2 * Math.pow(target, 3))
    Accessible.name: qsTr("Volume")
}
