import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The name, color and notes of a part, new or not.
ModalPopup {
    id: editor

    required property var parts
    property int row: -1 // -1 for a new part
    property real start: 0
    property real end: 0
    property string color: ""

    objectName: "partEditor"
    width: Math.min(480, parent.width - 48)
    closePolicy: Popup.CloseOnEscape // a stray click must not lose the notes

    function create(from, to) {
        row = -1
        start = from
        end = to
        show("", theme.regions[parts.rowCount() % theme.regions.length], "")
    }
    function edit(index, name, itsColor, notes) {
        row = index
        show(name, itsColor, notes)
    }
    function show(name, itsColor, notes) {
        nameField.text = name
        color = itsColor
        notesArea.text = notes
        open()
        nameField.forceActiveFocus()
        nameField.selectAll()
    }
    function accept() {
        const name = nameField.text.trim()
        if (!name)
            return
        if (row < 0)
            parts.add(name, color, notesArea.text, start, end)
        else
            parts.edit(row, name, color, notesArea.text)
        close()
    }

    contentItem: ColumnLayout {
        spacing: 12

        TextField {
            id: nameField
            objectName: "partName"
            Layout.fillWidth: true
            placeholderText: qsTr("Name: intro, verse, solo…")
            placeholderTextColor: editor.theme.muted
            color: editor.theme.text
            selectionColor: editor.theme.accent
            selectedTextColor: editor.theme.window
            font.pixelSize: 15
            maximumLength: 100
            background: Rectangle {
                radius: 3
                color: editor.theme.lane
                border.color: nameField.activeFocus ? editor.theme.accent : editor.theme.line
            }
            Keys.onReturnPressed: editor.accept()
            Keys.onEnterPressed: editor.accept()
        }
        Row {
            spacing: 8

            Repeater {
                model: editor.theme.regions

                Rectangle {
                    id: swatch
                    required property int index
                    required property string modelData
                    readonly property bool chosen: modelData === editor.color

                    objectName: "swatch" + index
                    width: 28
                    height: 28
                    radius: 3
                    color: modelData
                    border.color: chosen ? editor.theme.text : "transparent"
                    border.width: 2
                    TapHandler { onTapped: editor.color = swatch.modelData }
                }
            }
        }
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: 140

            TextArea {
                id: notesArea
                objectName: "partNotes"
                placeholderText: qsTr("Notes")
                placeholderTextColor: editor.theme.muted
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                color: editor.theme.text
                selectionColor: editor.theme.accent
                selectedTextColor: editor.theme.window
                font.pixelSize: 14
                background: Rectangle {
                    radius: 3
                    color: editor.theme.lane
                    border.color: notesArea.activeFocus ? editor.theme.accent : editor.theme.line
                }
                Keys.onPressed: event => {
                    if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                            && event.modifiers & Qt.ControlModifier) {
                        event.accepted = true
                        editor.accept()
                    }
                }
            }
        }
        RowLayout {
            spacing: 8

            FlatButton {
                objectName: "deletePart"
                implicitHeight: 32
                visible: editor.row >= 0
                theme: editor.theme
                text: qsTr("Delete")
                onClicked: {
                    editor.parts.remove(editor.row)
                    editor.close()
                }
            }
            Item { Layout.fillWidth: true }
            FlatButton {
                implicitHeight: 32
                theme: editor.theme
                text: qsTr("Cancel")
                onClicked: editor.close()
            }
            FlatButton {
                objectName: "acceptPart"
                implicitHeight: 32
                enabled: nameField.text.trim()
                on: true
                theme: editor.theme
                text: editor.row < 0 ? qsTr("Create") : qsTr("OK")
                onClicked: editor.accept()
            }
        }
    }
}
