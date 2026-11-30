"""Daemon end-to-end over its socket (root container; run via tests/run-integration.sh)."""
import json
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FOCUS = os.path.join(HERE, "..")
root = tempfile.mkdtemp(prefix="focus-it-")
os.chmod(root, 0o755)
shutil.copytree(os.path.join(FOCUS, "data"), os.path.join(root, "usr/share/monodot-focus"))
os.makedirs(os.path.join(root, "etc"))
open(os.path.join(root, "etc/hosts"), "w").write("127.0.0.1 localhost\n")
os.makedirs("/usr/lib/monodot-focus", exist_ok=True)
if not os.path.exists("/usr/lib/monodot-focus/monodot_focus"):
    os.symlink(os.path.join(FOCUS, "lib/monodot_focus"), "/usr/lib/monodot-focus/monodot_focus")
sock = os.path.join(root, "focus.sock")
env = dict(os.environ, MONODOT_FOCUS_ROOT=root, MONODOT_FOCUS_SOCK=sock)
env.pop("ANTHROPIC_API_KEY", None)
uid = pwd.getpwnam("player").pw_uid
ok = True


def check(cond, what):
    global ok
    print(("PASS " if cond else "FAIL ") + what)
    ok &= bool(cond)


def as_player(*cmd, stdin=None):
    return subprocess.run(["setpriv", f"--reuid={uid}", f"--regid={uid}", "--clear-groups", *cmd],
                          env=env, capture_output=True, text=True, input=stdin)


log = open(os.path.join(root, "daemon.log"), "w")
d = subprocess.Popen([sys.executable, "-I", os.path.join(FOCUS, "bin/monodot-focusd")], env=env, stdout=log, stderr=log)
for _ in range(50):
    if os.path.exists(sock):
        break
    time.sleep(0.1)
cli = os.path.join(FOCUS, "bin/monodot-focus")

r = as_player(sys.executable, "-I", cli, "status", "--plain")
check(r.stdout.strip() == "off", f"status off ({r.stdout.strip()!r} {r.stderr.strip()})")
r = as_player(sys.executable, "-I", cli, "start", "20m")
check(r.returncode == 0 and "on" in r.stdout, f"player starts 20 min focus ({r.stdout.strip()} {r.stderr.strip()})")
r = as_player(sys.executable, "-I", cli, "stop")
check(r.returncode != 0 and "timer still running" in r.stderr, f"early stop refused ({r.stderr.strip()})")

# fake agent, as the player
agent = socket.socket(socket.AF_UNIX)
pid = os.fork()
if pid == 0:
    os.setgid(uid); os.setuid(uid)
    agent.connect(sock)
    f = agent.makefile("rwb")
    def send(o): f.write((json.dumps(o) + "\n").encode()); f.flush()
    send({"cmd": "agent"})
    victim = subprocess.Popen(["sleep", "300"])
    seen = []
    send({"cmd": "window", "app": "zenity", "title": "Funny cat compilation", "pid": victim.pid})
    time.sleep(1.5)   # like a real window switch; back-to-back events are coalesced to the newest
    send({"cmd": "window", "app": "firefox", "title": "Minecraft let's play #3 - YouTube — Mozilla Firefox",
          "pid": 1, "url": "https://www.youtube.com/watch?v=zz"})
    deadline = time.time() + 8
    agent.settimeout(0.5)
    while time.time() < deadline:
        try:
            line = f.readline()
        except (socket.timeout, OSError):
            continue
        if not line:
            break
        ev = json.loads(line)
        seen.append(ev)
        if ev.get("event") == "verify":
            send({"cmd": "verify_reply", "id": ev["id"], "ok": True})
    alive = victim.poll() is None
    json.dump({"events": seen, "victim_alive": alive}, open("/tmp/focus-agent.json", "w"))
    os._exit(0)
os.waitpid(pid, 0)
res = json.load(open("/tmp/focus-agent.json"))
kinds = [e.get("event") for e in res["events"]]
check(res["events"][0].get("event") == "state" and res["events"][0].get("active"), "agent gets focus state")
check(not res["victim_alive"], "unproductive app (zenity 'funny cat compilation') was closed")
notes = [e for e in res["events"] if e.get("event") == "notify"]
check(any("app closed" in n["summary"] for n in notes), "user notified about the closed app")
uinput = os.path.exists("/dev/uinput")
if uinput:
    check("verify" in kinds and any("tab closed" in n["summary"] for n in notes),
          "YouTube let's-play: daemon checked it's still in front, then closed the tab")
else:
    check(any("not productive" in n["summary"] for n in notes), "no /dev/uinput: warned instead of closing")

# window events from another user are ignored
r = subprocess.run([sys.executable, "-c", f"""
import socket, json
s = socket.socket(socket.AF_UNIX); s.connect({sock!r})
s.sendall(b'{{"cmd":"stop"}}\\n'); print(s.recv(4096).decode())"""], env=env, capture_output=True, text=True)
check('"active": false' in r.stdout, "root may end the session")
check(not os.path.exists(os.path.join(root, "etc/sudoers.d/zz-monodot-focus")), "locks removed after stop")
d.terminate()
log.close()
print(open(os.path.join(root, "daemon.log")).read()[-1500:])
sys.exit(0 if ok else 1)
