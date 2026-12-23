import QtQuick
import QtQuick.Layouts

// Offers the other stems of the song when only one was opened.
Rectangle {
    id: bar

    required property Theme theme
    required property var session

    visible: session.others
    implicitHeight: 52
    color: theme.panel

    Rectangle {
        width: 4
        height: parent.height
        color: bar.theme.accent
    }
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 12
        spacing: 8

        Text {
            objectName: "others"
            Layout.fillWidth: true
            text: qsTr("Other tracks of this song: %1").arg(bar.session.others)
            textFormat: Text.PlainText
            elide: Text.ElideRight
            color: bar.theme.text
            font.pixelSize: 13
        }
        FlatButton {
            objectName: "addOthers"
            implicitHeight: 28
            theme: bar.theme
            text: qsTr("Add them")
            onClicked: bar.session.addOthers()
        }
        FlatButton {
            objectName: "dismissOthers"
            implicitHeight: 28
            theme: bar.theme
            text: qsTr("Dismiss")
            onClicked: bar.session.dismissOthers()
        }
    }
}
