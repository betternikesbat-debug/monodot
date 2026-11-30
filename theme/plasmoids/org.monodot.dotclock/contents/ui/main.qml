import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    // Monodot palette — follows the active colour scheme (dark/light)
    readonly property bool dark: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color cTile:   dark ? "#111111" : "#FFFFFF"
    readonly property color cSeam:   dark ? "#2A2A2A" : "#D9D9D4"
    readonly property color cAsh:    dark ? "#8C8C88" : "#6B6B67"
    readonly property color cPaper:  dark ? "#F4F4F1" : "#0B0B0B"
    readonly property color cSignal: dark ? "#E4202C" : "#D41C27"
    property date now: new Date()

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation

    Timer {
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    fullRepresentation: Rectangle {
        Layout.minimumWidth: 300; Layout.minimumHeight: 170
        Layout.preferredWidth: 440; Layout.preferredHeight: 230
        radius: 24; color: root.cTile; border.color: root.cSeam; border.width: 1

        Text {
            id: dateLine
            anchors { left: parent.left; top: parent.top; leftMargin: 28; topMargin: 24 }
            text: Qt.formatDateTime(root.now, "dddd  ·  d MMMM").toLowerCase()
            color: root.cAsh; font.family: "Inter"; font.pixelSize: 15; font.weight: Font.Medium
            font.letterSpacing: 1
        }
        Rectangle {   // the signal dot
            anchors { right: parent.right; top: parent.top; rightMargin: 26; topMargin: 28 }
            width: 10; height: 10; radius: 5; color: root.cSignal
        }
        Row {
            anchors { left: parent.left; bottom: parent.bottom; leftMargin: 22; bottomMargin: 14 }
            spacing: 4
            readonly property int sz: Math.min(parent.height * 0.62, parent.width * 0.27)
            Text { text: Qt.formatDateTime(root.now, "HH"); font.family: "Doto Rounded"; font.weight: Font.Black; font.pixelSize: parent.sz; color: root.cPaper }
            Text {
                text: ":"; font.family: "Doto Rounded"; font.weight: Font.Black; font.pixelSize: parent.sz
                color: root.now.getSeconds() % 2 === 0 ? root.cSignal : root.cSeam
                Behavior on color { ColorAnimation { duration: 180; easing.type: Easing.OutCubic } }
            }
            Text { text: Qt.formatDateTime(root.now, "mm"); font.family: "Doto Rounded"; font.weight: Font.Black; font.pixelSize: parent.sz; color: root.cPaper }
        }
    }
}
