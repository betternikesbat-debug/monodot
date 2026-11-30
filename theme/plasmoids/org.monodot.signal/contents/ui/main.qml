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
    property bool live: false

    toolTipMainText: root.live ? "game mode: on" : "game mode: off"
    toolTipSubText: "launch games with  gamemoderun %command%  to light the dot"
    Plasmoid.status: PlasmaCore.Types.ActiveStatus

    P5Support.DataSource {
        id: sh
        engine: "executable"
        onNewData: (src, data) => {
            root.live = String(data["stdout"]).indexOf("is active") !== -1;
            disconnectSource(src);
        }
    }
    Timer {
        interval: 3000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: sh.connectSource("gamemoded -s 2>/dev/null")
    }

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Item {
        Layout.minimumWidth: Kirigami.Units.iconSizes.small
        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
        Layout.minimumHeight: Kirigami.Units.iconSizes.small
        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
        Rectangle {
            id: dot
            anchors.centerIn: parent
            width: root.live ? 10 : 8; height: width; radius: width / 2
            color: root.live ? root.cSignal : root.cAsh
            Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.OutCubic } }
            SequentialAnimation on opacity {
                running: root.live; loops: Animation.Infinite
                NumberAnimation { to: 0.35; duration: 900; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1.0;  duration: 900; easing.type: Easing.InOutSine }
                onRunningChanged: if (!running) dot.opacity = 1
            }
        }
    }
}
