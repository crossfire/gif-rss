#!/bin/sh
# Step 2 in the VM, after the reboot: build the module, test it, and copy it to OUTDIR.
#
# usage: build_and_test.sh OUTDIR
set -eu
cd "$(dirname "$0")/.."
outdir=$1

# The kernel file contains its own version string.
if ! grep -qaF "$(uname -v)" /boot/kernel/kernel; then
	echo "ERROR: the running kernel is not the installed one: $(uname -v)"
	exit 1
fi

echo "== Build on $(uname -v)"
make SYSDIR=/usr/src/sys

echo "== Test"
kldload ./gif_rss.ko
uv run --locked pytest -v

echo "== Result"
mkdir -p "$outdir"
cp gif_rss.ko "$outdir"
cd "$outdir"
uname -v > kernel-version.txt
sha256sum gif_rss.ko kernel-version.txt > SHA256SUMS
cat SHA256SUMS
