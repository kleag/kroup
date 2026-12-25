import QtQuick
import QtQuick.Controls.Basic

// An entry of a menu, with its shortcut or another note at its right.
MenuItem {
    id: entry

    required property Theme theme
    property string side: ""

    implicitHeight: 36
    opacity: enabled ? 1 : 0.4
    contentItem: Item {
        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width - (note.visible ? note.width + 12 : 0)
            text: entry.text
            textFormat: Text.PlainText
            elide: Text.ElideMiddle
            color: entry.theme.text
            font.pixelSize: 14
        }
        Text {
            id: note
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            visible: text
            text: entry.side
            color: entry.theme.muted
            font.pixelSize: 12
        }
    }
    background: Rectangle { color: entry.highlighted ? entry.theme.selected : "transparent" }
}
