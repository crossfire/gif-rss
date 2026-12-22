#!/bin/sh
# Step 1 in the VM: install the wanted kernel, its source and the test tools.
# The VM must be rebooted afterwards.
#
# usage: update_kernel.sh KERNEL   (such as 15.2p1)
set -eu
kernel=$1

export ASSUME_ALWAYS_YES=yes
mkdir -p /usr/local/etc/pkg/repos
echo 'FreeBSD-base: { enabled: yes }' > /usr/local/etc/pkg/repos/FreeBSD-base.conf

pkg install -q -r FreeBSD-ports python3 uv
pkg upgrade -q -r FreeBSD-base
pkg install -q -r FreeBSD-base FreeBSD-src-sys

# Several netisr threads, which the module needs to spread packets.
cat >> /boot/loader.conf <<EOF
net.isr.maxthreads="4"
net.isr.bindthreads="1"
EOF

for package in FreeBSD-kernel-generic FreeBSD-src-sys; do
	installed=$(pkg query %v $package)
	if [ "$installed" != "$kernel" ]; then
		echo "ERROR: $package is $installed, expected $kernel"
		exit 1
	fi
done
