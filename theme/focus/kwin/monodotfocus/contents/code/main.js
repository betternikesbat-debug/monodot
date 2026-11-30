// monodot focus: tell the focus agent which window is in front and what its title says.
var watched = {};

function report(w) {
    if (!w) return;
    callDBus("org.monodot.FocusAgent", "/org/monodot/FocusAgent", "org.monodot.FocusAgent",
             "WindowChanged", String(w.caption || ""), String(w.resourceClass || ""), w.pid || 0);
}

function watch(w) {
    if (!w || watched[w.internalId]) return;
    watched[w.internalId] = true;
    w.captionChanged.connect(function () {
        if (workspace.activeWindow === w) report(w);
    });
    w.closed.connect(function () { delete watched[w.internalId]; });
}

workspace.windowActivated.connect(function (w) { watch(w); report(w); });
watch(workspace.activeWindow);
report(workspace.activeWindow);
