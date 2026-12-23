import QtQuick
import QtQuick.Controls.Basic

// A window in the window. Being modal, it also blocks the shortcuts.
Popup {
    id: popup

    required property Theme theme

    parent: Overlay.overlay
    anchors.centerIn: parent
    padding: 16
    modal: true
    focus: true

    background: Rectangle {
        radius: 4
        color: popup.theme.panel
        border.color: popup.theme.line
    }
}
