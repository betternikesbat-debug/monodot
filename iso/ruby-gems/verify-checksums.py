# Cross-check every CHECKSUMS line of the given Gemfile.lock files against rubygems.org's API,
# and that every locked gem has a checksum.  usage: verify-checksums.py <Gemfile.lock>...
import json, re, sys, urllib.request
bad = n = 0
for lock in sys.argv[1:]:
    text = open(lock).read()
    specs = set(re.findall(r"^    (\S+) \(([^)]+)\)$", text, re.M))
    sums = dict(((m[0], m[1]), m[2]) for m in re.findall(r"^  (\S+) \(([^)]+)\) sha256=([0-9a-f]{64})$", text, re.M))
    nosum = specs - set(sums)
    if nosum: print(lock, "specs without checksum:", sorted(nosum)); bad += 1
    for (name, ver), sha in sorted(sums.items()):
        v, _, plat = ver.partition("-") if re.match(r"^[\d.]+-", ver) else (ver, "", "")
        url = f"https://rubygems.org/api/v2/rubygems/{name}/versions/{v}.json" + f"?platform={plat or 'ruby'}"
        try:
            api = json.load(urllib.request.urlopen(url, timeout=30)).get("sha")
        except Exception as e:
            api = f"error {e}"
        n += 1
        if api != sha:
            bad += 1; print("MISMATCH", lock.split("/")[-2], name, ver, sha[:12], "api:", str(api)[:20])
print(f"checked {n} checksums, problems: {bad}")
sys.exit(1 if bad else 0)
