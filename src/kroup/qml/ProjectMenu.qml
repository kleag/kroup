import QtQuick
import QtQuick.Controls.Basic

// Saves the project, opens the library and the settings, and lists the songs used last.
Menu {
    id: menu

    required property Theme theme
    required property var session
    readonly property bool hasSong: session.transport.duration > 0
    signal saveRequested()
    signal saveAsRequested()
    signal libraryRequested()
    signal settingsRequested()

    objectName: "projectMenu"
    width: 320
    modal: true // blocks the shortcuts of the window
    dim: false

    background: Rectangle {
        radius: 4
        color: menu.theme.panel
        border.color: menu.theme.line
    }

    component Entry: MenuItem {
        id: entry
        property string side: ""

        implicitHeight: 36
        opacity: enabled ? 1 : 0.4
        contentItem: Item {
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - (shortcut.visible ? shortcut.width + 12 : 0)
                text: entry.text
                textFormat: Text.PlainText
                elide: Text.ElideMiddle
                color: menu.theme.text
                font.pixelSize: 14
            }
            Text {
                id: shortcut
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: text
                text: entry.side
                color: menu.theme.muted
                font.pixelSize: 12
            }
        }
        background: Rectangle { color: entry.highlighted ? menu.theme.selected : "transparent" }
    }

    Entry {
        objectName: "saveItem"
        text: qsTr("Save project")
        side: "Ctrl+S"
        enabled: menu.hasSong
        onTriggered: menu.saveRequested()
    }
    Entry {
        text: qsTr("Save project as…")
        side: "Ctrl+Shift+S"
        enabled: menu.hasSong
        onTriggered: menu.saveAsRequested()
    }
    Entry {
        objectName: "libraryItem"
        text: qsTr("Library…")
        side: "Ctrl+L"
        enabled: !menu.session.loading
        onTriggered: menu.libraryRequested()
    }
    Entry {
        objectName: "settingsItem"
        text: qsTr("Settings…")
        side: "Ctrl+,"
        onTriggered: menu.settingsRequested()
    }
    MenuSeparator {
        contentItem: Rectangle {
            implicitHeight: 1
            color: menu.theme.line
        }
    }
    Entry {
        text: menu.session.recents.length ? qsTr("Recent projects") : qsTr("No recent project")
        enabled: false
    }
    Instantiator { // always the same entries: removing one from a menu is not clean
        model: 8 // as many as the session gives
        delegate: Entry {
            required property int index
            readonly property var project: menu.session.recents[index]
            objectName: "recentItem" + index
            text: project?.name ?? ""
            visible: project !== undefined
            height: visible ? implicitHeight : 0
            enabled: visible && !menu.session.loading
            onTriggered: menu.session.openKnown(project.path)
            ToolTip.text: project?.path ?? ""
            ToolTip.visible: hovered
            ToolTip.delay: 600
        }
        onObjectAdded: (index, object) => menu.insertItem(6 + index, object)
    }
}
