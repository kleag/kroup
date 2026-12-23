import QtQuick

QtObject {
    readonly property color window: "#1b1d1f"
    readonly property color panel: "#272a2d"
    readonly property color lane: "#202326"
    readonly property color line: "#363a3e"
    readonly property color text: "#e8e4dc"
    readonly property color muted: "#9ba0a4"
    readonly property color accent: "#f2a541"
    readonly property color warning: "#e8674f"
    readonly property var regions: ["#4f8a8b", "#a86f5b", "#7d86b2", "#84934f",
                                    "#a1688c", "#5f8f68", "#b08d4c", "#5b87ab"]

    readonly property int headerWidth: 220
    readonly property int laneHeight: 72

    function time(seconds, decimals) {
        const unit = Math.pow(10, decimals)
        const ticks = Math.floor(seconds * unit + 1e-6)
        const minutes = Math.floor(ticks / (60 * unit))
        const rest = (ticks - minutes * 60 * unit) / unit
        return minutes + ":" + rest.toFixed(decimals).padStart(decimals ? 3 + decimals : 2, "0")
    }
}
