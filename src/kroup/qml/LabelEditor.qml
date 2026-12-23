import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The label of a song: a new one, or one that other songs have.
ModalPopup {
    id: editor

    required property var labels
    property string path: ""
    property string name: ""
    signal accepted(string path, string label)

    objectName: "labelEditor"
    width: Math.min(420, parent.width - 48)

    function edit(song) {
        path = song.path
        name = song.name
        field.text = song.label
        open()
        field.forceActiveFocus()
        field.selectAll()
    }
    function accept(label) {
        close()
        accepted(path, label)
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: qsTr("Label of “%1”").arg(editor.name)
            textFormat: Text.PlainText
            elide: Text.ElideMiddle
            color: editor.theme.text
            font.pixelSize: 15
        }
        TextField {
            id: field
            objectName: "labelField"
            Layout.fillWidth: true
            placeholderText: qsTr("Rock, to learn… or nothing")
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
            Keys.onReturnPressed: editor.accept(text)
            Keys.onEnterPressed: editor.accept(text)
        }
        ScrollView {
            id: known
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(flow.implicitHeight, 96)
            visible: editor.labels.length > 0
            contentWidth: availableWidth
            clip: true

            Flow {
                id: flow
                width: known.availableWidth
                spacing: 6

                Repeater {
                    model: editor.labels

                    FlatButton {
                        required property int index
                        required property string modelData
                        objectName: "knownLabel" + index
                        implicitHeight: 28
                        theme: editor.theme
                        text: modelData
                        onClicked: editor.accept(modelData)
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
                onClicked: editor.accept(field.text)
            }
        }
    }
}
