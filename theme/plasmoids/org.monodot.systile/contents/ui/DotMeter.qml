import QtQuick
import QtQuick.Layouts

// A labelled row of dots; filled dots = value (0..100). Last lit dot turns red above "hot".
ColumnLayout {
    id: meter
    property string label
    property real value: 0
    property bool available: true
    property int dots: 16
    property real hot: 85
    property color cPaper; property color cSeam; property color cAsh; property color cSignal
    spacing: 8

    RowLayout {
        Layout.fillWidth: true
        Text { text: meter.label; color: meter.cAsh; font.family: "Inter"; font.pixelSize: 14; font.weight: Font.Medium; font.letterSpacing: 1 }
        Item { Layout.fillWidth: true }
        Text {
            text: meter.available ? Math.round(meter.value) + "%" : "—"
            color: meter.cPaper; font.family: "Doto Rounded"; font.weight: Font.Black; font.pixelSize: 26
        }
    }
    Row {
        spacing: 6
        Repeater {
            model: meter.dots
            Rectangle {
                readonly property int lit: Math.round(meter.value / 100 * meter.dots)
                width: 9; height: 9; radius: 4.5
                color: index >= lit ? meter.cSeam
                     : (index === lit - 1 && meter.value >= meter.hot ? meter.cSignal : meter.cPaper)
                Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.OutCubic } }
            }
        }
    }
}
