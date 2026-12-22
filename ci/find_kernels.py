#!/usr/bin/env python3
"""List the FreeBSD kernels that need a build, as a JSON matrix for the workflow.

Reads the tags of the existing releases from standard input, one per line.

A kernel is named after the version of its package, such as 15.2 or 15.2p1. An update without
a new kernel does not change that version, so it needs no build.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

RELEASES_URL = "https://download.freebsd.org/releases/VM-IMAGES/"
PACKAGES_URL = "https://pkg.freebsd.org/FreeBSD:{major}:amd64/base_release_{minor}/packagesite.pkg"
VM_CONFIG_URL = "https://raw.githubusercontent.com/vmactions/freebsd-vm/v1/conf/{release}.conf"
VERSION = (Path(__file__).parent.parent / "VERSION").read_text().strip()


def download(url):
    """Return the content, or None if it does not exist."""
    try:
        with urlopen(url, timeout=60) as response:
            return response.read()
    except HTTPError as error:
        if error.code == 404:
            return None
        raise


def log(message):
    print(message, file=sys.stderr)


def version_key(release):
    major, minor = release.split(".")
    return int(major), int(minor)


def list_releases():
    """All supported FreeBSD releases, oldest first."""
    page = download(RELEASES_URL).decode()
    releases = set(re.findall(r'href="(\d+\.\d+)-RELEASE/"', page))
    return sorted(releases, key=version_key)


def find_kernel(release):
    """The version of the newest kernel package for a release, or None."""
    major, minor = release.split(".")
    archive = download(PACKAGES_URL.format(major=major, minor=minor))
    if archive is None:
        return None
    extract = ["tar", "--zstd", "-xOf", "-", "packagesite.yaml"]
    packages = subprocess.run(extract, input=archive, stdout=subprocess.PIPE, check=True).stdout
    for line in packages.splitlines():
        package = json.loads(line)
        if package["name"] == "FreeBSD-kernel-generic":
            return package["version"]
    return None


def has_vm(release):
    return download(VM_CONFIG_URL.format(release=release)) is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--oldest", required=True, help="ignore FreeBSD releases before this one")
    parser.add_argument("--only", help="build this FreeBSD release, even if it is already released")
    parser.add_argument("--always-newest", action="store_true", help="build the newest one, even if it is already released")
    args = parser.parse_args()
    released_tags = sys.stdin.read().split()

    if args.only:
        releases = [r for r in list_releases() if r == args.only]
    else:
        releases = [r for r in list_releases() if version_key(r) >= version_key(args.oldest)]
    if not releases:
        sys.exit("no matching FreeBSD release found")

    builds = []
    for release in releases:
        kernel = find_kernel(release)
        if kernel is None or not has_vm(release):
            log(f"{release}: skipped, no kernel package or no VM yet")
            continue
        # The workflow puts this value into a shell command.
        if not re.fullmatch(r"[0-9.]+(p[0-9]+)?", kernel):
            sys.exit(f"unexpected kernel version: {kernel!r}")
        tag = f"v{VERSION}-freebsd-{kernel}"
        is_new = tag not in released_tags
        forced = args.only or (args.always_newest and release == releases[-1])
        log(f"{tag}: {'new' if is_new else 'already released'}")
        if is_new or forced:
            builds.append({"release": release, "kernel": kernel, "tag": tag, "publish": is_new})
    print(json.dumps(builds))


main()
