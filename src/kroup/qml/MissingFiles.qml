import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts

// Asks where the missing files of a project are.
ModalPopup {
    id: popup

    required property var session
    readonly property var missing: session.missing

    objectName: "missingFiles"
    width: Math.min(720, parent.width - 48)
    closePolicy: Popup.CloseOnEscape // a stray click must not lose what was located
    height: Math.min(130 + list.count * 48, parent.height - 48)

    onMissingChanged: {
        if (missing.length > 0)
            open()
        else
            close()
    }
    onClosed: if (missing.length > 0) session.cancelOpening()

    FileDialog {
        id: dialog
        property string path: ""
        title: qsTr("Where is %1?").arg(path.split(/[\\/]/).pop())
        nameFilters: [qsTr("Audio files") + " (*.wav *.flac *.ogg *.mp3 *.aif *.aiff *.WAV *.FLAC *.OGG *.MP3)",
                      qsTr("All files") + " (*)"]
        onAccepted: popup.session.locate(path, selectedFile)
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: qsTr("Some files of this project cannot be found")
            elide: Text.ElideRight
            color: popup.theme.text
            font.pixelSize: 15
        }
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: popup.missing
            ScrollBar.vertical: ScrollBar {}

            delegate: RowLayout {
                id: file
                required property string modelData
                width: ListView.view.width
                height: 48
                spacing: 12

                Text {
                    Layout.fillWidth: true
                    text: file.modelData
                    textFormat: Text.PlainText
                    elide: Text.ElideLeft // the file name matters more than its folder
                    color: popup.theme.muted
                    font.pixelSize: 13
                }
                FlatButton {
                    Layout.rightMargin: 12
                    implicitHeight: 32
                    theme: popup.theme
                    text: qsTr("Locate…")
                    onClicked: {
                        dialog.path = file.modelData
                        dialog.open()
                    }
                }
            }
        }
        RowLayout {
            spacing: 8

            FlatButton {
                objectName: "skipMissing"
                implicitHeight: 32
                theme: popup.theme
                enabled: popup.session.canSkipMissing
                text: qsTr("Open without them")
                onClicked: popup.session.skipMissing()
            }
            Item { Layout.fillWidth: true }
            FlatButton {
                objectName: "cancelOpening"
                implicitHeight: 32
                theme: popup.theme
                text: qsTr("Cancel")
                onClicked: popup.close()
            }
        }
    }
}
