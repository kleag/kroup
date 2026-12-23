import QtQuick
import QtQuick.Controls.Basic

// A small on/off button, such as mute and solo. The model holds its state.
AbstractButton {
    id: button

    required property Theme theme
    required property bool on
    required property color onColor
    required property string tip

    focusPolicy: Qt.NoFocus
    implicitWidth: 26
    implicitHeight: 24
    Accessible.role: Accessible.CheckBox
    Accessible.name: tip
    Accessible.checked: on

    ToolTip.text: tip
    ToolTip.visible: hovered
    ToolTip.delay: 600

    background: Rectangle {
        radius: 3
        color: button.on ? button.onColor
             : button.hovered ? button.theme.line : button.theme.lane
        border.color: button.on ? button.onColor : button.theme.line
    }
    contentItem: Text {
        text: button.text
        textFormat: Text.PlainText
        elide: Text.ElideRight
        color: button.on ? button.theme.window : button.theme.text
        font.pixelSize: 13
        font.bold: button.on
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
