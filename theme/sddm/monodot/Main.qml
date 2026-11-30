import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    width: 1920; height: 1080
    color: "#000000"

    readonly property color cTile: "#111111"
    readonly property color cSeam: "#2A2A2A"
    readonly property color cAsh: "#8C8C88"
    readonly property color cPaper: "#F4F4F1"
    readonly property color cSignal: config.accent || "#E4202C"
    property string message: ""
    property date now: new Date()

    Timer { interval: 1000; running: true; repeat: true; onTriggered: root.now = new Date() }

    // first boot: no "last user" yet, so fall back to the first real account
    Repeater { id: users; model: userModel; delegate: Item { property string uname: model.name } }
    readonly property string defaultUser: userModel.lastUser !== "" ? userModel.lastUser
                                        : (users.count > 0 && users.itemAt(0) ? users.itemAt(0).uname : "")

    Image {
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }

    Column {
        anchors.left: parent.left; anchors.leftMargin: parent.width * 0.08
        anchors.verticalCenter: parent.verticalCenter
        spacing: 18

        Text {
            text: Qt.formatDateTime(root.now, "dddd · d MMMM").toLowerCase()
            color: root.cAsh; font.family: "Inter"; font.pixelSize: 20; font.letterSpacing: 1
        }
        Text {
            text: Qt.formatDateTime(root.now, "HH:mm")
            color: root.cPaper; font.family: "Doto Rounded"; font.weight: Font.Black
            font.pixelSize: Math.round(root.height * 0.2)
        }
        Item { width: 1; height: 24 }

        TextField {
            id: userField
            width: 360; height: 48
            text: root.defaultUser
            placeholderText: "user"
            color: root.cPaper; placeholderTextColor: root.cAsh
            font.family: "Inter"; font.pixelSize: 17; leftPadding: 16
            background: Rectangle { radius: 10; color: root.cTile
                border.width: 1; border.color: userField.activeFocus ? root.cPaper : root.cSeam }
            KeyNavigation.tab: passField
            onAccepted: passField.forceActiveFocus()
        }
        TextField {
            id: passField
            width: 360; height: 48
            echoMode: TextInput.Password
            placeholderText: "password"
            color: root.cPaper; placeholderTextColor: root.cAsh
            font.family: "Inter"; font.pixelSize: 17; leftPadding: 16
            focus: true
            background: Rectangle { radius: 10; color: root.cTile
                border.width: 1; border.color: passField.activeFocus ? root.cPaper : root.cSeam
                Rectangle { anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter
                    width: 8; height: 8; radius: 4; color: root.cSignal; visible: passField.text.length > 0 } }
            onAccepted: sddm.login(userField.text, passField.text, session.currentIndex)
        }
        Text {
            text: root.message; visible: text.length > 0
            color: root.cSignal; font.family: "Inter"; font.pixelSize: 15; font.letterSpacing: 1
        }
    }

    Row {
        anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.margins: 36; spacing: 28

        ComboBox {
            id: session
            width: 260; height: 40
            model: sessionModel
            textRole: "name"
            currentIndex: sessionModel.lastIndex
            font.family: "Inter"; font.pixelSize: 14
            contentItem: Text { text: session.displayText.toLowerCase(); color: root.cAsh; font: session.font
                verticalAlignment: Text.AlignVCenter; leftPadding: 14 }
            background: Rectangle { radius: 10; color: "transparent"; border.width: 1
                border.color: session.activeFocus ? root.cPaper : root.cSeam }
        }
        Repeater {
            model: [ { t: "restart", f: function() { sddm.reboot() }, ok: sddm.canReboot },
                     { t: "shut down", f: function() { sddm.powerOff() }, ok: sddm.canPowerOff } ]
            Text {
                visible: modelData.ok
                text: modelData.t
                height: 40; verticalAlignment: Text.AlignVCenter
                color: ma.containsMouse ? root.cPaper : root.cAsh
                font.family: "Inter"; font.pixelSize: 14; font.letterSpacing: 1
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: modelData.f() }
            }
        }
    }

    Connections {
        target: sddm
        function onLoginFailed() { root.message = "wrong password."; passField.text = ""; passField.forceActiveFocus() }
        function onLoginSucceeded() { root.message = "" }
    }
}
