import QtQuick
import QtQuick.Controls.Basic

// Leaves out what is not worth playing, such as a long silence before the
// song. The files are not changed.
Menu {
    id: menu

    required property Theme theme
    required property var session
    signal startRequested()
    signal cutRequested()
    signal restoreRequested()

    objectName: "cutMenu"
    width: 300
    modal: true // blocks the shortcuts of the window
    dim: false

    background: Rectangle {
        radius: 4
        color: menu.theme.panel
        border.color: menu.theme.line
    }

    MenuEntry {
        objectName: "startItem"
        theme: menu.theme
        text: qsTr("Start the song at the playhead")
        side: menu.theme.keys("Ctrl+Home")
        enabled: menu.session.transport.position > 0
        onTriggered: menu.startRequested()
    }
    MenuEntry {
        objectName: "cutItem"
        theme: menu.theme
        text: qsTr("Cut the selection")
        side: menu.theme.mac ? menu.theme.keys("Delete") : qsTr("Delete")
        enabled: menu.session.transport.hasSelection
        onTriggered: menu.cutRequested()
    }
    MenuEntry {
        objectName: "restoreItem"
        theme: menu.theme
        text: qsTr("Restore all that was cut")
        side: enabled ? menu.theme.time(menu.session.cutDuration, 1) : ""
        enabled: menu.session.cutDuration > 0
        onTriggered: menu.restoreRequested()
    }
}
