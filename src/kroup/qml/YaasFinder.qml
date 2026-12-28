import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Tells what Yaas is when it is not found, and asks where it is.
ModalPopup {
    id: popup

    required property var splitter
    property bool forOpenSong: false // what to split once Yaas is found: the open song, or a file to choose
    property bool wrong: false // the chosen file is not a program
    signal locateRequested()

    objectName: "yaasFinder"
    width: Math.min(560, parent.width - 48)
    onOpened: wrong = false

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            text: qsTr("Yaas was not found")
            color: popup.theme.text
            font.pixelSize: 15
        }
        Text {
            Layout.fillWidth: true
            text: qsTr("Kroup uses Yaas, another free application, to separate the instruments of a song. "
                       + "Install it, or tell where it is. Everything else works without it.")
            wrapMode: Text.Wrap
            color: popup.theme.muted
            font.pixelSize: 13
        }
        Text {
            objectName: "wrongYaas"
            Layout.fillWidth: true
            visible: popup.wrong
            text: qsTr("This file is not a program.")
            wrapMode: Text.Wrap
            color: popup.theme.warning
            font.pixelSize: 13
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: 8

            FlatButton {
                implicitHeight: 32
                theme: popup.theme
                text: qsTr("Install Yaas…")
                tip: popup.splitter.website
                onClicked: Qt.openUrlExternally(popup.splitter.website)
            }
            FlatButton {
                objectName: "locateYaas"
                implicitHeight: 32
                theme: popup.theme
                text: qsTr("Locate…")
                onClicked: popup.locateRequested()
            }
            FlatButton {
                objectName: "closeYaasFinder"
                implicitHeight: 32
                theme: popup.theme
                text: qsTr("Cancel")
                onClicked: popup.close()
            }
        }
    }
}
