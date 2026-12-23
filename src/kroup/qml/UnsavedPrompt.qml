import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Asks what to do with the changes before they are lost.
ModalPopup {
    id: prompt

    required property var session
    signal saveRequested()

    objectName: "unsavedPrompt"
    width: Math.min(480, parent.width - 48)
    closePolicy: Popup.NoAutoClose // it needs an answer

    Connections {
        target: prompt.session
        function onConfirmingChanged() {
            if (prompt.session.confirming)
                prompt.open()
            else
                prompt.close()
        }
    }

    contentItem: ColumnLayout {
        focus: true
        spacing: 16
        Keys.onEscapePressed: prompt.session.cancelPending()
        Keys.onReturnPressed: prompt.saveRequested()
        Keys.onEnterPressed: prompt.saveRequested()

        Text {
            Layout.fillWidth: true
            text: prompt.session.title ? qsTr("Save the changes to “%1”?").arg(prompt.session.title)
                                       : qsTr("Save the parts of this song?")
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            color: prompt.theme.text
            font.pixelSize: 15
        }
        RowLayout {
            spacing: 8

            FlatButton {
                objectName: "discardChanges"
                implicitHeight: 32
                theme: prompt.theme
                text: qsTr("Do not save")
                onClicked: prompt.session.discardChanges()
            }
            Item { Layout.fillWidth: true }
            FlatButton {
                objectName: "cancelPending"
                implicitHeight: 32
                theme: prompt.theme
                text: qsTr("Cancel")
                onClicked: prompt.session.cancelPending()
            }
            FlatButton {
                objectName: "saveChanges"
                implicitHeight: 32
                on: true
                theme: prompt.theme
                text: prompt.session.hasProject ? qsTr("Save") : qsTr("Save…")
                onClicked: prompt.saveRequested()
            }
        }
    }
}
