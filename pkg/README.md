# monodot packages

`./build-pkg.sh` (run by `./build-iso.sh`) builds every `pkg/*/PKGBUILD` into `repo/`, the local
pacman repo the ISO is built from.

| package | what |
|---|---|
| `monodot-theme` | desktop theme, installer, focus mode, security guides, DNS heal |
| `monodot-whatweb` | WhatWeb, with its Ruby gems bundled in |
| `monodot-cewl` | CeWL and FAB, with their Ruby gems bundled in |
| `monodot-evil-winrm` | Evil-WinRM, with its Ruby gems bundled in |
| `monodot-certipy` | Certipy, built on Arch's Python packages |
| `monodot-logitech-hidpp` | the kernel's Logitech driver with the upstream G920/G923 force-feedback fix (DKMS, Linux 7.3 and 7.4 only) |
| `monodot-thrustmaster` | Thrustmaster wheel drivers (hid-tmff2, hid-t150) as DKMS sources, pinned to commits |

## Why monodot builds these four tools itself

BlackArch packages them with install scripts that run `bundle install` (Ruby) or `pip install`
(Python) **as root, at install time**, fetching whatever versions rubygems.org or PyPI serve
that day, unpinned and unchecked. That code runs again on every upgrade. Certipy's also pulled
cryptography 42 wheels from PyPI, which carry their own older OpenSSL.

The monodot packages have **no install script**. Everything is downloaded when the package is
*built*, and makepkg verifies each download:

- the tool's source is a git checkout pinned to a full commit hash (`prepare()` checks `HEAD`);
- every gem is listed in the PKGBUILD with the sha256 from the tool's `Gemfile.lock`
  `CHECKSUMS` section, and Bundler installs from those files only (`--local`, frozen);
- Certipy uses Arch's signed Python packages, which link the system OpenSSL and update with pacman.

`check()` runs each tool's real entry point. `iso/check-image.sh` fails the ISO build if any
installed package has an install script that downloads code, or if one of these tools is not
the monodot build.

The wrappers in `/usr/bin` set `BUNDLE_GEMFILE` and run the tool from `/usr/share/<tool>`, so
the tool works from the user's own directory and writes its output there.

## Testing

```bash
pkg/test-packages.sh
```

Installs the four packages on a clean Arch container, then runs each tool **with no network**
as a normal user: WhatWeb fingerprints a local web server, CeWL builds a wordlist from it,
Evil-WinRM reaches its connection code (and MD4 for NTLM is available), and Certipy forges and
exports a certificate from a throwaway lab CA.

## Updating a Ruby tool

1. Pick the new upstream commit and set `_commit` and `pkgver` in the PKGBUILD.
2. Make a lockfile with checksums. In a checkout of that commit (in the builder container):
   ```bash
   bundle lock --add-checksums
   ```
   For WhatWeb, which ships no lockfile, use `pkg/monodot-whatweb/Gemfile`. Copy the resulting
   `Gemfile.lock` into the package directory.
3. List the gems actually installed for the runtime groups (a throwaway install):
   ```bash
   bundle config set --local path vendor/bundle
   bundle config set --local without 'test development'
   bundle install
   ls vendor/bundle/ruby/*/cache
   ```
4. Generate the source arrays and paste them over `_gems` and `_gem_sha256` in the PKGBUILD:
   ```bash
   python3 -I pkg/vendor-gems.py Gemfile.lock vendor/bundle/ruby/*/cache/*.gem
   ```
   It fails if a gem has no checksum in the lockfile.
5. Run `./build-pkg.sh` and `pkg/test-packages.sh`. Before releasing, check the gems for known
   vulnerabilities with `bundle-audit check --update` in the package's `src/<tool>` directory.

`pkg/monodot-ruby-common/vendored-bundle.sh` is the shared bundling helper. Each Ruby package
has a copy (makepkg needs its sources in the package directory); `build-pkg.sh` refuses to run
if a copy differs from the original, so edit the original and copy it over.

## Limits

- **No updates after install.** The installed system has no `[monodot]` repo (monodot does not
  host one), so these packages stay at the version on the ISO until you reinstall or build and
  `pacman -U` a newer one. pacman does not replace them with BlackArch's versions.
- **Ruby upgrades.** The bundled gems are installed for Ruby's current ABI (`3.4.0`). If Arch
  moves `ruby` to a new minor version, WhatWeb, CeWL and Evil-WinRM stop starting until they are
  rebuilt against it.
