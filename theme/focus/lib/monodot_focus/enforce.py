"""Process blocking, Firefox active-tab lookup, and tab closing (root)."""
import glob
import json
import logging
import os
import re
import signal

from .core import read_list

log = logging.getLogger("monodot-focus")
PROC = os.environ.get("MONODOT_FOCUS_PROC", "/proc")
BROWSER_COMMS = {"firefox", "firefox-bin", "firefox-esr"}
# The only browser binaries allowed during focus: the system Firefox, which obeys /etc/firefox/policies.
# Tor Browser, tarball/AppImage/Flatpak Firefox builds and forks run from elsewhere and are killed.
SYSTEM_FIREFOX = ("/usr/lib/firefox/",)


def proc_exe(pid: int) -> str:
    try:
        return os.readlink(f"{PROC}/{pid}/exe")
    except OSError:
        return ""


def _read(path: str, binary: bool = False):
    try:
        with open(path, "rb" if binary else "r") as f:
            return f.read()
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return None


def proc_uid(pid: int) -> int | None:
    status = _read(f"{PROC}/{pid}/status")
    if not status:
        return None
    m = re.search(r"^Uid:\s+(\d+)", status, re.M)
    return int(m.group(1)) if m else None


def iter_procs(uid: int):
    """Yield (pid, comm, cmdline) for processes owned by uid."""
    for d in os.listdir(PROC):
        if not d.isdigit():
            continue
        pid = int(d)
        if proc_uid(pid) != uid:
            continue
        comm = (_read(f"{PROC}/{pid}/comm") or "").strip()
        raw = _read(f"{PROC}/{pid}/cmdline", binary=True) or b""
        yield pid, comm, raw.replace(b"\0", b" ").decode(errors="replace").strip()


class ProcessRules:
    def __init__(self):
        self.names = {n.lower() for n in read_list("blocked-processes.txt")}
        self.patterns = [p.lower() for p in read_list("blocked-cmdline.txt")]
        self.protect = {"monodot-focus-agent", "monodot-focusd", "systemd", "plasmashell",
                        "kwin_wayland", "sddm", "dbus-daemon", "dbus-broker"}

    def match(self, comm: str, cmdline: str, exe: str = "") -> str | None:
        c = comm.lower()
        if c in self.protect:
            return None
        if c in BROWSER_COMMS and exe and not exe.startswith(SYSTEM_FIREFOX):
            return f"browser outside the system Firefox ({exe})"
        if c in self.names:
            return comm
        low = cmdline.lower()
        for p in self.patterns:
            if p in low:
                return p
        return None


def sweep(uid: int, rules: ProcessRules) -> list[tuple[int, str, str]]:
    """Kill every blocked process of uid. Returns what was killed."""
    killed = []
    for pid, comm, cmdline in iter_procs(uid):
        why = rules.match(comm, cmdline, proc_exe(pid))
        if why:
            try:
                os.kill(pid, signal.SIGKILL)
                killed.append((pid, comm, why))
            except (ProcessLookupError, PermissionError):
                pass
    return killed


def kill_pid(pid: int, uid: int) -> bool:
    """Terminate one window's process, only if it belongs to the focus user."""
    if pid <= 1 or proc_uid(pid) != uid:
        return False
    comm = (_read(f"{PROC}/{pid}/comm") or "").strip()
    if comm in ProcessRules().protect:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def kill_browsers(uid: int) -> int:
    n = 0
    for pid, comm, _ in iter_procs(uid):
        if comm in BROWSER_COMMS:
            try:
                os.kill(pid, signal.SIGTERM)
                n += 1
            except (ProcessLookupError, PermissionError):
                pass
    return n


# --------------------------------------------------------- Firefox sessions
def read_mozlz4(path: str) -> dict | None:
    """Firefox's session file: b'mozLz40\\0' + uint32 size + an LZ4 block."""
    try:
        import lz4.block
    except ImportError:
        return None
    data = _read(path, binary=True)
    if not data or not data.startswith(b"mozLz40\0"):
        return None
    try:
        return json.loads(lz4.block.decompress(data[8:]))
    except (ValueError, lz4.block.LZ4BlockError):
        return None


def firefox_active_tabs(home: str) -> list[tuple[str, str]]:
    """(title, url) of the selected tab in each Firefox window, newest session file first."""
    files = glob.glob(os.path.join(home, ".mozilla/firefox/*/sessionstore-backups/recovery.jsonlz4"))
    files += glob.glob(os.path.join(home, ".config/mozilla/firefox/*/sessionstore-backups/recovery.jsonlz4"))
    files.sort(key=lambda f: os.path.getmtime(f) if os.path.exists(f) else 0, reverse=True)
    for f in files:
        session = read_mozlz4(f)
        if not session:
            continue
        out = []
        for win in session.get("windows", []):
            tabs = win.get("tabs", [])
            sel = win.get("selected", 1) - 1
            if not 0 <= sel < len(tabs):
                continue
            entries = tabs[sel].get("entries", [])
            idx = tabs[sel].get("index", len(entries)) - 1
            if 0 <= idx < len(entries):
                e = entries[idx]
                out.append((e.get("title", ""), e.get("url", "")))
        return out
    return []


def url_for_title(home: str, window_title: str) -> str | None:
    """Match a Firefox window caption ('<page title> — Mozilla Firefox') to its tab URL."""
    page = re.sub(r"\s+[—–-]\s+(Mozilla Firefox|Firefox)( Private Browsing)?$", "", window_title).strip()
    for title, url in firefox_active_tabs(home):
        if title and (title == page or page.startswith(title) or title.startswith(page)):
            return url
    return None


# ------------------------------------------------------------- tab closing
class Keyboard:
    """A virtual keyboard (uinput) to press Ctrl+W in the focused browser window."""

    def __init__(self):
        from evdev import UInput, ecodes as e
        self.e = e
        self.ui = UInput({e.EV_KEY: [e.KEY_LEFTCTRL, e.KEY_W]}, name="monodot-focus-keyboard")

    def close_tab(self) -> None:
        e, ui = self.e, self.ui
        for key, val in ((e.KEY_LEFTCTRL, 1), (e.KEY_W, 1), (e.KEY_W, 0), (e.KEY_LEFTCTRL, 0)):
            ui.write(e.EV_KEY, key, val)
            ui.syn()
