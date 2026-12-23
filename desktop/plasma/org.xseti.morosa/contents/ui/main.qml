//this belongs in desktop/plasma/org.xseti.morosa/contents/ui/main.qml - Version: 1
// X-Seti - December 23 2026 - Morosa - Plasma 6 widget for running Amiga machines.
//
// Reads every running machine from `morosa-run --status-json` every two seconds and sends the
// buttons back through morosa-run (--pid N picks the machine): pause, reset, close, FPS, and
// for each drive previous / next disk, eject and insert.

import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property var machines: []
    // Plasma's own PATH often lacks ~/.local/bin, where morosa-run --install puts the command
    readonly property string runner: '"$HOME/.local/bin/morosa-run"'
    readonly property string statusCmd: runner + " --status-json"

    Plasmoid.icon: "media-floppy"
    toolTipMainText: "Morosa Amiga"
    toolTipSubText: machines.length === 0 ? "No Amiga running"
                    : machines.map(m => m.title + (m.paused ? " (paused)" : "")).join("\n")

    function quote(s) {
        return "'" + String(s).replace(/'/g, "'\\''") + "'"
    }

    function run(args) {                            // a command for the running machine
        exec.connectSource(runner + " " + args)
        refresh.restart()
    }

    function launch(path) {                         // a new machine runs on its own, not tied to the widget
        exec.connectSource("setsid -f " + runner + " " + quote(path) + " >/dev/null 2>&1")
        refresh.restart()
    }

    function fileUrlToPath(url) {
        return decodeURIComponent(String(url).replace(/^file:\/\//, ""))
    }

    function kb(n) {
        return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.round(n / 1024) + " KB"
    }

    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            if (source === root.statusCmd) {
                try {
                    root.machines = JSON.parse(data["stdout"] || "[]")
                } catch (e) {
                    root.machines = []
                }
            }
            disconnectSource(source)               // so the same command can run again
        }
    }

    Timer {
        id: refresh
        interval: 2000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: exec.connectSource(root.statusCmd)
    }

    FileDialog {
        id: diskDialog
        property int pid: 0
        property int unit: 0
        title: pid ? "Insert a disk in DF" + unit + ":" : "Launch an Amiga disk"
        nameFilters: ["Amiga disks (*.adf *.adz *.ADF *.ADZ)", "All files (*)"]
        onAccepted: {
            const path = root.fileUrlToPath(selectedFile)
            if (pid)
                root.run("--pid " + pid + " --unit " + unit + " --insert " + root.quote(path))
            else
                root.launch(path)
        }
    }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: Kirigami.Units.iconSizes.small
        Layout.minimumHeight: Kirigami.Units.iconSizes.small
        onClicked: root.expanded = !root.expanded

        Kirigami.Icon {
            anchors.fill: parent
            source: "media-floppy"
            active: parent.containsMouse
            opacity: root.machines.length ? 1.0 : 0.6
        }
        Rectangle {                                 // how many machines run
            visible: root.machines.length > 1
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            width: Math.max(count.implicitWidth + 4, height)
            height: count.implicitHeight
            radius: height / 2
            color: Kirigami.Theme.highlightColor
            PlasmaComponents.Label {
                id: count
                anchors.centerIn: parent
                text: root.machines.length
                font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                color: Kirigami.Theme.highlightedTextColor
            }
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 22
        Layout.minimumHeight: Kirigami.Units.gridUnit * 6
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 3
            text: "Morosa Amiga"
        }

        PlasmaComponents.Label {
            visible: root.machines.length === 0
            text: "No Amiga running."
            opacity: 0.7
        }

        PlasmaComponents.Button {
            visible: root.machines.length === 0
            icon.name: "media-playback-start"
            text: "Launch a disk…"
            onClicked: { diskDialog.pid = 0; diskDialog.open() }
        }

        Repeater {
            model: root.machines

            delegate: ColumnLayout {
                id: machine
                required property var modelData
                required property int index
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Separator { Layout.fillWidth: true; visible: machine.index > 0 }

                RowLayout {
                    Layout.fillWidth: true
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: machine.modelData.title
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    PlasmaComponents.Label {
                        text: machine.modelData.paused ? "Paused" : (machine.modelData.fps || 0) + " FPS"
                        opacity: 0.7
                    }
                }

                RowLayout {
                    PlasmaComponents.ToolButton {
                        icon.name: machine.modelData.paused ? "media-playback-start" : "media-playback-pause"
                        text: machine.modelData.paused ? "Resume" : "Pause"
                        onClicked: root.run("--pid " + machine.modelData.pid + " --pause")
                    }
                    PlasmaComponents.ToolButton {
                        icon.name: "view-refresh"
                        text: "Reset"
                        onClicked: root.run("--pid " + machine.modelData.pid + " --reset")
                    }
                    PlasmaComponents.ToolButton {
                        icon.name: "window-close"
                        text: "Close"
                        onClicked: root.run("--pid " + machine.modelData.pid + " --close")
                    }
                    PlasmaComponents.CheckBox {
                        text: "Show FPS"
                        checked: !!machine.modelData.fps_on
                        onToggled: root.run("--pid " + machine.modelData.pid + " --show-fps " + (checked ? "on" : "off"))
                    }
                }

                Repeater {                          // chip and fast memory, used of total
                    model: machine.modelData.memory ? ["chip", "fast"] : []
                    delegate: RowLayout {
                        required property string modelData
                        readonly property var mem: machine.modelData.memory[modelData]
                        visible: mem && mem[1] > 0
                        Layout.fillWidth: true
                        PlasmaComponents.Label {
                            text: modelData === "chip" ? "Chip" : "Fast"
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                        }
                        PlasmaComponents.ProgressBar {
                            Layout.fillWidth: true
                            from: 0
                            to: mem ? mem[1] : 1
                            value: mem ? mem[1] - mem[0] : 0
                        }
                        PlasmaComponents.Label {
                            text: mem ? root.kb(mem[0]) + " free" : ""
                            opacity: 0.7
                        }
                    }
                }

                PlasmaComponents.Label {
                    visible: !machine.modelData.memory
                    text: "Memory: taken over by the program"
                    opacity: 0.6
                }

                Repeater {                          // DF0: and DF1: always, DF2: / DF3: when they hold a disk
                    model: machine.modelData.drives
                    delegate: RowLayout {
                        required property var modelData
                        required property int index
                        visible: index < 2 || modelData !== ""
                        Layout.fillWidth: true
                        PlasmaComponents.Label {
                            text: "DF" + index + ":"
                            font.family: "monospace"
                        }
                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: modelData ? modelData.split("/").pop() : "(empty)"
                            opacity: modelData ? 1.0 : 0.6
                            elide: Text.ElideMiddle
                        }
                        PlasmaComponents.ToolButton {
                            icon.name: "go-previous"
                            enabled: machine.modelData.swapper.length > 1
                            PlasmaComponents.ToolTip { text: "Previous disk" }
                            onClicked: root.run("--pid " + machine.modelData.pid + " --unit " + index + " --swap --prev")
                        }
                        PlasmaComponents.ToolButton {
                            icon.name: "go-next"
                            enabled: machine.modelData.swapper.length > 1
                            PlasmaComponents.ToolTip { text: "Next disk" }
                            onClicked: root.run("--pid " + machine.modelData.pid + " --unit " + index + " --swap")
                        }
                        PlasmaComponents.ToolButton {
                            icon.name: "media-eject"
                            enabled: modelData !== ""
                            PlasmaComponents.ToolTip { text: "Eject" }
                            onClicked: root.run("--pid " + machine.modelData.pid + " --unit " + index + " --eject")
                        }
                        PlasmaComponents.ToolButton {
                            icon.name: "document-open"
                            PlasmaComponents.ToolTip { text: "Insert a disk…" }
                            onClicked: {
                                diskDialog.pid = machine.modelData.pid
                                diskDialog.unit = index
                                diskDialog.open()
                            }
                        }
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
