import QtQuick
import QtQuick.Controls.Basic

// A flat button showing either text or a transport symbol.
AbstractButton {
    id: button

    required property Theme theme
    property string symbol: "" // "play", "pause", "stop", "loop", "once", "clear" or "metronome"
    property bool on: false // for a button that switches something
    property string tip: text
    property color textColor: theme.text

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
        border.color: button.on ? button.theme.accent : button.theme.line
    }

    contentItem: Item {
        Text {
            id: label
            anchors.centerIn: parent
            width: Math.min(implicitWidth, button.width - 12)
            elide: Text.ElideMiddle
            visible: !button.symbol
            text: button.text
            textFormat: Text.PlainText
            color: button.textColor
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
                const colored = button.on || ["play", "pause"].includes(button.symbol)
                ctx.fillStyle = colored ? button.theme.accent : button.theme.text
                ctx.strokeStyle = ctx.fillStyle
                ctx.lineWidth = 2
                if (button.symbol === "play") {
                    ctx.moveTo(2, 0)
                    ctx.lineTo(16, 8)
                    ctx.lineTo(2, 16)
                    ctx.fill()
                } else if (button.symbol === "pause") {
                    ctx.fillRect(1, 0, 5, 16)
                    ctx.fillRect(10, 0, 5, 16)
                } else if (button.symbol === "loop") { // a circle ending with an arrow
                    ctx.arc(8, 9, 6, -0.2 * Math.PI, 1.5 * Math.PI)
                    ctx.stroke()
                    ctx.beginPath()
                    ctx.moveTo(8, 0)
                    ctx.lineTo(13, 3)
                    ctx.lineTo(8, 6)
                    ctx.fill()
                } else if (button.symbol === "once") { // play between two edges
                    ctx.fillRect(0, 0, 2, 16)
                    ctx.fillRect(14, 0, 2, 16)
                    ctx.moveTo(4, 3)
                    ctx.lineTo(12, 8)
                    ctx.lineTo(4, 13)
                    ctx.fill()
                } else if (button.symbol === "clear") {
                    ctx.moveTo(3, 3)
                    ctx.lineTo(13, 13)
                    ctx.moveTo(13, 3)
                    ctx.lineTo(3, 13)
                    ctx.stroke()
                } else if (button.symbol === "metronome") {
                    ctx.moveTo(5, 1)
                    ctx.lineTo(11, 1)
                    ctx.lineTo(14, 15)
                    ctx.lineTo(2, 15)
                    ctx.closePath()
                    ctx.moveTo(8, 11)
                    ctx.lineTo(14, 3)
                    ctx.stroke()
                } else {
                    ctx.fillRect(1, 1, 14, 14)
                }
            }
            Connections {
                target: button
                function onSymbolChanged() { icon.requestPaint() }
                function onOnChanged() { icon.requestPaint() }
            }
        }
    }
}
