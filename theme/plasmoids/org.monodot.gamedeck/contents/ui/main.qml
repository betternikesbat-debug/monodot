import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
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

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation

    P5Support.DataSource {
        id: launcher
        engine: "executable"
        onNewData: (src) => disconnectSource(src)
    }
    function run(cmd) { launcher.connectSource("setsid -f " + cmd + " >/dev/null 2>&1") }

    readonly property var entries: [
        { title: "steam",       sub: "library",       cmd: "steam" },
        { title: "big picture", sub: "controller ui", cmd: "steam steam://open/bigpicture" },
        { title: "gog · epic",  sub: "heroic",        cmd: "flatpak run com.heroicgameslauncher.hgl" },
        { title: "lutris",      sub: "everything else", cmd: "lutris" }
    ]

    fullRepresentation: Rectangle {
        Layout.minimumWidth: 300; Layout.minimumHeight: 250
        Layout.preferredWidth: 440; Layout.preferredHeight: 300
        radius: 24; color: root.cTile; border.color: root.cSeam; border.width: 1

        Text {
            id: head
            anchors { left: parent.left; top: parent.top; leftMargin: 24; topMargin: 20 }
            text: "play"; color: root.cAsh; font.family: "Inter"; font.pixelSize: 15
            font.weight: Font.Medium; font.letterSpacing: 1
        }
        GridLayout {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; top: head.bottom
                      margins: 16; topMargin: 12 }
            columns: 2; rowSpacing: 10; columnSpacing: 10
            Repeater {
                model: root.entries
                Rectangle {
                    id: btn
                    Layout.fillWidth: true; Layout.fillHeight: true
                    radius: 16
                    color: area.containsMouse ? root.cPaper : "transparent"
                    border.color: area.activeFocus || area.containsMouse ? root.cPaper : root.cSeam
                    border.width: 1
                    Behavior on color { ColorAnimation { duration: 160; easing.type: Easing.OutCubic } }

                    Column {
                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 14 }
                        spacing: 2
                        Text { text: modelData.title; font.family: "Doto Rounded"; font.weight: Font.Black; font.pixelSize: 24
                               width: parent.width; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
                               color: area.containsMouse ? root.cTile : root.cPaper }
                        Text { text: modelData.sub; font.family: "Inter"; font.pixelSize: 12; font.letterSpacing: 1
                               width: parent.width; elide: Text.ElideRight
                               color: root.cAsh }
                    }
                    Rectangle { anchors { right: parent.right; top: parent.top; margins: 14 }
                                width: 6; height: 6; radius: 3; color: root.cSignal; visible: area.containsMouse }
                    MouseArea {
                        id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        activeFocusOnTab: true
                        onClicked: root.run(modelData.cmd)
                        Keys.onReturnPressed: root.run(modelData.cmd)
                    }
                }
            }
        }
    }
}
