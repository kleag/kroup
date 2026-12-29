import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The preferences of the user. They apply at once, to all songs.
ModalPopup {
    id: popup

    required property var settings
    required property var splitter
    required property var soundOutput
    property bool wrongYaas: false // the chosen file is not a program
    signal locateYaasRequested()

    objectName: "settingsView"
    width: Math.min(560, parent.width - 48)
    onAboutToShow: {
        wrongYaas = false
        soundOutput.refresh()
    }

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

    contentItem: Flickable { // scrolls when the window is small
        objectName: "settingsScroll"
        implicitHeight: column.implicitHeight
        contentHeight: column.implicitHeight
        interactive: contentHeight > height
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        ScrollBar.vertical: ScrollBar {}

        ColumnLayout {
            id: column
            width: parent.width
            spacing: 12

            Text {
                text: qsTr("Settings")
                color: popup.theme.muted
                font.pixelSize: 14
            }
            Title { text: qsTr("Audio output") }
            FlatButton {
                id: outputButton
                objectName: "chooseOutput"
                Layout.fillWidth: true
                implicitHeight: 32
                theme: popup.theme
                text: (popup.soundOutput.chosen ? popup.soundOutput.name : qsTr("Automatic")) + "  ▾"
                onClicked: outputMenu.popup(outputButton, 0, outputButton.height + 4)

                OutputMenu {
                    id: outputMenu
                    theme: popup.theme
                    soundOutput: popup.soundOutput
                    width: outputButton.width
                }
            }

            Title {
                Layout.topMargin: 8
                text: qsTr("When pausing (Space)")
            }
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

            Title {
                Layout.topMargin: 8
                text: qsTr("Yaas, to split songs into tracks")
            }
            RowLayout {
                spacing: 8

                Note {
                    objectName: "yaasLocation"
                    // Looked for again each time the page opens, and when another one is chosen
                    text: (popup.visible, popup.settings.yaas, popup.splitter.location()) || qsTr("Not found")
                    textFormat: Text.PlainText
                    wrapMode: Text.WrapAnywhere
                }
                FlatButton {
                    objectName: "changeYaas"
                    implicitHeight: 32
                    theme: popup.theme
                    text: qsTr("Locate…")
                    onClicked: popup.locateYaasRequested()
                }
            }
            Note {
                visible: popup.wrongYaas
                text: qsTr("This file is not a program.")
                color: popup.theme.warning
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
}
