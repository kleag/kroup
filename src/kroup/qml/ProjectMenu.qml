import QtQuick
import QtQuick.Controls.Basic

// Saves the project, suggests parts, splits a song, opens the library, the settings and the discussions, and lists the songs used last.
Menu {
    id: menu

    required property Theme theme
    required property var session
    readonly property bool hasSong: session.transport.duration > 0
    signal saveRequested()
    signal saveAsRequested()
    signal suggestionsRequested()
    signal splitSongRequested()
    signal splitRequested()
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

    component Entry: MenuEntry { theme: menu.theme }

    Entry {
        objectName: "saveItem"
        text: qsTr("Save project")
        side: menu.theme.keys("Ctrl+S")
        enabled: menu.hasSong
        onTriggered: menu.saveRequested()
    }
    Entry {
        text: qsTr("Save project as…")
        side: menu.theme.keys("Ctrl+Shift+S")
        enabled: menu.hasSong
        onTriggered: menu.saveAsRequested()
    }
    Entry {
        objectName: "suggestionsItem"
        text: menu.session.suggestions.shown ? qsTr("Hide the suggested parts") : qsTr("Suggest parts")
        side: menu.theme.keys("Shift+P")
        enabled: menu.hasSong
        onTriggered: menu.suggestionsRequested()
    }
    Entry {
        objectName: "splitSongItem"
        text: qsTr("Split this song into tracks")
        visible: menu.session.canSplit
        height: visible ? implicitHeight : 0
        enabled: visible && !menu.session.loading && menu.session.splitter.state !== "running"
        onTriggered: menu.splitSongRequested()
    }
    Entry {
        objectName: "splitItem"
        text: menu.session.canSplit ? qsTr("Split another song into tracks…") : qsTr("Split a song into tracks…")
        enabled: menu.session.splitter.state !== "running"
        onTriggered: menu.splitRequested()
    }
    Entry {
        objectName: "libraryItem"
        text: qsTr("Library…")
        side: menu.theme.keys("Ctrl+L")
        enabled: !menu.session.loading
        onTriggered: menu.libraryRequested()
    }
    Entry {
        objectName: "settingsItem"
        text: qsTr("Settings…")
        side: menu.theme.keys("Ctrl+,")
        onTriggered: menu.settingsRequested()
    }
    Entry {
        objectName: "feedbackItem"
        text: qsTr("Give feedback…")
        onTriggered: Qt.openUrlExternally("https://github.com/kleag/kroup/discussions")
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
        onObjectAdded: (index, object) => menu.insertItem(10 + index, object)
    }
}
