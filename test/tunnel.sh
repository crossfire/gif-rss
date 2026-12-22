#!/bin/sh
# Create gif0 on the host, replacing an existing one.
ifconfig gif0 destroy 2>/dev/null
set -e
ifconfig gif0 create
ifconfig gif0 inet6 tunnel 2001:db8::1 2001:db8::2 mtu 1460
ifconfig gif0 inet 203.0.113.9 192.0.0.1 netmask 255.255.255.255 up
ifconfig gif0 noclamp
route -q add 198.51.100.0/24 192.0.0.1
