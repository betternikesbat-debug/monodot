import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.workspace.dbus as DBus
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

    // GameMode is queried over D-Bus, and only while its daemon is on the bus:
    // no process per poll, and the daemon is never auto-started just to ask.
    DBus.DBusServiceWatcher {
        id: gamemode
        busType: DBus.BusType.Session
        watchedService: "com.feralinteractive.GameMode"
        onRegisteredChanged: if (!registered) root.live = false
    }
    Timer {
        interval: 2000; repeat: true; triggeredOnStart: true
        running: gamemode.registered
        onTriggered: DBus.SessionBus.asyncCall({
                service: "com.feralinteractive.GameMode",
                path: "/com/feralinteractive/GameMode",
                iface: "org.freedesktop.DBus.Properties",
                member: "Get",
                arguments: [new DBus.string("com.feralinteractive.GameMode"), new DBus.string("ClientCount")]
            },
            reply => {
                let v = reply.value;
                if (v && v.value !== undefined) v = v.value;   // unwrap the D-Bus variant
                root.live = Number(v) > 0;
            },
            () => root.live = false)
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
            // steady, not pulsing: an endless animation would repaint the panel every frame mid-game
            Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.OutCubic } }
        }
    }
}
