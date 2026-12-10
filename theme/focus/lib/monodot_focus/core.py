"""monodot focus mode: state, locks and enforcement artifacts (runs as root).

Everything written here is reverted by Focus.revert(); a separate guard timer calls
Focus.tick() every minute, so an expired focus session is always unlocked even if
the daemon itself has died.
"""
import hashlib
import hmac
import json
import logging
import os
import pwd
import re
import secrets
import shutil
import subprocess
import tempfile
import time

log = logging.getLogger("monodot-focus")

# Test hook: prefix for every system path (never set in production).
ROOT = os.environ.get("MONODOT_FOCUS_ROOT", "/")


def P(path: str) -> str:
    return os.path.join(ROOT, path.lstrip("/"))


STATE_FILE = "/var/lib/monodot-focus/state.json"
FIREFOX_POLICY = "/etc/firefox/policies/policies.json"
FIREFOX_BACKUP = "/var/lib/monodot-focus/firefox-policies.orig.json"
SUDOERS = "/etc/sudoers.d/zz-monodot-focus"
POLKIT = "/etc/polkit-1/rules.d/10-monodot-focus.rules"
HOSTS = "/etc/hosts"
ANON_MARKER = "/run/monodot-anon/on"     # monodot-anon: all traffic through Tor
DATA = "/usr/share/monodot-focus"
MARK_BEGIN = "# >>> monodot focus (managed while focus mode is on) >>>"
MARK_END = "# <<< monodot focus <<<"

MIN_MINUTES = 5
MAX_HOURS = 12            # hard cap, also for PIN sessions: nobody gets locked out for good
PIN_MAX_TRIES = 5
PIN_LOCKOUT_S = 300
USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def read_list(name: str) -> list[str]:
    """One entry per line from /usr/share/monodot-focus/<name>; '#' starts a comment."""
    try:
        with open(P(f"{DATA}/{name}")) as f:
            return [ln.split("#", 1)[0].strip() for ln in f if ln.split("#", 1)[0].strip()]
    except FileNotFoundError:
        return []


def atomic_write(path: str, text: str, mode: int = 0o644) -> None:
    path = P(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".monodot-")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def hash_pin(pin: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200_000).hex()


class FocusError(Exception):
    pass


class Focus:
    def __init__(self):
        self.state = self._load()

    # ---------------------------------------------------------------- state
    def _load(self) -> dict:
        try:
            with open(P(STATE_FILE)) as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {"active": False}

    def _save(self) -> None:
        atomic_write(STATE_FILE, json.dumps(self.state, indent=1), 0o600)

    @property
    def active(self) -> bool:
        return bool(self.state.get("active"))

    def remaining(self) -> int:
        return max(0, int(self.state.get("until", 0) - time.time())) if self.active else 0

    def status(self) -> dict:
        return {
            "active": self.active,
            "user": self.state.get("user"),
            "mode": self.state.get("mode"),
            "remaining": self.remaining(),
            "blocked_domains": len(self.state.get("ai_domains", [])),
        }

    # ------------------------------------------------------------- lifecycle
    def start(self, uid: int, minutes: int, pin: str | None = None, user: str | None = None) -> dict:
        if self.active:
            raise FocusError("focus mode is already on")
        if os.path.exists(P(ANON_MARKER)):  # its Tor runs as 'tor', out of focus mode's reach
            raise FocusError("anonymous mode is on and sends everything through Tor; turn it off first")
        if uid != 0 and user is not None:
            raise FocusError("only root can start focus mode for another user")
        name = user or pwd.getpwuid(uid).pw_name
        if not USER_RE.match(name):
            raise FocusError("invalid user name")
        target = pwd.getpwnam(name)
        if target.pw_uid == 0:
            raise FocusError("focus mode is for normal users, not root")
        if not MIN_MINUTES <= minutes <= MAX_HOURS * 60:
            raise FocusError(f"duration must be {MIN_MINUTES} min to {MAX_HOURS} h")
        if pin is not None and not re.fullmatch(r"\d{4,12}", pin):
            raise FocusError("PIN must be 4-12 digits")
        now = time.time()
        self.state = {
            "active": True, "user": name, "uid": target.pw_uid,
            "mode": "pin" if pin else "timer",
            "started": now, "until": now + minutes * 60,
            "ai_domains": [], "pin_fails": 0, "pin_locked_until": 0,
        }
        if pin:
            salt = secrets.token_bytes(16)
            self.state["pin_salt"] = salt.hex()
            self.state["pin_hash"] = hash_pin(pin, salt)
        self._save()
        self.apply()
        log.info("focus on for %s, %d min, mode %s", name, minutes, self.state["mode"])
        return self.status()

    def stop(self, uid: int, pin: str | None = None) -> dict:
        if not self.active:
            return self.status()
        if uid != 0:
            if self.state["mode"] == "timer":
                left = self.remaining()
                if left > 0:
                    raise FocusError(f"timer still running: {left // 60} min {left % 60} s left")
            else:
                if time.time() < self.state.get("pin_locked_until", 0):
                    raise FocusError("too many wrong PINs, try again in a few minutes")
                salt = bytes.fromhex(self.state["pin_salt"])
                if not pin or not hmac.compare_digest(hash_pin(pin, salt), self.state["pin_hash"]):
                    self.state["pin_fails"] = self.state.get("pin_fails", 0) + 1
                    if self.state["pin_fails"] >= PIN_MAX_TRIES:
                        self.state["pin_fails"] = 0
                        self.state["pin_locked_until"] = time.time() + PIN_LOCKOUT_S
                    self._save()
                    raise FocusError("wrong PIN")
        self.revert()
        self.state = {"active": False}
        self._save()
        log.info("focus off")
        return self.status()

    def tick(self) -> bool:
        """Expire finished sessions; re-assert locks if one went missing. True if state changed."""
        self.state = self._load()
        if not self.active:
            # crash safety: no session but leftovers on disk -> clean them
            if any(os.path.exists(P(p)) for p in (SUDOERS, POLKIT)):
                self.revert()
                return True
            return False
        if time.time() >= self.state.get("until", 0):
            log.info("focus session ended (time)")
            self.revert()
            self.state = {"active": False}
            self._save()
            return True
        if not os.path.exists(P(SUDOERS)) or not os.path.exists(P(POLKIT)):
            self.apply()
        return False

    def add_domain(self, domain: str) -> bool:
        domain = domain.lower().strip(".")
        if not self.active or not re.fullmatch(r"[a-z0-9.-]{3,253}", domain):
            return False
        if any(domain == d or domain.endswith("." + d) for d in read_list("never-block.txt")):
            return False
        if domain in self.state["ai_domains"]:
            return False
        self.state["ai_domains"].append(domain)
        self._save()
        self._write_hosts()
        return True

    # ------------------------------------------------------------ artifacts
    def apply(self) -> None:
        user = self.state["user"]
        self._write_firefox_policy()
        self._write_sudoers(user)
        atomic_write(POLKIT, POLKIT_RULE.replace("@USER@", user), 0o644)
        self._write_hosts()

    def revert(self) -> None:
        for path in (SUDOERS, POLKIT):
            try:
                os.unlink(P(path))
            except FileNotFoundError:
                pass
        if os.path.exists(P(FIREFOX_BACKUP)):
            os.makedirs(os.path.dirname(P(FIREFOX_POLICY)), exist_ok=True)
            shutil.move(P(FIREFOX_BACKUP), P(FIREFOX_POLICY))
        else:
            try:
                os.unlink(P(FIREFOX_POLICY))
            except FileNotFoundError:
                pass
        self._write_hosts(clear=True)

    def _write_sudoers(self, user: str) -> None:
        # Last matching sudoers rule wins: "zz-" sorts after the %wheel rule and denies everything.
        text = f"# monodot focus mode: no admin rights until the session ends\n{user} ALL=(ALL:ALL) !ALL\n"
        visudo = shutil.which("visudo")
        if visudo and ROOT == "/":
            with tempfile.NamedTemporaryFile("w", delete=False) as t:
                t.write(text)
            try:
                if subprocess.run([visudo, "-cqf", t.name]).returncode != 0:
                    raise FocusError("generated sudoers rule failed visudo check")
            finally:
                os.unlink(t.name)
        atomic_write(SUDOERS, text, 0o440)

    def _write_firefox_policy(self) -> None:
        if os.path.exists(P(FIREFOX_POLICY)) and not os.path.exists(P(FIREFOX_BACKUP)):
            with open(P(FIREFOX_POLICY)) as f:
                current = f.read()
            if "monodot-focus" not in current:
                atomic_write(FIREFOX_BACKUP, current, 0o600)
        block = [f"*://*.{d}/*" for d in read_list("game-domains.txt") + read_list("bypass-domains.txt")]
        block += [f"*://{d}/*" for d in read_list("game-domains.txt") + read_list("bypass-domains.txt")]
        block += ["*://www.youtube.com/shorts/*", "*://m.youtube.com/shorts/*", "*://youtube.com/shorts/*"]
        policy = {
            "_comment": "monodot-focus: active focus session",
            "policies": {
                "DisablePrivateBrowsing": True,
                "DNSOverHTTPS": {"Enabled": False, "Locked": True},
                "Proxy": {"Mode": "none", "Locked": True},
                "InstallAddonsPermission": {"Default": False},
                "BlockAboutConfig": True,
                "BlockAboutProfiles": True,
                "DisableProfileRefresh": True,
                "WebsiteFilter": {"Block": sorted(set(block))},
                # lets the focus agent see the active tab's URL within ~3 s
                "Preferences": {"browser.sessionstore.interval": {"Value": 3000, "Status": "locked"}},
            },
        }
        atomic_write(FIREFOX_POLICY, json.dumps(policy, indent=1), 0o644)

    def _write_hosts(self, clear: bool = False) -> None:
        path = P(HOSTS)
        try:
            with open(path) as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            lines = []
        out, skip = [], False
        for ln in lines:
            if ln == MARK_BEGIN:
                skip = True
                continue
            if ln == MARK_END:
                skip = False
                continue
            if not skip:
                out.append(ln)
        if not clear and self.active:
            domains = read_list("game-domains.txt") + read_list("bypass-domains.txt") + self.state.get("ai_domains", [])
            out.append(MARK_BEGIN)
            for d in dict.fromkeys(domains):
                for name in (d, "www." + d) if not d.startswith("www.") else (d,):
                    out.append(f"0.0.0.0 {name}")
                    out.append(f"::      {name}")
            out.append(MARK_END)
        atomic_write(HOSTS, "\n".join(out) + "\n", 0o644)


POLKIT_RULE = """// monodot focus mode (managed): no admin actions for @USER@ while focus is on
polkit.addRule(function (action, subject) {
    if (subject.user != "@USER@") return polkit.Result.NOT_HANDLED;
    var id = action.id;
    var denied = ["org.freedesktop.policykit.exec", "org.freedesktop.systemd1.",
                  "org.freedesktop.packagekit.", "org.freedesktop.Flatpak.",
                  "org.freedesktop.timedate1.", "org.freedesktop.accounts.",
                  "org.freedesktop.hostname1.", "org.freedesktop.machine1.",
                  "org.kde.kcontrol.kcmclock.", "org.freedesktop.udisks2.encrypted-unlock-system"];
    for (var i = 0; i < denied.length; i++) {
        if (id == denied[i] || (denied[i].slice(-1) == "." && id.indexOf(denied[i]) == 0))
            return polkit.Result.NO;
    }
    return polkit.Result.NOT_HANDLED;
});
"""
