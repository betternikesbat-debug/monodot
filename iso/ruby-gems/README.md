# Pinned Ruby gems for whatweb and cewl

whatweb and cewl (from BlackArch) are Ruby programs whose gems are not Arch packages.
Their own install scripts run `bundle install` as root against rubygems.org with nothing
pinned (whatweb's even deletes its lockfile first). The ISO build does not trust that:

- While packages install, the image has **no DNS**, so those scriptlets fail harmlessly
  (pacman treats a failed scriptlet as non-fatal) and download nothing.
- Afterwards `build-ruby-bundles.sh` (run by a pacman hook) gives the chroot a temporary
  resolver, copies **these** lockfiles in, and runs Bundler **frozen**. Every gem in each
  lockfile has a `CHECKSUMS` sha256, so Bundler refuses a gem that differs and refuses to
  add or change gems. The test and development groups are not installed.
- `iso/check-image.sh` fails the build unless the shipped lockfiles are byte-identical
  to these, Bundler is frozen, and the gems are present.

`Gemfile` here is the upstream Gemfile the lock was made for. If BlackArch ships a different
one, the build refuses to bundle that tool (and check-image fails) until it is re-pinned.

## Re-pinning (when a tool's Gemfile changes, or to take gem updates)

In a container with `ruby` and `ruby-bundler` installed and network access, copy the new
upstream `Gemfile` into `iso/ruby-gems/<tool>/`, then in that directory:

```bash
rm -f Gemfile.lock && bundle lock --add-platform x86_64-linux && bundle lock --add-checksums
```

Then cross-check every checksum against rubygems.org's API before committing:

```bash
python3 -I iso/ruby-gems/verify-checksums.py iso/ruby-gems/*/Gemfile.lock
```

Review the diff of `Gemfile.lock` like code: every new or changed gem is code that runs
as root at build time and inside the security tools.

## What this does not cover

On an **installed** system, `pacman -Syu` upgrading whatweb or cewl runs BlackArch's
scriptlet again, which re-resolves and installs gems from rubygems.org unpinned, as root.
Closing that requires monodot to repackage both tools with vendored gems.
