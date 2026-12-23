import QtQuick

// The visible part of the song, in seconds. Everything placed along the time
// axis goes through it.
QtObject {
    id: view

    required property real duration
    required property real position // of the playhead
    required property bool playing
    required property real width // in pixels
    property bool following: true // turn the page when the playhead leaves it
    property bool held: false // true while the user drags the playhead

    // Until zoomed in, the whole song is shown, whatever its duration.
    property bool fitted: true
    property real zoomedStart: 0
    property real zoomedSpan: 0
    property real lastPosition: 0
    // After a seek, the position heard starts a little before the one asked
    // for, which must not turn the page back.
    readonly property real latencyMargin: 0.3

    readonly property real minimumSpan: Math.min(1, duration)
    readonly property real span: fitted ? duration : Math.min(zoomedSpan, duration)
    readonly property real start: fitted ? 0 : Math.max(0, Math.min(zoomedStart, duration - span))
    readonly property real end: start + span

    function xAt(seconds) { return span > 0 ? (seconds - start) / span * width : 0 }
    function secondsAt(x) { return start + Math.max(0, Math.min(x / Math.max(width, 1), 1)) * span }
    function contains(seconds) { return seconds >= start && seconds <= end }

    function fit() { fitted = true }

    function scrollTo(seconds) {
        zoomedStart = Math.max(0, Math.min(seconds, duration - span))
    }

    // Zoom in (factor > 1) or out, keeping what is at x in place.
    function zoomAt(x, factor) {
        const seconds = secondsAt(x)
        const wanted = Math.max(span / factor, minimumSpan)
        if (wanted >= duration) {
            fit()
            return
        }
        zoomedSpan = wanted
        zoomedStart = Math.max(0, Math.min(seconds - x / width * wanted, duration - wanted))
        fitted = false
    }

    // Zoom around the playhead, or the middle when it is out of sight.
    function zoom(factor) {
        zoomAt(contains(position) ? xAt(position) : width / 2, factor)
    }

    function reveal(seconds) {
        if (!contains(seconds))
            scrollTo(seconds - 0.05 * span)
    }

    onPositionChanged: {
        // Only when it was visible: the user may be looking elsewhere.
        if (playing && following && !held && contains(lastPosition)
                && (position >= end || position < start - latencyMargin))
            reveal(position + 0.001)
        // When it runs out of the view during a drag, turn the page afterwards.
        if (!held || contains(position))
            lastPosition = position
    }
    onPlayingChanged: {
        if (playing && following && !contains(position + latencyMargin))
            reveal(position)
    }
    onFollowingChanged: if (following) reveal(position)
}
