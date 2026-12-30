import QtQuick

// What Kroup is doing in the background for the open song. It floats over the tracks,
// so that nothing moves when it comes and goes, and lets the clicks through.
Rectangle {
    id: notice

    required property Theme theme
    required property var session
    readonly property var works: [
        session.rhythm.busy ? qsTr("Finding the beats…") : "",
        session.suggestions.busy ? qsTr("Looking for the parts…") : "",
        session.lyrics.state === "searching" ? qsTr("Looking for the lyrics…") : ""
    ].filter(Boolean)
    readonly property bool working: works.length > 0
    property var shown: [] // the last works, still there while it fades out

    onWorksChanged: if (working) shown = works

    objectName: "workNotice"
    implicitWidth: content.implicitWidth + 28
    implicitHeight: content.implicitHeight + 20
    radius: 4
    color: theme.panel
    border.color: theme.accent
    opacity: 0
    visible: opacity > 0

    states: State {
        name: "working"
        when: notice.working
        PropertyChanges { notice.opacity: 1 }
    }
    transitions: [
        Transition {
            to: "working"
            NumberAnimation { property: "opacity"; duration: 150 }
        },
        Transition {
            from: "working"
            SequentialAnimation {
                PauseAnimation { duration: 600 } // a short work can be seen too
                NumberAnimation { property: "opacity"; duration: 300 }
            }
        }
    ]

    Row {
        id: content
        anchors.centerIn: parent
        spacing: 12

        Item { // three dots that light up in turn, slowly enough to cost nothing
            id: dots
            property int lit: 0
            anchors.verticalCenter: parent.verticalCenter
            width: 26
            height: 6

            Timer {
                interval: 300
                repeat: true
                running: notice.visible
                onTriggered: dots.lit = (dots.lit + 1) % 3
            }
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    x: index * 10
                    width: 6
                    height: 6
                    radius: 3
                    color: notice.theme.accent
                    opacity: dots.lit === index ? 1 : 0.3
                }
            }
        }
        Text {
            objectName: "works"
            text: notice.shown.join("\n")
            textFormat: Text.PlainText
            color: notice.theme.text
            font.pixelSize: 13
            lineHeight: 1.2
        }
    }
}
