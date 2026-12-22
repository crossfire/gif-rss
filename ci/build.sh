#!/bin/sh
# Runs in the VM after prepare.sh and a reboot: build the module, test it, write it to OUTDIR.
# usage: build.sh KERNEL OUTDIR
set -eu
cd "$(dirname "$0")/.."
v=$(pkg query %v FreeBSD-kernel-generic)
[ "$v" = "$1" ] || { echo "ERROR: kernel package is $v, expected $1"; exit 1; }
# The module must be built and tested on the installed kernel, not on the one before the update.
grep -qaF "$(uname -v)" /boot/kernel/kernel || { echo "ERROR: running another kernel: $(uname -v)"; exit 1; }
uname -v
work=$(mktemp -d)
cp Makefile gif_rss.c "$work"
make -C "$work" SYSDIR=/usr/src/sys
ln -sfn "$PWD/test" /root/test
kldload "$work/gif_rss.ko"
sh test/ci.sh
mkdir -p "$2"
cp "$work/gif_rss.ko" "$2/"
uname -v > "$2/kernel-version.txt"
(cd "$2" && sha256sum gif_rss.ko kernel-version.txt > SHA256SUMS && cat SHA256SUMS)
