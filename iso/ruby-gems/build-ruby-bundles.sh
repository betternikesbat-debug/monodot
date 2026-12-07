#!/bin/sh
# remove from airootfs! (build-time only: installed as /usr/local/bin/monodot-build-ruby-bundles,
# run by the 90-monodot-ruby-bundles pacman hook once every package is in place)
#
# Installs the Ruby gems for whatweb and cewl from monodot's PINNED lockfiles
# (iso/ruby-gems/<tool>/Gemfile.lock). Each lockfile has a CHECKSUMS section, and Bundler
# runs frozen, so it refuses any gem whose sha256 differs and any change to the gem set.
#
# DNS exists only inside this script. The image has no /etc/resolv.conf while packages
# install, so the packages' own scriptlets (which run an unpinned `bundle install` as root)
# fail harmlessly instead of fetching code. This script writes a temporary resolver, bundles,
# and always leaves the stock (empty) /etc/resolv.conf that NetworkManager fills in at boot.
PIN=/usr/local/share/monodot-build-gems
R=/etc/resolv.conf

restore_resolv() {
  rm -f "$R"
  install -m644 /usr/share/factory/etc/resolv.conf "$R" 2>/dev/null \
    || { printf '# Resolver configuration file.\n# See resolv.conf(5) for details.\n' > "$R"; chmod 644 "$R"; }
}
trap restore_resolv EXIT

rm -rf /root/.bundle                              # the mirror lock that blocked the scriptlets
rm -f "$R"
printf '# monodot-build-temp: deleted after package installation\nnameserver 1.1.1.1\nnameserver 9.9.9.9\n' > "$R"

for t in whatweb cewl; do
  d=/usr/share/$t
  [ -f "$d/Gemfile" ] || continue
  rm -rf "$d/vendor/bundle"                       # anything the package's own scriptlet left
  if ! cmp -s "$d/Gemfile" "$PIN/$t/Gemfile"; then
    echo "monodot: ERROR: $t's Gemfile changed upstream; re-pin iso/ruby-gems/$t (see its README). Not bundling."
    continue
  fi
  echo "monodot: bundling $t from the pinned, checksummed lockfile"
  install -m644 "$PIN/$t/Gemfile.lock" "$d/Gemfile.lock"
  if ! (cd "$d" && bundle config set --local path vendor/bundle \
                && bundle config set --local frozen true \
                && bundle config set --local without 'test development' \
                && bundle install --quiet); then
    echo "monodot: ERROR: pinned bundle install failed in $d"
    rm -rf "$d/vendor/bundle"                     # check-image.sh then fails the build
  fi
done

# build-only files, and Bundler's download caches, must not ship
rm -rf "$PIN" /usr/local/bin/monodot-build-ruby-bundles \
       /root/.bundle /root/.gem /root/.cache/bundler /root/.local/share/gem
exit 0
