# Shared by the monodot-* Ruby tool PKGBUILDs (sourced from their build()/package()).
# Installs the tool's gems with Bundler from the gem files makepkg already downloaded and
# verified (sha256, from the pinned Gemfile.lock's CHECKSUMS). Bundler runs frozen and
# --local: it cannot reach the network, change the lockfile, or pick another gem version.

# _vendored_bundle_install <app-dir>
_vendored_bundle_install() {
  local app=$1 g
  mkdir -p "$app/vendor/cache"
  for g in "${_gems[@]}"; do cp "$srcdir/$g" "$app/vendor/cache/"; done
  (
    cd "$app"
    export BUNDLE_USER_HOME="$srcdir/.bundle-home" BUNDLE_DISABLE_VERSION_CHECK=true
    bundle config set --local path vendor/bundle
    bundle config set --local frozen true
    bundle config set --local without test:development
    bundle config set --local version system          # never fetch another Bundler
    bundle config set --local disable_checksum_validation false
    bundle install --local --jobs "$(nproc)"
  )
}

# _vendored_bundle_tidy <installed-app-dir>: drop download caches and build leftovers
_vendored_bundle_tidy() {
  local app=$1
  rm -rf "$app/vendor/cache" "$app"/vendor/bundle/ruby/*/cache
  find "$app"/vendor/bundle/ruby/*/gems -path '*/ext/*' \( -name '*.o' -o -name 'Makefile' -o -name 'mkmf.log' \) -delete 2>/dev/null || true
  rm -f "$app"/vendor/bundle/ruby/*/extensions/*/*/*/{gem_make.out,mkmf.log}
}
