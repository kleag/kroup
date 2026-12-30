import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts

// All the known songs, to open, label, locate or forget them.
ModalPopup {
    id: popup

    required property var session
    readonly property var songs: session.library

    objectName: "library"
    width: Math.min(860, parent.width - 48)
    height: Math.min(600, parent.height - 48)
    padding: 12

    function openSong(song) {
        if (!song)
            return
        if (song.status === "missing") {
            locate(song)
            return
        }
        close() // makes room for what may be asked
        session.openKnown(song.path)
    }
    function goToTop() {
        list.currentIndex = 0
        list.positionViewAtBeginning()
    }
    function locate(song) {
        dialog.path = song.path
        dialog.open()
    }

    onAboutToShow: {
        session.listLibrary()
        goToTop()
    }
    onOpened: list.forceActiveFocus()
    onSongsChanged: { // the same song stays selected, and in view
        const current = list.model[list.currentIndex]
        const same = songs.filter(song => song.path === current?.path)
        const row = songs.indexOf(same.find(song => song.group === current.group) ?? same[0])
        const last = Math.min(Math.max(list.currentIndex, 0), songs.length - 1)
        const y = list.contentY
        list.model = songs
        list.currentIndex = row >= 0 ? row : last
        list.forceLayout()
        list.contentY = Math.max(0, Math.min(y, list.contentHeight - list.height))
        list.positionViewAtIndex(list.currentIndex, ListView.Contain)
    }

    FileDialog {
        id: dialog
        objectName: "locateSong"
        property string path: ""
        title: qsTr("Where is %1?").arg(path.split(/[\\/]/).pop())
        nameFilters: [qsTr("Kroup projects") + " (*.kroup)"]
        onAccepted: popup.session.relocateSong(path, selectedFile)
    }

    LabelEditor {
        id: labelEditor
        theme: popup.theme
        labels: popup.session.labels
        onAccepted: (path, labels) => popup.session.setLabels(path, labels)
        onClosed: list.forceActiveFocus()
    }

    contentItem: ColumnLayout {
        spacing: 8

        RowLayout {
            Layout.leftMargin: 12
            spacing: 6

            Text {
                Layout.fillWidth: true
                text: qsTr("Library")
                color: popup.theme.muted
                font.pixelSize: 14
            }
            Text {
                text: qsTr("Sort by")
                color: popup.theme.muted
                font.pixelSize: 13
            }
            Repeater {
                model: [{ order: "used", text: qsTr("Last used") },
                        { order: "name", text: qsTr("Name") },
                        { order: "label", text: qsTr("Label") }]

                LetterButton {
                    required property var modelData
                    objectName: "sort_" + modelData.order
                    implicitWidth: 84
                    theme: popup.theme
                    text: modelData.text
                    tip: modelData.order === "label" ? qsTr("Group the songs by label") : modelData.text
                    on: popup.session.librarySort === modelData.order
                    onColor: popup.theme.accent
                    onClicked: {
                        popup.session.sortLibrary(modelData.order)
                        popup.goToTop()
                    }
                }
            }
        }
        Text {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: popup.songs.length === 0
            text: popup.session.libraryProblem ? ""
                : qsTr("No song yet. A song is added here when its project is saved (%1).").arg(popup.theme.keys("Ctrl+S"))
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap
            color: popup.theme.muted
            font.pixelSize: 14
        }
        ListView {
            id: list
            objectName: "librarySongs"
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: popup.songs.length > 0
            clip: true
            focus: true
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: 100
            model: []
            Keys.onReturnPressed: popup.openSong(model[currentIndex])
            Keys.onEnterPressed: popup.openSong(model[currentIndex])
            ScrollBar.vertical: ScrollBar {}

            delegate: Column {
                id: song

                required property int index
                required property var modelData
                readonly property bool missing: modelData.status === "missing"

                width: ListView.view.width

                Text {
                    objectName: "group" + song.index
                    visible: song.modelData.startsGroup
                    height: 32
                    width: parent.width
                    leftPadding: 12
                    bottomPadding: 6
                    verticalAlignment: Text.AlignBottom
                    text: song.modelData.group || qsTr("No label")
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: song.modelData.group ? popup.theme.accent : popup.theme.muted
                    font.pixelSize: 13
                }
                Rectangle {
                    width: parent.width
                    height: 56
                    radius: 4
                    color: song.ListView.isCurrentItem ? popup.theme.selected
                         : hover.hovered ? popup.theme.lane : "transparent"

                    HoverHandler { id: hover }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 14 // the scroll bar
                        spacing: 8

                        Item {
                            objectName: "librarySong" + song.index
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            TapHandler {
                                onTapped: {
                                    list.currentIndex = song.index
                                    popup.openSong(song.modelData)
                                }
                            }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width
                                spacing: 4

                                Text {
                                    width: parent.width
                                    text: song.modelData.name
                                    textFormat: Text.PlainText
                                    elide: Text.ElideMiddle
                                    color: song.missing ? popup.theme.muted : popup.theme.text
                                    font.pixelSize: 14
                                }
                                Text {
                                    objectName: "songState" + song.index
                                    readonly property string problem: ({
                                        missing: qsTr("Moved or deleted: "),
                                        damaged: qsTr("Cannot be read: "),
                                        incomplete: qsTr("Audio files missing: ")
                                    })[song.modelData.status] ?? ""
                                    width: parent.width
                                    text: problem + song.modelData.folder
                                    textFormat: Text.PlainText
                                    elide: Text.ElideMiddle
                                    color: problem ? popup.theme.warning : popup.theme.muted
                                    font.pixelSize: 12
                                }
                            }
                        }
                        Text {
                            text: new Date(song.modelData.used * 1000)
                                      .toLocaleDateString(Qt.locale(), Locale.ShortFormat)
                            color: popup.theme.muted
                            font.pixelSize: 12
                        }
                        FlatButton {
                            objectName: "locate" + song.index
                            implicitHeight: 28
                            visible: song.missing || song.modelData.status === "incomplete"
                            theme: popup.theme
                            text: qsTr("Locate…")
                            tip: song.missing ? qsTr("Tell where the project is now")
                                              : qsTr("Open the song, and tell where its files are now")
                            onClicked: popup.openSong(song.modelData)
                        }
                        LetterButton {
                            readonly property string labels: song.modelData.labels.join(", ")
                            objectName: "labels" + song.index
                            implicitWidth: 160
                            implicitHeight: 28
                            leftPadding: 8
                            rightPadding: 8
                            theme: popup.theme
                            text: labels || qsTr("Labels…")
                            tip: labels ? qsTr("Change the labels: %1").arg(labels)
                                        : qsTr("Give labels to this song")
                            on: false
                            onColor: popup.theme.accent
                            onClicked: {
                                list.currentIndex = song.index
                                labelEditor.edit(song.modelData)
                            }
                        }
                        FlatButton {
                            objectName: "forget" + song.index
                            implicitHeight: 28
                            implicitWidth: 36
                            theme: popup.theme
                            symbol: "clear"
                            tip: qsTr("Remove from the library. The files are kept.")
                            onClicked: popup.session.forgetSong(song.modelData.path)
                        }
                    }
                }
            }
        }
        Text {
            objectName: "libraryProblem"
            Layout.fillWidth: true
            Layout.leftMargin: 12
            visible: text
            text: popup.session.libraryProblem
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
            color: popup.theme.warning
            font.pixelSize: 13
        }
    }
}
