import QtQuick
import QtQuick.Controls.Basic

// A flat button showing either text or a transport symbol.
AbstractButton {
    id: button

    required property Theme theme
    property string symbol: "" // "play", "pause" or "stop"
    property string tip: text

    // Keyboard shortcuts drive the window: Space must never press a button.
    focusPolicy: Qt.NoFocus
    implicitHeight: 40
    implicitWidth: symbol ? 48 : label.implicitWidth + 32
    opacity: enabled ? 1 : 0.4
    Accessible.name: tip

    ToolTip.text: tip
    ToolTip.visible: hovered && tip !== text
    ToolTip.delay: 600

    background: Rectangle {
        radius: 4
        color: button.down ? Qt.darker(button.theme.line, 1.2)
             : button.hovered ? button.theme.line : button.theme.lane
        border.color: button.theme.line
    }

    contentItem: Item {
        Text {
            id: label
            anchors.centerIn: parent
            visible: !button.symbol
            text: button.text
            color: button.theme.text
            font.pixelSize: 14
        }
        Canvas {
            id: icon
            anchors.centerIn: parent
            width: 16
            height: 16
            visible: button.symbol
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                ctx.fillStyle = button.symbol === "stop" ? button.theme.text : button.theme.accent
                if (button.symbol === "play") {
                    ctx.moveTo(2, 0)
                    ctx.lineTo(16, 8)
                    ctx.lineTo(2, 16)
                    ctx.fill()
                } else if (button.symbol === "pause") {
                    ctx.fillRect(1, 0, 5, 16)
                    ctx.fillRect(10, 0, 5, 16)
                } else {
                    ctx.fillRect(1, 1, 14, 14)
                }
            }
            Connections {
                target: button
                function onSymbolChanged() { icon.requestPaint() }
            }
        }
    }
}
