import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The preferences of the user. They apply at once, to all songs.
ModalPopup {
    id: popup

    required property var settings

    objectName: "settingsView"
    width: Math.min(560, parent.width - 48)

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            text: qsTr("Settings")
            color: popup.theme.muted
            font.pixelSize: 14
        }
        Text {
            Layout.fillWidth: true
            text: qsTr("When pausing (Space)")
            color: popup.theme.text
            font.pixelSize: 15
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Repeater {
                model: [{ back: false, name: "stayOnPause", text: qsTr("Stay there") },
                        { back: true, name: "returnOnPause", text: qsTr("Go back to the start of the part") }]

                FlatButton {
                    required property var modelData
                    objectName: modelData.name
                    Layout.fillWidth: true
                    implicitHeight: 32
                    theme: popup.theme
                    text: modelData.text
                    on: popup.settings.returnOnPause === modelData.back
                    onClicked: popup.settings.setReturnOnPause(modelData.back)
                }
            }
        }
        Text {
            Layout.fillWidth: true
            text: qsTr("Outside of any named part, this goes back to the start of the song.")
            wrapMode: Text.Wrap
            color: popup.theme.muted
            font.pixelSize: 13
        }
        FlatButton {
            objectName: "closeSettings"
            Layout.alignment: Qt.AlignRight
            implicitHeight: 32
            theme: popup.theme
            text: qsTr("Close")
            onClicked: popup.close()
        }
    }
}
