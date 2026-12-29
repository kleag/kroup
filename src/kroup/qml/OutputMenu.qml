import QtQuick
import QtQuick.Controls.Basic

// Where to play the sound.
Menu {
    id: menu

    required property Theme theme
    required property var soundOutput

    objectName: "outputMenu"

    background: Rectangle {
        color: menu.theme.panel
        border.color: menu.theme.line
    }

    MenuEntry {
        objectName: "automaticOutput"
        theme: menu.theme
        text: qsTr("Automatic")
        side: menu.soundOutput.chosen ? "" : "✓"
        onTriggered: menu.soundOutput.choose("")
    }
    Instantiator { // always the same entries: removing one from a menu is not clean
        model: 16
        delegate: MenuEntry {
            required property int index
            readonly property var output: menu.soundOutput.outputs[index]
            objectName: "outputItem" + index
            theme: menu.theme
            text: output?.name ?? ""
            side: output && !output.connected ? qsTr("not connected")
                : output?.key === menu.soundOutput.chosen ? "✓" : ""
            visible: output !== undefined
            height: visible ? implicitHeight : 0
            enabled: visible
            onTriggered: menu.soundOutput.choose(output.key)
        }
        onObjectAdded: (index, object) => menu.insertItem(1 + index, object)
    }
}
