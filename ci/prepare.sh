#!/bin/sh
# Runs in the VM: update the base system to the wanted FreeBSD kernel. A reboot must follow.
# usage: prepare.sh KERNEL   (such as: prepare.sh 15.2p1)
set -eu
export ASSUME_ALWAYS_YES=yes
mkdir -p /usr/local/etc/pkg/repos
echo 'FreeBSD-base: { enabled: yes }' > /usr/local/etc/pkg/repos/FreeBSD-base.conf
pkg install -q -r FreeBSD-ports python3 uv
pkg upgrade -q -r FreeBSD-base
pkg install -q -r FreeBSD-base FreeBSD-src-sys
for p in FreeBSD-kernel-generic FreeBSD-src-sys; do
	v=$(pkg query %v $p)
	[ "$v" = "$1" ] || { echo "ERROR: $p is $v, expected $1"; exit 1; }
done
printf 'net.isr.maxthreads="4"\nnet.isr.bindthreads="1"\n' >> /boot/loader.conf
