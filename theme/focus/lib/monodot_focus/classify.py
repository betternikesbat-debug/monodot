"""Decide whether the active window is productive.

Order: hard rules (free, instant) -> AI judge (Claude, only for ambiguous cases, cached)
-> keyword fallback when no AI is configured or it fails. Uncertain = allow, except on
YouTube, where the policy is "education only" and uncertain = block.
"""
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from urllib.parse import urlsplit, parse_qs

from .core import read_list

log = logging.getLogger("monodot-focus")

BROWSERS = {"firefox", "org.mozilla.firefox", "firefox-esr"}
PRODUCTIVE_APPS = {
    "konsole", "org.kde.konsole", "kate", "org.kde.kate", "kwrite", "org.kde.kwrite",
    "dolphin", "org.kde.dolphin", "okular", "org.kde.okular", "ark", "org.kde.ark",
    "systemsettings", "org.kde.systemsettings", "spectacle", "org.kde.spectacle",
    "plasmashell", "org.kde.plasmashell", "kdialog", "org.kde.kdialog", "krunner",
    "libreoffice", "soffice", "libreoffice-writer", "libreoffice-calc", "libreoffice-impress",
    "code", "code-oss", "codium", "jetbrains-idea", "jetbrains-pycharm", "gimp", "inkscape",
    "krita", "org.kde.krita", "blender", "org.kde.kdenlive", "obsidian", "thunderbird",
    "org.kde.kcalc", "kcalc", "anki", "zotero", "xournalpp", "com.github.xournalpp.xournalpp",
}
GAME_APPS = {"steam", "steamwebhelper", "lutris", "net.lutris.lutris", "heroic",
             "com.heroicgameslauncher.hgl", "retroarch", "gamescope", "minecraft-launcher",
             "prismlauncher", "org.prismlauncher.prismlauncher", "itch"}
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com"}

EDU_WORDS = re.compile(
    r"\b(tutorial|lecture|course|lesson|explained|explanation|how to|introduction to|intro to|"
    r"crash course|learn|learning|study|exam|revision|math(s|ematics)?|physics|chemistry|biology|"
    r"history of|programming|python|javascript|rust|linux|algorithm|calculus|algebra|grammar|"
    r"documentary|mit opencourseware|khan academy|3blue1brown|university|science|engineering)\b", re.I)
FUN_WORDS = re.compile(
    r"\b(let'?s play|gameplay|walkthrough|speedrun|funny|meme|prank|reaction|compilation|"
    r"highlights|trailer|music video|official video|lyrics|vlog|tiktok|#shorts|shorts|"
    r"stream(ing)? live|twitch|fortnite|minecraft|roblox|gta|valorant|league of legends|"
    r"asmr|unboxing|mukbang|gossip|celebrity)\b", re.I)


@dataclass(frozen=True)
class Verdict:
    action: str          # "allow" | "block"
    reason: str
    source: str          # "rule" | "ai" | "keywords"
    scope: str = "page"  # "page" | "site" (site = safe to block the whole domain)


def host_of(url: str | None) -> str:
    if not url:
        return ""
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _domain_match(host: str, domains: list[str]) -> str | None:
    for d in domains:
        if host == d or host.endswith("." + d):
            return d
    return None


BROWSER_SUFFIX = re.compile(r"\s+[—–-]\s+(Mozilla Firefox|Firefox)( Private Browsing)?\s*$")


def page_title(app: str, title: str) -> str:
    """'<page> — Mozilla Firefox' -> '<page>' for browsers; other titles unchanged."""
    return BROWSER_SUFFIX.sub("", title).strip() if (app or "").lower() in BROWSERS else title.strip()


def is_youtube(host: str, title: str) -> bool:
    return host in YOUTUBE_HOSTS or (not host and title.rstrip().endswith("- YouTube"))


def rules(app: str, title: str, url: str | None) -> Verdict | None:
    """Clear-cut cases. None means 'needs judgement'."""
    app = (app or "").lower()
    host = host_of(url)
    path = urlsplit(url).path if url else ""
    if app in GAME_APPS:
        return Verdict("block", f"{app} is a game launcher", "rule")
    if host:
        hit = _domain_match(host, read_list("game-domains.txt"))
        if hit:
            return Verdict("block", f"{hit} is a game site", "rule", "site")
        hit = _domain_match(host, read_list("bypass-domains.txt"))
        if hit:
            return Verdict("block", f"{hit} can be used to get around focus mode", "rule", "site")
        if host in YOUTUBE_HOSTS and path.startswith("/shorts"):
            return Verdict("block", "YouTube Shorts are blocked", "rule")
        if host in YOUTUBE_HOSTS and path.startswith(("/gaming", "/feed/trending", "/feed/explore")):
            return Verdict("block", "YouTube entertainment feeds are blocked", "rule")
        if host in YOUTUBE_HOSTS and path in ("", "/"):
            return Verdict("allow", "YouTube home: judged per video", "rule")
        if host in YOUTUBE_HOSTS and path.startswith(("/results", "/feed/subscriptions")):
            return Verdict("allow", "YouTube search", "rule")
    if app in PRODUCTIVE_APPS and app not in BROWSERS:
        return Verdict("allow", f"{app} is a work tool", "rule")
    if app in BROWSERS and not title.strip():
        return Verdict("allow", "empty tab", "rule")
    if app in BROWSERS and url and url.startswith(("about:", "file:///usr/share/monodot")):
        return Verdict("allow", "browser page", "rule")
    return None


def keywords(app: str, title: str, url: str | None) -> Verdict:
    """Fallback without AI. Weak by design: errs towards allowing, except on YouTube."""
    text = f"{title} {url or ''}"
    if is_youtube(host_of(url), title):
        if FUN_WORDS.search(text):
            return Verdict("block", "YouTube video looks like entertainment", "keywords")
        if EDU_WORDS.search(text):
            return Verdict("allow", "YouTube video looks educational", "keywords")
        return Verdict("block", "YouTube is for education only and this video isn't clearly educational", "keywords")
    if FUN_WORDS.search(text):
        return Verdict("block", "looks like entertainment", "keywords")
    return Verdict("allow", "no sign of entertainment", "keywords")


# ------------------------------------------------------------------ AI judge
SYSTEM_PROMPT = """You decide, for a focus-mode program on a Linux computer, whether the window the user
is looking at supports work or study. You see the application, the window title and, for the
browser, the page address. Reply with the JSON object only.

Block entertainment: games and browser games, entertainment video and streaming, social media feeds,
memes, sports highlights, celebrity news, shopping for fun, music videos.

YouTube is allowed only for clearly educational videos: lectures, tutorials, courses, explanations of
science, maths, programming, languages or history, and documentaries made to teach. Block every other
YouTube video, including music, vlogs, gaming, comedy, reactions and shorts. When a YouTube video's
educational value is unclear, block it.

Outside YouTube, allow work tools, documentation, reference material, learning sites, email, news
read for research, and anything you are unsure about.

"scope" is "site" only when the whole website is entertainment (for example a game portal or a
streaming site); use "page" otherwise. Never use "site" for YouTube or for search engines."""

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["allow", "block"]},
        "scope": {"type": "string", "enum": ["page", "site"]},
        "reason": {"type": "string"},
    },
    "required": ["decision", "scope", "reason"],
    "additionalProperties": False,
}


def _privacy_url(url: str | None) -> str:
    """Send host + path only (and the video id for YouTube): no query strings, no tokens."""
    if not url:
        return ""
    try:
        u = urlsplit(url)
    except ValueError:
        return ""
    if u.scheme not in ("http", "https"):
        return u.scheme + ":"
    out = f"{u.scheme}://{u.hostname}{u.path}"
    if (u.hostname or "") in YOUTUBE_HOSTS and "v" in parse_qs(u.query):
        out += "?v=" + parse_qs(u.query)["v"][0]
    return out[:300]


class ClaudeJudge:
    """Claude via the official SDK. Enabled when an API key is configured for the daemon."""

    def __init__(self, model: str = "claude-opus-5-5", timeout: float = 20.0):
        import anthropic  # optional dependency; ImportError disables the AI judge
        self.anthropic = anthropic
        self.client = anthropic.Anthropic(timeout=timeout, max_retries=1)
        self.model = model

    def judge(self, app: str, title: str, url: str | None) -> Verdict | None:
        a = self.anthropic
        item = {"application": app[:80], "window_title": title[:300], "address": _privacy_url(url)}
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=1024,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": VERDICT_SCHEMA}},
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": json.dumps(item, ensure_ascii=False)}],
            )
        except a.AuthenticationError:
            log.error("AI judge: API key rejected; using keyword rules")
            return None
        except a.RateLimitError:
            log.warning("AI judge: rate limited; using keyword rules")
            return None
        except a.APIStatusError as e:
            log.warning("AI judge: API error %s; using keyword rules", e.status_code)
            return None
        except a.APIConnectionError:
            log.warning("AI judge: no connection; using keyword rules")
            return None
        if response.stop_reason == "refusal":
            return None
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        if data.get("decision") not in ("allow", "block"):
            return None
        scope = data.get("scope") if data.get("scope") in ("page", "site") else "page"
        return Verdict(data["decision"], str(data.get("reason", ""))[:200], "ai", scope)


class Classifier:
    def __init__(self, judge=None, cache_size: int = 2000):
        self.judge = judge
        self.cache: dict[tuple, tuple[float, Verdict]] = {}
        self.cache_size = cache_size

    @staticmethod
    def _key(app: str, title: str, url: str | None) -> tuple:
        return (app.lower(), title.strip(), _privacy_url(url))

    def classify(self, app: str, title: str, url: str | None = None) -> Verdict:
        title = page_title(app, title)
        v = rules(app, title, url)
        if v:
            return v
        key = self._key(app, title, url)
        hit = self.cache.get(key)
        if hit and time.time() - hit[0] < 6 * 3600:
            return hit[1]
        v = self.judge.judge(app, title, url) if self.judge else None
        if v is None:
            v = keywords(app, title, url)
        if len(self.cache) >= self.cache_size:
            self.cache.pop(next(iter(self.cache)))
        self.cache[key] = (time.time(), v)
        return v


def make_classifier(conf: dict) -> Classifier:
    judge = None
    if conf.get("ai", "claude") == "claude" and (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        try:
            judge = ClaudeJudge(model=conf.get("model", "claude-opus-5-5"))
        except ImportError:
            log.warning("python-anthropic not installed; AI judge off")
    log.info("classifier: %s", "Claude (%s) + rules" % judge.model if judge else "rules only (no API key)")
    return Classifier(judge)
