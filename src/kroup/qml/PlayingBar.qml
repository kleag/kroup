import QtQuick

// What is being played, to be read from a distance: the bar and the beat, and the lyrics.
Rectangle {
    id: bar

    required property Theme theme
    required property var session
    readonly property bool singing: session.lyrics.known
    readonly property bool counting: session.rhythm.barBeats > 0

    visible: singing || counting
    implicitHeight: singing ? 68 : 56
    color: theme.panel

    LyricBar {
        anchors.fill: parent
        margin: bar.counting ? bar.theme.headerWidth + 16 : 16
        theme: bar.theme
        lyrics: bar.session.lyrics
    }
    BeatMarker {
        id: marker
        objectName: "beatMarker"
        // Below the names of the tracks, or in the middle when there is room. The usual
        // length of the bars tells where, so that it stays in place in the other ones.
        x: bar.singing ? 16 : Math.max(16, Math.round((bar.width - widthOf(bar.session.rhythm.bar)) / 2))
        anchors.verticalCenter: parent.verticalCenter
        maximumWidth: bar.singing ? bar.theme.headerWidth - x : bar.width - x - 16
        theme: bar.theme
        rhythm: bar.session.rhythm
        visible: bar.counting
    }
}
