import QtQuick

// KSplash: black, wordmark, a 5-dot row with a red dot sweeping across.
Rectangle {
    id: root
    color: "#000000"
    property int stage
    property int tick: 0

    Image {
        id: logo
        source: "images/logo.png"
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -30
        opacity: 0
        NumberAnimation on opacity { to: 1; duration: 700; easing.type: Easing.OutCubic }
    }
    Row {
        anchors.top: logo.bottom; anchors.topMargin: 36
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 14
        Repeater {
            model: 5
            Rectangle {
                width: 10; height: 10; radius: 5
                color: index === root.tick % 5 ? "#E4202C" : "#2A2A2A"
                Behavior on color { ColorAnimation { duration: 150; easing.type: Easing.OutCubic } }
            }
        }
    }
    Timer { interval: 180; running: true; repeat: true; onTriggered: root.tick++ }
}
