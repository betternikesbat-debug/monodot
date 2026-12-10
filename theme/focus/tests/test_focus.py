"""Focus-mode tests. Run as root in a disposable Arch container (see tests/run.sh)."""
import importlib
import json
import os
import pwd
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
USER = "player"


def fresh_root() -> str:
    root = tempfile.mkdtemp(prefix="focus-root-")
    shutil.copytree(os.path.join(HERE, "..", "data"), os.path.join(root, "usr/share/monodot-focus"))
    os.makedirs(os.path.join(root, "etc"))
    with open(os.path.join(root, "etc/hosts"), "w") as f:
        f.write("127.0.0.1 localhost\n::1 localhost\n")
    return root


def load(root: str):
    os.environ["MONODOT_FOCUS_ROOT"] = root
    import monodot_focus.core as core
    import monodot_focus.classify as classify
    import monodot_focus.enforce as enforce
    importlib.reload(core)
    importlib.reload(classify)
    importlib.reload(enforce)
    return core, classify, enforce


class LocksTest(unittest.TestCase):
    def setUp(self):
        self.root = fresh_root()
        self.core, _, _ = load(self.root)
        self.uid = pwd.getpwnam(USER).pw_uid

    def p(self, path):
        return os.path.join(self.root, path.lstrip("/"))

    def test_timer_session_locks_and_unlocks(self):
        os.makedirs(self.p("/etc/firefox/policies"))
        with open(self.p(self.core.FIREFOX_POLICY), "w") as f:
            f.write('{"policies": {"Homepage": {"URL": "https://example.org"}}}')
        f = self.core.Focus()
        st = f.start(self.uid, 30)
        self.assertTrue(st["active"])
        self.assertGreater(st["remaining"], 29 * 60)
        sud = open(self.p(self.core.SUDOERS)).read()
        self.assertIn(f"{USER} ALL=(ALL:ALL) !ALL", sud)
        self.assertEqual(os.stat(self.p(self.core.SUDOERS)).st_mode & 0o777, 0o440)
        self.assertIn(f'"{USER}"', open(self.p(self.core.POLKIT)).read())
        pol = json.load(open(self.p(self.core.FIREFOX_POLICY)))["policies"]
        self.assertTrue(pol["DisablePrivateBrowsing"])
        self.assertFalse(pol["DNSOverHTTPS"]["Enabled"])
        self.assertIn("*://www.youtube.com/shorts/*", pol["WebsiteFilter"]["Block"])
        self.assertIn("*://*.poki.com/*", pol["WebsiteFilter"]["Block"])
        hosts = open(self.p("/etc/hosts")).read()
        self.assertIn("0.0.0.0 poki.com", hosts)
        self.assertIn("0.0.0.0 torproject.org", hosts)
        self.assertTrue(hosts.startswith("127.0.0.1 localhost"))
        # the user can't end a timer early
        with self.assertRaisesRegex(self.core.FocusError, "timer still running"):
            f.stop(self.uid)
        # ...but it expires by itself
        f.state["until"] = time.time() - 1
        f._save()
        self.assertTrue(self.core.Focus().tick())
        for path in (self.core.SUDOERS, self.core.POLKIT):
            self.assertFalse(os.path.exists(self.p(path)))
        self.assertIn("Homepage", open(self.p(self.core.FIREFOX_POLICY)).read(), "original policy restored")
        self.assertEqual(open(self.p("/etc/hosts")).read(), "127.0.0.1 localhost\n::1 localhost\n")

    def test_pin_session(self):
        f = self.core.Focus()
        f.start(self.uid, 60, pin="482913")
        with self.assertRaisesRegex(self.core.FocusError, "wrong PIN"):
            f.stop(self.uid, "000000")
        f.stop(self.uid, "482913")
        self.assertFalse(f.active)
        self.assertFalse(os.path.exists(self.p(self.core.SUDOERS)))

    def test_pin_lockout(self):
        f = self.core.Focus()
        f.start(self.uid, 60, pin="1234")
        for _ in range(5):
            with self.assertRaises(self.core.FocusError):
                f.stop(self.uid, "9999")
        with self.assertRaisesRegex(self.core.FocusError, "too many"):
            f.stop(self.uid, "1234")

    def test_root_can_always_stop(self):
        f = self.core.Focus()
        f.start(self.uid, 60)
        f.stop(0)
        self.assertFalse(f.active)

    def test_start_validation(self):
        f = self.core.Focus()
        with self.assertRaises(self.core.FocusError):
            f.start(self.uid, 2)                       # too short
        with self.assertRaises(self.core.FocusError):
            f.start(self.uid, 13 * 60)                 # over the 12 h cap
        with self.assertRaises(self.core.FocusError):
            f.start(0, 30)                             # not for root
        with self.assertRaises(self.core.FocusError):
            f.start(self.uid, 30, user="root")         # users can't target others
        with self.assertRaises(self.core.FocusError):
            f.start(self.uid, 30, pin="12ab")
        # anonymous mode's Tor runs as 'tor', out of reach: refuse while it is on
        os.makedirs(self.p("/run/monodot-anon"))
        open(self.p("/run/monodot-anon/on"), "w").close()
        with self.assertRaisesRegex(self.core.FocusError, "anonymous mode"):
            f.start(self.uid, 30)
        self.assertFalse(f.active)

    def test_guard_cleans_leftovers_without_session(self):
        os.makedirs(os.path.dirname(self.p(self.core.SUDOERS)), exist_ok=True)
        open(self.p(self.core.SUDOERS), "w").write("player ALL=(ALL:ALL) !ALL\n")
        self.assertTrue(self.core.Focus().tick())
        self.assertFalse(os.path.exists(self.p(self.core.SUDOERS)))

    def test_ai_domains(self):
        f = self.core.Focus()
        f.start(self.uid, 30)
        self.assertTrue(f.add_domain("netflix.com"))
        self.assertFalse(f.add_domain("wikipedia.org"), "never-block list")
        self.assertFalse(f.add_domain("en.wikipedia.org"))
        self.assertIn("0.0.0.0 netflix.com", open(self.p("/etc/hosts")).read())


class SudoTest(unittest.TestCase):
    """Real sudo on the container's real /etc: the focus rule must beat %wheel."""

    def test_deny_rule_wins(self):
        core, _, _ = load("/")
        run = lambda: subprocess.run(["su", USER, "-c", "sudo -n -l true"], capture_output=True, text=True)
        self.assertEqual(run().returncode, 0, "baseline: wheel member may sudo")
        core.Focus()._write_sudoers(USER)
        try:
            r = run()
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        finally:
            os.unlink(core.SUDOERS)
        self.assertEqual(run().returncode, 0, "unlocked again")


class ClassifierTest(unittest.TestCase):
    def setUp(self):
        _, self.c, _ = load(fresh_root())

    def v(self, app, title, url=None):
        return self.c.Classifier(None).classify(app, title, url)

    def test_rules(self):
        self.assertEqual(self.v("firefox", "x", "https://www.youtube.com/shorts/abc").action, "block")
        self.assertEqual(self.v("firefox", "Poki", "https://poki.com/en/g/subway").scope, "site")
        self.assertEqual(self.v("firefox", "Tor", "https://www.torproject.org/download/").action, "block")
        self.assertEqual(self.v("firefox", "YouTube", "https://www.youtube.com/").action, "allow")
        self.assertEqual(self.v("firefox", "Gaming", "https://www.youtube.com/gaming").action, "block")
        self.assertEqual(self.v("steam", "Steam").action, "block")
        self.assertEqual(self.v("org.kde.konsole", "funny prank compilation").action, "allow")

    def test_keyword_fallback(self):
        yt = "https://www.youtube.com/watch?v=x"
        self.assertEqual(self.v("firefox", "Calculus 1 - Lecture 3 - YouTube", yt).action, "allow")
        self.assertEqual(self.v("firefox", "Minecraft Let's Play #4 - YouTube", yt).action, "block")
        self.assertEqual(self.v("firefox", "My weekend - YouTube", yt).action, "block", "YouTube: unclear = block")
        self.assertEqual(self.v("firefox", "Rust book: ownership", "https://doc.rust-lang.org/book/").action, "allow")
        self.assertEqual(self.v("zenity", "funny cat compilation").action, "block")

    def test_browser_caption_suffix(self):
        # no URL yet (session file lags a few seconds): the caption alone must still mean YouTube
        self.assertEqual(self.v("firefox", "My weekend - YouTube — Mozilla Firefox").action, "block")
        self.assertEqual(self.v("firefox", "Organic chemistry lecture 2 - YouTube — Mozilla Firefox").action, "allow")
        self.assertEqual(self.c.page_title("konsole", "a — Mozilla Firefox"), "a — Mozilla Firefox")

    def test_privacy_url(self):
        p = self.c._privacy_url
        self.assertEqual(p("https://www.youtube.com/watch?v=abc&list=x&t=3"), "https://www.youtube.com/watch?v=abc")
        self.assertEqual(p("https://mail.example.com/inbox?token=secret"), "https://mail.example.com/inbox")
        self.assertEqual(p("file:///home/me/notes.txt"), "file:")


class ClaudeJudgeTest(unittest.TestCase):
    def setUp(self):
        _, self.c, _ = load(fresh_root())
        self.calls = []

    def judge_with(self, response):
        import anthropic
        j = self.c.ClaudeJudge.__new__(self.c.ClaudeJudge)
        j.anthropic, j.model = anthropic, "claude-opus-5-5"
        calls = self.calls

        class Msgs:
            def create(self, **kw):
                calls.append(kw)
                return response
        j.client = types.SimpleNamespace(beta=types.SimpleNamespace(messages=Msgs()))
        return j

    @staticmethod
    def resp(text, stop="end_turn"):
        return types.SimpleNamespace(stop_reason=stop, content=[
            types.SimpleNamespace(type="thinking", thinking=""), types.SimpleNamespace(type="text", text=text)])

    def test_request_shape_and_verdict(self):
        j = self.judge_with(self.resp('{"decision": "block", "scope": "page", "reason": "music video"}'))
        v = j.judge("firefox", "Song (Official Video) - YouTube", "https://www.youtube.com/watch?v=q&si=track")
        self.assertEqual((v.action, v.source, v.scope), ("block", "ai", "page"))
        kw = self.calls[0]
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertEqual(kw["output_config"]["effort"], "low")
        self.assertEqual(kw["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(kw["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", kw["betas"])
        self.assertNotIn("thinking", kw)
        sent = json.loads(kw["messages"][0]["content"])
        self.assertEqual(sent["address"], "https://www.youtube.com/watch?v=q", "query stripped except video id")

    def test_refusal_and_garbage_fall_back(self):
        self.assertIsNone(self.judge_with(self.resp("", "refusal")).judge("x", "y", None))
        self.assertIsNone(self.judge_with(self.resp("not json")).judge("x", "y", None))
        self.assertIsNone(self.judge_with(self.resp('{"decision": "maybe"}')).judge("x", "y", None))

    def test_classifier_uses_ai_and_caches(self):
        j = self.judge_with(self.resp('{"decision": "allow", "scope": "page", "reason": "lecture"}'))
        cl = self.c.Classifier(j)
        for _ in range(3):
            v = cl.classify("firefox", "Linear algebra, lecture 1 - YouTube", "https://www.youtube.com/watch?v=a")
        self.assertEqual((v.action, v.source), ("allow", "ai"))
        self.assertEqual(len(self.calls), 1, "cached after the first call")
        cl.classify("firefox", "x", "https://www.youtube.com/shorts/a")
        self.assertEqual(len(self.calls), 1, "rules never call the AI")


class EnforceTest(unittest.TestCase):
    def setUp(self):
        _, _, self.e = load(fresh_root())
        self.uid = pwd.getpwnam(USER).pw_uid
        self.tmp = tempfile.mkdtemp()
        os.chmod(self.tmp, 0o755)

    def spawn_as_user(self, name: str, *args) -> subprocess.Popen:
        exe = os.path.join(self.tmp, name)
        shutil.copy("/usr/bin/sleep", exe)
        return subprocess.Popen(["setpriv", f"--reuid={self.uid}", f"--regid={self.uid}", "--clear-groups",
                                 exe, "300", *args])

    def test_rules_match(self):
        r = self.e.ProcessRules()
        self.assertTrue(r.match("steam", ""))
        self.assertTrue(r.match("wine64-preloade", ""))
        self.assertTrue(r.match("bash", "/home/p/Games/setup.exe"))
        self.assertTrue(r.match("bwrap", "bwrap --args 42 com.valvesoftware.Steam"))
        self.assertTrue(r.match("firefox", "", "/home/p/tor-browser/Browser/firefox"), "Tor Browser")
        self.assertFalse(r.match("firefox", "", "/usr/lib/firefox/firefox"), "system Firefox stays")
        self.assertFalse(r.match("kate", "kate notes.md"))
        self.assertFalse(r.match("plasmashell", "plasmashell steam"))

    def test_sweep_kills_only_blocked_user_processes(self):
        game = self.spawn_as_user("steam")
        tool = self.spawn_as_user("kate")
        rootgame = subprocess.Popen([shutil.copy("/usr/bin/sleep", os.path.join(self.tmp, "lutris")), "300"])
        time.sleep(0.3)
        killed = self.e.sweep(self.uid, self.e.ProcessRules())
        self.assertIn(game.pid, [k[0] for k in killed])
        self.assertIsNotNone(game.wait(3))
        self.assertIsNone(tool.poll(), "kate keeps running")
        self.assertIsNone(rootgame.poll(), "other users' processes untouched")
        for p in (tool, rootgame):
            p.kill()

    def test_kill_pid_checks_owner(self):
        mine = self.spawn_as_user("zenity")
        other = subprocess.Popen(["sleep", "300"])
        time.sleep(0.2)
        self.assertFalse(self.e.kill_pid(other.pid, self.uid))
        self.assertTrue(self.e.kill_pid(mine.pid, self.uid))
        mine.wait(3)
        other.kill()

    def test_firefox_session_lookup(self):
        import lz4.block
        prof = os.path.join(self.tmp, ".mozilla/firefox/abc.default/sessionstore-backups")
        os.makedirs(prof)
        session = {"windows": [{"selected": 2, "tabs": [
            {"index": 1, "entries": [{"title": "Docs", "url": "https://docs.python.org/3/"}]},
            {"index": 2, "entries": [{"title": "Old", "url": "https://a.example/"},
                                     {"title": "Funny cats - YouTube", "url": "https://www.youtube.com/watch?v=c"}]}]}]}
        blob = json.dumps(session).encode()
        with open(os.path.join(prof, "recovery.jsonlz4"), "wb") as f:
            f.write(b"mozLz40\0" + lz4.block.compress(blob))
        self.assertEqual(self.e.firefox_active_tabs(self.tmp), [("Funny cats - YouTube", "https://www.youtube.com/watch?v=c")])
        self.assertEqual(self.e.url_for_title(self.tmp, "Funny cats - YouTube — Mozilla Firefox"),
                         "https://www.youtube.com/watch?v=c")
        self.assertIsNone(self.e.url_for_title(self.tmp, "Something else — Mozilla Firefox"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
