import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root
    // Monodot palette — follows the active colour scheme (dark/light)
    readonly property bool dark: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color cTile:   dark ? "#111111" : "#FFFFFF"
    readonly property color cSeam:   dark ? "#2A2A2A" : "#D9D9D4"
    readonly property color cAsh:    dark ? "#8C8C88" : "#6B6B67"
    readonly property color cPaper:  dark ? "#F4F4F1" : "#0B0B0B"
    readonly property color cSignal: dark ? "#E4202C" : "#D41C27"
    property real battery: -1

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation

    Sensors.Sensor { id: cpu; sensorId: "cpu/all/usage"; updateRateLimit: 1500 }
    Sensors.Sensor { id: mem; sensorId: "memory/physical/usedPercent"; updateRateLimit: 3000 }

    // battery: read sysfs directly (works on every Plasma 6 release)
    P5Support.DataSource {
        id: sh
        engine: "executable"
        interval: 0
        onNewData: (src, data) => {
            const v = parseInt(data["stdout"]);
            root.battery = isNaN(v) ? -1 : v;
            if (root.battery < 0) batteryPoll.running = false;   // desktop PC: no battery, stop asking
            disconnectSource(src);
        }
    }
    Timer {
        id: batteryPoll
        interval: 30000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: sh.connectSource("cat /sys/class/power_supply/BAT*/capacity 2>/dev/null | head -n1")
    }

    fullRepresentation: Rectangle {
        Layout.minimumWidth: 260; Layout.minimumHeight: 200
        Layout.preferredWidth: 320; Layout.preferredHeight: 250
        radius: 24; color: root.cTile; border.color: root.cSeam; border.width: 1

        ColumnLayout {
            anchors.fill: parent; anchors.margins: 24; spacing: 14
            DotMeter { Layout.fillWidth: true; label: "cpu"; value: cpu.value || 0
                cPaper: root.cPaper; cSeam: root.cSeam; cAsh: root.cAsh; cSignal: root.cSignal }
            DotMeter { Layout.fillWidth: true; label: "memory"; value: mem.value || 0
                cPaper: root.cPaper; cSeam: root.cSeam; cAsh: root.cAsh; cSignal: root.cSignal }
            DotMeter { Layout.fillWidth: true; label: "battery"; available: root.battery >= 0
                value: Math.max(root.battery, 0); hot: 101
                cPaper: root.cPaper; cSeam: root.cSeam; cAsh: root.cAsh; cSignal: root.cSignal }
        }
    }
}
