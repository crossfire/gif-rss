#!/usr/bin/env python3
"""Print the FreeBSD kernels that need a build, as a JSON list for the workflow matrix.

usage: detect.py MIN_RELEASE [ONLY_RELEASE]
env:   EXISTING_TAGS (newline separated), ALWAYS_LATEST=1 (also build the newest one)

A kernel is identified by the version of the FreeBSD-kernel-generic package, such as 15.2 or
15.2p1. It only changes when an update really contains a new kernel.
"""
import io, json, os, re, sys, tarfile, urllib.error, urllib.request

RELEASES = "https://download.freebsd.org/releases/VM-IMAGES/"
REPO = "https://pkg.freebsd.org/FreeBSD:{}:amd64/base_release_{}/packagesite.{}"
# One file for each VM image that vmactions/freebsd-vm@v1 supports.
IMAGE = "https://raw.githubusercontent.com/vmactions/freebsd-vm/v1/conf/{}.conf"


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def kernel_version(major, minor):
    raw = None
    for ext in ("pkg", "txz"):
        try:
            raw = get(REPO.format(major, minor, ext))
            break
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    if raw is None:
        return None
    if raw[:4] == b"\x28\xb5\x2f\xfd":  # zstd, which tarfile only reads since Python 3.14
        import subprocess
        raw = subprocess.run(["zstd", "-dc"], input=raw, stdout=subprocess.PIPE, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for line in t.extractfile("packagesite.yaml"):
            if b'"name":"FreeBSD-kernel-generic"' in line:
                return json.loads(line)["version"]
    return None


def has_image(release):
    try:
        get(IMAGE.format(release))
        return True
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return False


def main():
    key = lambda r: tuple(map(int, r.split(".")))
    minimum = key(sys.argv[1])
    only = sys.argv[2] if len(sys.argv) > 2 else ""
    version = open(os.path.join(os.path.dirname(__file__), "..", "VERSION")).read().strip()
    tags = set(os.environ.get("EXISTING_TAGS", "").split())
    listed = set(re.findall(r'href="(\d+\.\d+)-RELEASE/"', get(RELEASES).decode()))
    if not listed:
        sys.exit("no releases found at " + RELEASES)
    releases = sorted((r for r in listed if (r == only if only else key(r) >= minimum)), key=key)
    if not releases:
        sys.exit("no matching FreeBSD release")
    out = []
    for r in releases:
        k = kernel_version(*r.split("."))
        if k is None:
            print(f"{r}: no base packages yet, skipped", file=sys.stderr)
            continue
        if not re.fullmatch(re.escape(r) + r"[A-Za-z0-9._]*", k):
            sys.exit(f"{r}: unexpected kernel package version {k!r}")
        tag = f"v{version}-freebsd-{k}"
        new = tag not in tags
        print(f"{r}: kernel {k}, tag {tag}, {'new' if new else 'already released'}", file=sys.stderr)
        if new or only or (os.environ.get("ALWAYS_LATEST") == "1" and r == releases[-1]):
            if not has_image(r):
                print(f"{r}: not supported by vmactions/freebsd-vm yet, skipped", file=sys.stderr)
                continue
            out.append({"release": r, "kernel": k, "tag": tag, "publish": new})
    print(json.dumps(out))


main()
