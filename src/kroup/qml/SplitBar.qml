import QtQuick
import QtQuick.Layouts
import Kroup

// The song being split by Yaas: its tracks replace the recording from left to right.
Rectangle {
    id: bar

    required property Theme theme
    required property var session
    readonly property var splitter: session.splitter
    readonly property bool running: splitter.state === "running"
    readonly property bool failed: splitter.state === "failed"

    // The waves must not hide the tracks of the song being played.
    readonly property bool roomy: session.transport.duration <= 0 || Window.height >= 700

    visible: splitter.state
    implicitHeight: content.implicitHeight + 20
    color: theme.panel

    Rectangle {
        width: 4
        height: parent.height
        color: bar.failed ? bar.theme.warning : bar.theme.accent
    }
    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: 16
        anchors.rightMargin: 12
        spacing: 8

        RowLayout {
            spacing: 8

            Text {
                objectName: "splitTitle"
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                text: bar.splitter.title
                textFormat: Text.PlainText
                elide: Text.ElideMiddle
                color: bar.theme.text
                font.pixelSize: 14
            }
            Text {
                objectName: "splitStatus"
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                text: bar.splitter.status + (bar.splitter.detail ? " – " + bar.splitter.detail : "")
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                maximumLineCount: bar.failed ? 4 : 1
                elide: Text.ElideRight
                color: bar.failed ? bar.theme.text : bar.theme.muted
                font.pixelSize: 13
            }
            Text {
                objectName: "splitProgress"
                visible: bar.running && bar.splitter.progress >= 0
                text: qsTr("%1%").arg(bar.splitter.progress)
                color: bar.theme.accent
                font.pixelSize: 14
                font.features: { "tnum": 1 }
            }
            FlatButton {
                objectName: "openSplit"
                visible: bar.splitter.state === "done"
                enabled: !bar.session.loading
                implicitHeight: 28
                theme: bar.theme
                text: qsTr("Open the tracks")
                onClicked: bar.session.openSplit()
            }
            FlatButton {
                objectName: "dismissSplit"
                implicitHeight: 28
                theme: bar.theme
                text: bar.running ? qsTr("Cancel") : qsTr("Dismiss")
                onClicked: bar.splitter.dismiss()
            }
        }
        Item {
            Layout.fillWidth: true
            implicitHeight: 120
            visible: !bar.failed && !!bar.splitter.waves && bar.roomy

            Repeater {
                id: labels
                model: bar.splitter.names

                Text {
                    required property int index
                    required property string modelData
                    y: index * parent.height / labels.count
                    height: parent.height / labels.count
                    width: 100
                    verticalAlignment: Text.AlignVCenter
                    text: modelData
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: bar.theme.text
                    font.pixelSize: 12
                }
            }
            Rectangle {
                anchors.fill: waves
                color: bar.theme.lane
            }
            SplitWaves {
                id: waves
                objectName: "splitWaves"
                x: 108
                width: parent.width - x
                height: parent.height
                waves: bar.splitter.waves
                colors: bar.theme.regions.map(color => Qt.lighter(color, 1.25))
                remaining: bar.theme.muted
                Connections {
                    target: bar.splitter
                    function onWavesChanged() { waves.update() }
                }
            }
        }
    }
}
