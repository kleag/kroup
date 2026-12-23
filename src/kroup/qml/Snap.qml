import QtQuick

// Attracts the edges of the selection and of the parts to useful places.
QtObject {
    id: snap

    required property TimeView view
    required property var rhythm
    required property real step // between the time marks, in seconds
    property string mode: "beats" // or "time" or "off"
    readonly property real reach: 8 // attraction distance, in pixels

    function nextMode() {
        const modes = ["beats", "time", "off"]
        mode = modes[(modes.indexOf(mode) + 1) % modes.length]
    }

    // The place that attracts this time, or the same time if none does or if
    // the user holds Shift.
    function at(seconds, modifiers) {
        if (mode === "off" || modifiers & Qt.ShiftModifier || view.span <= 0)
            return seconds
        const pixels = view.width / view.span // per second
        const places = [0, view.duration] // always within reach, whatever is near them
        if (mode === "time")
            places.push(Math.min(Math.round(seconds / step) * step, view.duration))
        else if (rhythm.found)
            places.push(rhythm.nearest(seconds, pixels))
        const distance = place => Math.abs(place - seconds)
        const nearest = places.reduce((a, b) => distance(b) < distance(a) ? b : a)
        return distance(nearest) * pixels <= reach ? nearest : seconds
    }
}
