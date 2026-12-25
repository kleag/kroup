import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The preferences of the user. They apply at once, to all songs.
ModalPopup {
    id: popup

    required property var settings

    objectName: "settingsView"
    width: Math.min(560, parent.width - 48)

    component Title: Text {
        Layout.fillWidth: true
        color: popup.theme.text
        font.pixelSize: 15
    }
    component Choice: FlatButton {
        Layout.fillWidth: true
        Layout.preferredWidth: 1 // all the same
        implicitHeight: 32
        theme: popup.theme
    }
    component Note: Text {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: popup.theme.muted
        font.pixelSize: 13
    }

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            text: qsTr("Settings")
            color: popup.theme.muted
            font.pixelSize: 14
        }
        Title { text: qsTr("When pausing (Space)") }
        RowLayout {
            spacing: 8

            Choice {
                objectName: "stayOnPause"
                text: qsTr("Stay there")
                on: !popup.settings.returnOnPause
                onClicked: popup.settings.setReturnOnPause(false)
            }
            Choice {
                objectName: "returnOnPause"
                text: qsTr("Go back to the start of the part")
                on: popup.settings.returnOnPause
                onClicked: popup.settings.setReturnOnPause(true)
            }
        }
        Note { text: qsTr("Outside of any named part, this goes back to the start of the song.") }

        Title {
            Layout.topMargin: 8
            text: qsTr("Lyrics, when opening a song")
        }
        RowLayout {
            spacing: 8

            Choice {
                objectName: "downloadLyrics"
                text: qsTr("Download them")
                on: popup.settings.downloadLyrics
                onClicked: popup.settings.setDownloadLyrics(true)
            }
            Choice {
                objectName: "noDownload"
                text: qsTr("Do nothing")
                on: !popup.settings.downloadLyrics
                onClicked: popup.settings.setDownloadLyrics(false)
            }
        }
        Note { text: qsTr("The title of the song is sent to lrclib.net, a free database of lyrics.") }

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
