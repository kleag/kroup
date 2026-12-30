import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The labels of a song: new ones, and those that other songs have, to switch on or off.
ModalPopup {
    id: editor

    required property var labels
    property string path: ""
    property string name: ""
    property var chosen: [] // the labels of the song, once accepted
    property var offered: [] // these and all the others
    signal accepted(string path, var labels)

    objectName: "labelEditor"
    width: Math.min(420, parent.width - 48)

    function edit(song) {
        path = song.path
        name = song.name
        chosen = Array.from(song.labels)
        offered = Array.from(labels)
        field.clear()
        open()
        field.forceActiveFocus()
    }
    function toggle(label) {
        chosen = chosen.includes(label) ? chosen.filter(other => other !== label) : [...chosen, label]
    }
    // Choose what is typed. The library then prefers the spelling of the other songs.
    function add() {
        const typed = field.text.trim().replace(/\s+/g, " ")
        field.clear()
        if (!typed)
            return
        const same = label => label.toLowerCase() === typed.toLowerCase()
        offered = offered.some(same) ? offered.map(label => same(label) ? typed : label) : [...offered, typed]
        chosen = [...chosen.filter(label => !same(label)), typed]
    }
    function accept() {
        add()
        close()
        accepted(path, chosen)
    }
    function confirm() {
        if (field.text.trim())
            add()
        else
            accept()
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: qsTr("Labels of “%1”").arg(editor.name)
            textFormat: Text.PlainText
            elide: Text.ElideMiddle
            color: editor.theme.text
            font.pixelSize: 15
        }
        TextField {
            id: field
            objectName: "labelField"
            Layout.fillWidth: true
            placeholderText: qsTr("New label, then Enter")
            placeholderTextColor: editor.theme.muted
            color: editor.theme.text
            selectionColor: editor.theme.accent
            selectedTextColor: editor.theme.window
            font.pixelSize: 15
            maximumLength: 50
            background: Rectangle {
                radius: 3
                color: editor.theme.lane
                border.color: field.activeFocus ? editor.theme.accent : editor.theme.line
            }
            Keys.onReturnPressed: editor.confirm()
            Keys.onEnterPressed: editor.confirm()
        }
        ScrollView {
            id: known
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(flow.implicitHeight, 164)
            visible: editor.offered.length > 0
            contentWidth: availableWidth
            clip: true

            Flow {
                id: flow
                width: known.availableWidth
                spacing: 6

                Repeater {
                    model: editor.offered

                    LetterButton {
                        required property int index
                        required property string modelData
                        objectName: "offeredLabel" + index
                        implicitWidth: Math.min(implicitContentWidth + 24, flow.width)
                        implicitHeight: 28
                        theme: editor.theme
                        text: modelData
                        tip: on ? qsTr("Remove the label: %1").arg(modelData)
                                : qsTr("Add the label: %1").arg(modelData)
                        on: editor.chosen.includes(modelData)
                        onColor: editor.theme.accent
                        onClicked: editor.toggle(modelData)
                    }
                }
            }
        }
        RowLayout {
            spacing: 8

            Item { Layout.fillWidth: true }
            FlatButton {
                implicitHeight: 32
                theme: editor.theme
                text: qsTr("Cancel")
                onClicked: editor.close()
            }
            FlatButton {
                objectName: "acceptLabel"
                implicitHeight: 32
                on: true
                theme: editor.theme
                text: qsTr("OK")
                onClicked: editor.accept()
            }
        }
    }
}
