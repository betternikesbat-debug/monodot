# monodot

A Linux gaming distribution with a monochrome, dot-matrix, single-red-accent desktop: an original
design in the industrial-phone-UI school, not a copy of any vendor's assets. It is built on Arch Linux
with archiso, runs KDE Plasma 6 on Wayland, and ships Steam, Heroic (for GOG, Epic and Amazon),
Lutris, gamescope, MangoHud and GameMode.

## What's in the box

| layer        | choice                                                                              |
|--------------|-------------------------------------------------------------------------------------|
| base         | Arch Linux (rolling) + `[multilib]` for Steam's 32-bit libraries                    |
| kernel       | `linux` 7.x with the `ntsync` module loaded at boot (Wine 11 / Proton 11)             |
| graphics     | **AMD/Intel:** Mesa (RADV, ANV, radeonsi, iris) 64+32-bit, VA-API video (Mesa, `intel-media-driver`). **NVIDIA RTX 20 / GTX 16 and newer:** `nvidia-open` + 32-bit userspace, VA-API (`libva-nvidia-driver`), `prime-run` for hybrid laptops. **Older NVIDIA:** nouveau + NVK via a boot-menu entry |
| desktop      | KDE Plasma 6.8 on Wayland; SDDM login on a Wayland greeter                          |
| Steam        | native `steam` package (Proton picked per game in Steam)                            |
| GOG          | **Heroic** Flatpak, preinstalled. GOG has not released a Linux Galaxy client; one is announced for 2027 |
| other stores | Lutris (Battle.net, EA, Ubisoft, emulators)                                         |
| tuning       | gamescope, MangoHud (themed), GameMode, zram swap (zstd), split-lock penalty off, `vm.max_map_count` raised, Baloo file indexing off |
| wheels       | Logitech **G920** and G923 (Xbox), G29, G27, G25 and other older Logitech wheels, plus USB PID wheels such as Moza, with force feedback from the kernel's own drivers. **Thrustmaster** T300RS, T248 and T150 through bundled DKMS drivers. The G920/G923 is switched from Xbox to PC mode when plugged in |
| security     | 131 documented pentest/defensive tools across 16 topics (a plain-text guide per topic + a how-to page per tool, via an editor or `monodot-sec`), plus the Arch/BlackArch equivalents of Kali's default tool set. Authorised use only |
| anonymity    | **Anonymous mode** (`monodot-anon`, or the menu entry): all traffic through Tor with a firewall kill switch, random MAC, no DHCP hostname. Off at boot. Tor Browser launcher included |
| apps         | Spotify (`spotify-launcher`), Flatpak with its System Settings permissions page, and a **Claude** menu entry that downloads Anthropic's official Claude Desktop (Linux beta) on first use, after checking Anthropic's signature |

## The design (see `DESIGN.md`)

- Colours: true black, white, greys, and **one** red (`#E4202C`).
- Type: **Doto Rounded** (OFL) for clocks and numerals, **Inter** for UI text.
- Signature: **the signal dot**. A red dot that lights only when something is live, such as GameMode being active.
- Widgets (Plasma 6 QML, in `theme/plasmoids/`):
  - `org.monodot.dotclock`: dot-matrix clock tile with a blinking red colon.
  - `org.monodot.systile`: CPU, memory and battery as dot meters; the last dot turns red when hot.
  - `org.monodot.gamedeck`: one-tap tiles for Steam, Big Picture, Heroic (GOG/Epic) and Lutris.
  - `org.monodot.signal`: the panel dot that turns red while GameMode is on. It is read over D-Bus and is steady, not animated, so it costs nothing mid-game.
- Login (SDDM), boot splash (Plymouth), KSplash, Konsole, MangoHud and wallpapers are all matched.

## Download

The ISO (about 9.4 GB) is attached to each [GitHub release](../../releases) in parts, because GitHub
limits each file to 2 GB. Releases are built by GitHub Actions: **Actions → build ISO → Run workflow**
(or push a `v*` tag), about an hour. Download **every** `.part` file and `SHA256SUMS` into one folder, then
(replace the date with the release's):

```bash
cat monodot-2026.12.03-x86_64.iso.part? > monodot-2026.12.03-x86_64.iso
```

```bash
sha256sum -c SHA256SUMS
```

Every line must say `OK`. On Windows, join all parts in order with `copy /b`, e.g.
`copy /b monodot.iso.part1+monodot.iso.part2+monodot.iso.part3+monodot.iso.part4+monodot.iso.part5 monodot.iso`
(the release notes print the exact command).

## Build

Requires Docker and about 25 GB of free disk. The builder container must run privileged, because archiso needs loop devices and root.

```bash
docker build -t monodot-builder builder/      # once
```

```bash
./build-iso.sh                                 # theme package -> archiso profile -> out/monodot-*.iso
```

To refresh the preinstalled Heroic Flatpak, delete `work/flatpak` and run the `flatpak install`
step from the build notes again. It downloads Heroic, the freedesktop 26.08 runtime and its 32-bit GL extensions.

## Install

1. Write the ISO to a USB stick (`dd`, Ventoy or Fedora Media Writer) and boot it with **UEFI**.
2. The live session logs in automatically. Double-click **Install Monodot** on the desktop.
3. The installer copies the live image to the chosen disk (offline, no download), creates your user, and installs systemd-boot.
   The USB stick you booted from (plain `dd`, Ventoy or copy-to-RAM) and any disk with something mounted are never offered.

## Gaming tips

- Steam → Settings → Compatibility → enable Steam Play for all titles.
- Launch options `gamemoderun mangohud %command%` light the signal dot and show the HUD.
- For GOG games use the **gog · epic** tile (Heroic) and log in to GOG there.
- Anti-cheat titles work only where the publisher has enabled Linux support. Check ProtonDB first.
- **Laptop with Intel/AMD + NVIDIA graphics:** games start on the integrated GPU. Add `prime-run`
  to the launch options (`prime-run gamemoderun %command%`) to use the NVIDIA GPU.

### Racing wheels (Logitech G920, Thrustmaster)

Plug in the wheel's power supply and USB; nothing to install. The wheel calibrates itself, and
games see it as a normal wheel with force feedback. To check it outside a game:

```bash
ls -l /dev/input/by-id/ | grep -i logitech   # shows the wheel's eventN number
fftest /dev/input/eventN                     # play force-feedback effects (hold the wheel)
```

**Thrustmaster:** set the T150 and T300RS switch to **PS3** before plugging in. A T300RS needs wheel
firmware 31 or later, which can only be updated from Windows.

If force feedback is missing in one Steam game, turn Steam Input off for that game
(Properties → Controller).

### Controllers and wheels keep the screen on

Plasma only counts the keyboard and mouse as activity. monodot also counts controllers and wheels, so the
screen does not dim, lock or sleep while you play. Stick drift is ignored, and once you stop, the normal
timeouts apply. To turn it off:

```bash
systemctl --user mask --now monodot-gamepad-awake
```

## Focus mode

Click **focus** on the Game Deck tile (or run `monodot-focus start 2h`). While it runs:

| what | how |
|---|---|
| no admin rights | `sudo`, `pkexec`/`run0`, systemd, package installs and clock changes are denied for your account |
| no incognito | Firefox policy: private browsing off, DNS-over-HTTPS and proxy locked, no new add-ons. Other browsers (Chrome, Brave, Flatpak/tarball Firefox, Tor Browser) are closed on sight |
| no Tor | Tor processes are killed; torproject.org, web proxies and Flathub are blocked |
| no games | Steam, Heroic, Lutris, Wine/Proton, emulators are killed; browser-game sites and game stores are blocked |
| YouTube for learning only | Shorts and the gaming/trending feeds are blocked; each video is judged and closed unless it's clearly educational |
| AI judge | the active window (app, title, and for Firefox the tab's address) is judged; non-work windows are closed, non-work tabs closed with Ctrl+W |

**Ending it.** A timer session can't be ended early. A PIN session (`--pin`) ends with the PIN, which is
meant to be held by someone else (a parent, a friend); 5 wrong PINs lock it for 5 minutes. Every session
ends after 12 hours at most, and an independent timer unlocks expired sessions even if the daemon dies.

**The AI judge** uses Claude when an API key is configured, and built-in rules otherwise:

```bash
sudo install -m600 /usr/share/monodot-focus/focus.env.example /etc/monodot/focus.env
```

```bash
sudoedit /etc/monodot/focus.env
```

```bash
sudo systemctl restart monodot-focusd
```

- Clear cases (Shorts, game sites, Steam, your editor) are decided by rules and never sent anywhere.
- Ambiguous ones send the **app name, window title and the page's host + path** (no query strings,
  except a YouTube video id) to the Claude API. Verdicts are cached for 6 hours.
- Model: `claude-opus-5-5` at low effort. Change `model` in `/etc/monodot/focus.conf`;
  `claude-haiku-5-5` costs about 40x less per check.
- Without a key the rules are much weaker: YouTube videos are allowed only when the title looks educational.

**Honest limits.** Anyone with physical access can boot a USB stick, and a determined user can rename
a game's executable. Focus mode is a strong commitment device, not a security boundary.

## Security tools

monodot ships a curated set of **131 penetration-testing and defensive tools** across 16
topics, with a plain-text guide for each topic and a separate how-to page for every tool,
plus seven background documents (ethics, methodology, lab setup, reporting, a glossary and
a learning path). Everything is a `.txt` file: open the **Security Guides** folder on the
desktop in Kate/KWrite, or browse the same content with the `monodot-sec` program. Core
tools come from Arch's repos; the rest from the [BlackArch](https://blackarch.org) repo,
which is added to the system so you can update them.

On top of that, the image carries the Arch/BlackArch equivalents of **Kali Linux's default
tool set** (`kali-linux-default`, about 210 tools; 103 packages beyond the curated set). Not
every Kali tool: Kali's full set is ~766 packages and ~20 GB, and about a third have no Arch
package. Install more on demand from BlackArch, e.g. `sudo pacman -S blackarch-<group>`.
Left out: autopsy (sleuthkit is installed), python2 (end of life), and empire (its install
script downloads code from PyPI).

> **Authorised testing only.** These tools are for your own systems, lab targets you own,
> and engagements you have *written* permission to test. Using them against systems you do
> not own or lack permission to test is illegal in most countries. Run `monodot-sec ethics`.

```bash
monodot-sec read start        # how the material is organised (read this first)
monodot-sec topics            # the 15 areas (osint, recon, web, ... defense)
monodot-sec guide recon       # a topic: concepts, workflow, defence, pitfalls, tools
monodot-sec tool nmap         # how to USE one tool, with example commands
monodot-sec search hash       # find a topic, tool or document by keyword
monodot-sec read methodology  # background docs: methodology, lab, reporting, glossary …
monodot-sec ethics            # the rules of the road
```

The split the brief asked for: **guides** (`/usr/share/monodot-sec/guides/<topic>.txt`)
explain each area — the mental model, the workflow, how defenders stop it, the common
pitfalls — and list its tools, but never how to run them; each tool's **instructions**
live in its own file (`/usr/share/monodot-sec/tools/<tool>.txt`), surfaced by
`monodot-sec tool <name>`. Everything is plain text, also copied to the **Security Guides**
folder on the desktop (`~/Desktop/Security Guides`). All of it is generated from one source, `theme/sec/gen_sec.py`,
and the build fails if any documented tool is missing from the ISO.

The 15 topics: **osint** (theHarvester, spiderfoot, recon-ng), **recon** (nmap, rustscan,
amass), **web** (ZAP, sqlmap, ffuf, nuclei, dalfox), **passwords** (hashcat, john, hydra,
seclists), **ad** (netexec, impacket, bloodhound-python, kerbrute, certipy), **wireless**
(aircrack-ng, wifite, kismet), **network** (wireshark, responder, bettercap), **exploitation**
(metasploit, impacket, searchsploit), **privesc** (linpeas/winpeas, pspy, lse), **reversing**
(ghidra, radare2, gdb, pwndbg), **ctf** (pwntools, RsaCtfTool, xortool), **mobile** (jadx,
frida, objection, adb), **forensics** (volatility3, sleuthkit, testdisk, yara), **stego**
(zsteg, stegseek, binwalk), **defense** (lynis, suricata, osquery, chainsaw, clamav).

Practise legally on scanme.nmap.org, HackTheBox, TryHackMe, the PortSwigger Academy,
OWASP Juice Shop, and the DVWA / Metasploitable VMs.

## Known limits

- The installer is UEFI-only and erases the whole disk; it does not dual-boot.
- **Secure Boot must be off.** The ISO and the installed systemd-boot are not signed.
- File search (Baloo) is off by default so it doesn't index game libraries; turn it on in System Settings → Search.
- **NVIDIA GTX 10-series and older** are not supported by NVIDIA's open driver. Pick **"monodot (older NVIDIA)"**
  in the boot menu: it uses the open-source nouveau/NVK driver, and the installer keeps that choice.
  The desktop works, but games run slowly. NVIDIA's legacy 580 driver, which would be faster, is not in Arch's official repos.
- **Racing wheels:** the Thrustmaster **TMX** has a driver but nothing switches it to full mode, and the **T500RS**
  has no force-feedback driver. TX, T128, T598, TS-PC and TS-XW support is experimental. Fanatec wheels are not covered.
  Linux 7.3 and 7.4 broke force feedback on the G920/G923; monodot bundles the upstream fix for those kernels.
  The Thrustmaster drivers are community-made and are rebuilt (DKMS) at every kernel update; a new kernel can
  break them until they are fixed upstream.
- Steam itself downloads about 300 MB on first launch, so it needs a network connection.
- **RAM:** 8 GB or more is comfortable. On the live USB everything you install lives in RAM until
  reboot: Claude Desktop takes about 700 MB once installed plus about 850 MB while it runs, so with
  4 GB or less use claude.ai in the browser. Installed to disk, it does not use RAM this way.
- The live ISO is large (~9.4 GB; use a 16 GB USB stick): Heroic's Flatpak runtimes plus the security tools
  (seclists wordlists, Ghidra, Metasploit, Burp Suite and the JVM tools such as ZAP and jadx are the biggest).
  It is a gaming **and** security distro; that is the cost.
- **DNS:** NetworkManager owns `/etc/resolv.conf` and writes the servers it is given; monodot
  does not run systemd-resolved. A one-shot `monodot-dns-heal` service restores the file
  before NetworkManager starts if it is ever missing, so name resolution works out of the box
  on both the live and installed systems.
- Security tools come partly from the BlackArch repo, which is rolling and occasionally ships
  a broken package; if a system update fails on one, it is usually transient.
- **WhatWeb, CeWL, Evil-WinRM and Certipy are built by monodot**, not taken from BlackArch:
  BlackArch's versions download unpinned gems or PyPI packages as root when they install.
  monodot's have every dependency pinned and checked at build time and install nothing from
  the network (see `pkg/README.md`). They do not get updates on an installed system, and the
  three Ruby tools need a rebuild if Arch moves to a new Ruby minor version.

## Licences

Theme code: GPL-3.0-or-later. Wallpapers: CC-BY-SA-4.0. Doto: SIL OFL 1.1 (`theme/licenses/OFL-Doto.txt`).
No proprietary fonts (Ndot, NType, Lettera) or third-party logos are included.
