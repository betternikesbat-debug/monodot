#!/usr/bin/env python3
"""Turn a Gemfile.lock (with a CHECKSUMS section) into PKGBUILD source lines.

    vendor-gems.py <Gemfile.lock> <gem-file> [<gem-file> ...]

<gem-file> is a file name as Bundler downloads it, e.g. nokogiri-1.19.5-x86_64-linux-gnu.gem
(get the runtime set with a throwaway `bundle install` and `ls vendor/bundle/ruby/*/cache`).
Prints two bash arrays, _gems and _gem_sha256, to paste into a PKGBUILD. Every gem must have a
checksum in the lockfile, or this fails: makepkg then verifies each download against it.
Bundler itself is skipped (the packages run the system Bundler).
"""
import re
import sys


def main():
    lock, files = sys.argv[1], sys.argv[2:]
    if not files:
        sys.exit(__doc__)
    sums = {}
    for name, ver, sha in re.findall(r"^  (\S+) \(([^)]+)\) sha256=([0-9a-f]{64})$",
                                     open(lock).read(), re.M):
        sums[f"{name}-{ver}.gem"] = sha
    gems, missing = [], []
    for f in sorted(set(files)):
        if f.startswith("bundler-"):
            continue
        if f not in sums:
            missing.append(f)
        else:
            gems.append((f, sums[f]))
    if missing:
        sys.exit("no checksum in the lockfile for: " + " ".join(missing))
    print("_gems=(")
    for f, _ in gems:
        print(f"  '{f}'")
    print(")")
    print("_gem_sha256=(")
    for _, s in gems:
        print(f"  '{s}'")
    print(")")


if __name__ == "__main__":
    main()
