// Monodot default layout: floating centred dock + three widget tiles on the desktop.
var panel = new Panel;
panel.location = "bottom";
panel.height = 2 * Math.floor(gridUnit * 2.6 / 2);
panel.floating = true;
panel.lengthMode = "fit";
panel.alignment = "center";
panel.hiding = "dodgewindows";

var kickoff = panel.addWidget("org.kde.plasma.kickoff");
kickoff.currentConfigGroup = ["General"];
kickoff.writeConfig("icon", "monodot-start");

var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "applications:org.kde.dolphin.desktop",
    "applications:firefox.desktop",
    "applications:steam.desktop",
    "applications:com.heroicgameslauncher.hgl.desktop",
    "applications:net.lutris.Lutris.desktop",
    "applications:org.kde.konsole.desktop"
].join(","));

panel.addWidget("org.kde.plasma.marginsseparator");
panel.addWidget("org.kde.plasma.systemtray");
panel.addWidget("org.monodot.signal");
var clock = panel.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", false);
clock.writeConfig("use24hFormat", 2);

var desktops = desktopsForActivity(currentActivity());
for (var i = 0; i < desktops.length; i++) {
    var d = desktops[i];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/Monodot/");
    d.currentConfigGroup = ["General"];
    d.writeConfig("showToolbox", false);

    // tiles start right of the desktop-icon column
    var u = gridUnit, x0 = 10 * u;
    d.addWidget("org.monodot.dotclock", x0, 2 * u, 25 * u, 12 * u);
    d.addWidget("org.monodot.systile", x0, 15 * u, 17 * u, 14 * u);
    d.addWidget("org.monodot.gamedeck", x0 + 18 * u, 15 * u, 24 * u, 14 * u);
}
