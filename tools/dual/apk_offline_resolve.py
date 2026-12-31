#!/usr/bin/env python3
"""Resolve and download Alpine armv7 packages for offline installation on W70.

The W70's LTE link blocks external TCP/443, so packages are fetched on the host
from the Aliyun Alpine mirror, copied to the device, and installed from local
files with `apk add`.  The resolver uses the official APKINDEX metadata and the
rootfs's installed-package database; it only downloads (never modifies) the
device.  Package signatures are still verified by apk on the device.
"""
import argparse
import os
import re
import shutil
import sys
import urllib.request

MIRROR = "https://mirrors.aliyun.com/alpine"
RELEASE = "v3.25"
ARCH = "armv7"
REPOS = ["main", "community"]


def parse_blocks(text):
    blocks = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            fields.setdefault(k, []).append(v)
        if "P" in fields and "V" in fields:
            blocks.append(fields)
    return blocks


def verkey(v):
    out = []
    for part in re.split(r"(\d+|[A-Za-z]+)", v):
        if not part:
            continue
        out.append((0, int(part)) if part.isdigit() else (1, part))
    return tuple(out)


def dep_name(dep):
    dep = dep.strip()
    if not dep or dep.startswith("!"):
        return None
    # operators are >=, <=, =, >, <, ~; names themselves contain none of them
    name = re.split(r"[<>=~]", dep, 1)[0].strip()
    return name or None


def provide_name(prov):
    return prov.split("=", 1)[0]


def load_index(base):
    entries = []
    for repo in REPOS:
        path = os.path.join(base, repo, "APKINDEX")
        for fields in parse_blocks(open(path, encoding="utf-8").read()):
            entries.append((repo, fields))
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("packages", nargs="+")
    ap.add_argument("--index", default="apkindex", help="directory with main/APKINDEX and community/APKINDEX")
    ap.add_argument("--installed", default="apkindex/installed")
    ap.add_argument("--out", default="apk-bundle")
    ap.add_argument("--mirror", default=MIRROR)
    ap.add_argument("--release", default=RELEASE)
    ap.add_argument("--arch", default=ARCH)
    args = ap.parse_args()

    entries = load_index(args.index)

    # Choose one candidate per package name: main is preferred on ties.
    by_name = {}
    for repo, fields in entries:
        name = fields["P"][0]
        cand = (repo, fields)
        old = by_name.get(name)
        if old is None:
            by_name[name] = cand
            continue
        old_repo, old_fields = old
        nv, ov = verkey(fields["V"][0]), verkey(old_fields["V"][0])
        if nv > ov or (nv == ov and REPOS.index(repo) < REPOS.index(old_repo)):
            by_name[name] = cand

    providers = {}
    for name, (repo, fields) in by_name.items():
        provs = {name}
        for raw in fields.get("p", []):
            for item in raw.split():
                provs.add(provide_name(item))
        for prov in provs:
            providers.setdefault(prov, []).append((repo, fields))

    installed = set()
    installed_provides = set()
    for fields in parse_blocks(open(args.installed, encoding="utf-8").read()):
        name = fields["P"][0]
        installed.add(name)
        installed_provides.add(name)
        for raw in fields.get("p", []):
            for item in raw.split():
                installed_provides.add(provide_name(item))

    selected = {}
    errors = []
    wants = list(args.packages)

    def choose_provider(name):
        cands = providers.get(name)
        if not cands:
            # package names are also in providers, but be explicit
            if name in by_name:
                return by_name[name]
            return None
        # Prefer a candidate from main, then the newest version.
        main_cands = [c for c in cands if c[0] == "main"]
        pool = main_cands or cands
        pool = sorted(pool, key=lambda x: verkey(x[1]["V"][0]), reverse=True)
        return pool[0]

    def visit(name, chain):
        if name in installed or name in installed_provides:
            return
        if name in selected:
            return
        chosen = by_name.get(name)
        if chosen is None:
            chosen = choose_provider(name)
        if chosen is None:
            errors.append("missing provider for '{}' (from {})".format(name, " -> ".join(chain)))
            return
        repo, fields = chosen
        pname = fields["P"][0]
        if pname in installed or pname in selected:
            return
        selected[pname] = (repo, fields)
        for raw in fields.get("D", []):
            for dep in raw.split():
                dn = dep_name(dep)
                if dn is None or dn.startswith("/"):
                    continue
                if dn in installed or dn in installed_provides:
                    continue
                visit(dn, chain + [dn])

    for p in wants:
        if p in installed:
            print("already installed:", p)
            continue
        visit(p, [p])

    if errors:
        for e in errors:
            print("ERROR:", e, file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.out, exist_ok=True)
    manifest = []
    total = 0
    for pname in sorted(selected):
        repo, fields = selected[pname]
        version = fields["V"][0]
        size = int(fields["S"][0])
        filename = "{}-{}.apk".format(pname, version)
        url = "{}/{}/{}/{}/{}".format(args.mirror, args.release, repo, args.arch, filename)
        dest = os.path.join(args.out, filename)
        if not os.path.exists(dest) or os.path.getsize(dest) != size:
            print("downloading", filename, size)
            req = urllib.request.Request(url, headers={"User-Agent": "w70-offline-apk/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            os.replace(dest + ".part", dest)
        got = os.path.getsize(dest)
        if got != size:
            print("SIZE MISMATCH {} expected {} got {}".format(filename, size, got), file=sys.stderr)
            sys.exit(1)
        # For apk v2 packages, the index C: value is not a plain SHA1 of the
        # whole .apk (the file carries a signature stream).  Size is checked
        # here; authenticity is verified by apk-tools on the device against
        # /etc/apk/keys before installation.
        check = (fields.get("C", [""])[0])
        manifest.append({"name": pname, "version": version, "repo": repo, "size": size,
                         "url": url, "sha1_index": check})
        total += size
        print("  + {}-{} [{}] {} bytes".format(pname, version, repo, size))

    with open(os.path.join(args.out, "manifest.txt"), "w", encoding="utf-8") as f:
        f.write("requested: {}\n".format(" ".join(wants)))
        f.write("total compressed bytes: {}\n\n".format(total))
        for m in manifest:
            f.write("{}-{}  {}  {}  {}\n".format(m["name"], m["version"], m["repo"], m["size"], m["url"]))
    print("resolved {} packages, total {} bytes (~{:.1f} MiB) -> {}".format(
        len(manifest), total, total / 1048576.0, args.out))


if __name__ == "__main__":
    main()
