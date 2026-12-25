import QtQuick

QtObject {
    objectName: "theme"
    property bool mac: ["osx", "macos"].includes(Qt.platform.os)

    readonly property color window: "#1b1d1f"
    readonly property color panel: "#272a2d"
    readonly property color selected: "#33383d"
    readonly property color lane: "#202326"
    readonly property color line: "#363a3e"
    readonly property color text: "#e8e4dc"
    readonly property color muted: "#9ba0a4"
    readonly property color accent: "#f2a541"
    readonly property color warning: "#e8674f"
    readonly property color solo: "#e6cf4a"
    readonly property var regions: ["#4f8a8b", "#a86f5b", "#7d86b2", "#84934f",
                                    "#a1688c", "#5f8f68", "#b08d4c", "#5b87ab"]

    readonly property int headerWidth: 260
    readonly property int laneHeight: 72

    // How a shortcut such as "Ctrl+Shift+S" is written on this system. Qt already
    // takes Ctrl for the Command key of a Mac.
    function keys(shortcut) {
        const names = shortcut.split("+")
        if (!mac) {
            const translated = {
                "Ctrl": qsTr("Ctrl"), "Shift": qsTr("Shift"), "Alt": qsTr("Alt"), "Space": qsTr("Space"),
                "Home": qsTr("Home"), "Delete": qsTr("Delete"), "Left": qsTr("Left"), "Right": qsTr("Right")
            }
            return names.map(name => translated[name] ?? name).join("+")
        }
        const key = names.pop()
        const symbols = { "Home": "↖", "Delete": "⌫", "Left": "←", "Right": "→" }
        return (names.includes("Alt") ? "⌥" : "") + (names.includes("Shift") ? "⇧" : "")
            + (names.includes("Ctrl") ? "⌘" : "") + (symbols[key] ?? key)
    }

    readonly property string decimalPoint: qsTr(".", "decimal point")

    function decibels(gain) {
        if (gain <= 0)
            return "−∞"
        const level = 20 * Math.log10(gain)
        const text = Math.abs(level).toFixed(1)
        return (text === "0.0" ? "" : level < 0 ? "−" : "+") + text.replace(".", decimalPoint)
    }

    function time(seconds, decimals) {
        const unit = Math.pow(10, decimals)
        const ticks = Math.floor(seconds * unit + 1e-6)
        const minutes = Math.floor(ticks / (60 * unit))
        const rest = (ticks - minutes * 60 * unit) / unit
        return minutes + ":" + rest.toFixed(decimals).padStart(decimals ? 3 + decimals : 2, "0").replace(".", decimalPoint)
    }
}
