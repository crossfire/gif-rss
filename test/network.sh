#!/bin/sh
# Build the test network:
#
#   jail "lan"                    host                       jail "br"
#   192.168.50.2 --- epair1 --- pf NAT, gif0 --- epair2 --- gif0, 198.51.100.1-4
#                               (gif_rss)       (IPv6)
cd "$(dirname "$0")"

# Remove what an earlier run left behind.
kldload -n if_epair pf
pfctl -q -d 2>/dev/null
jail -r lan br 2>/dev/null
sleep 1
for i in epair1a epair2a; do
	ifconfig $i destroy 2>/dev/null
done

set -e
sysctl -q net.inet.ip.forwarding=1 net.inet6.ip6.forwarding=1
sysctl -q net.inet6.ip6.dad_count=0 net.inet.ip.intr_queue_maxlen=4096
ifconfig epair1 create
ifconfig epair2 create
jail -c name=lan persist vnet allow.raw_sockets path=/
jail -c name=br persist vnet allow.raw_sockets path=/
ifconfig epair1b vnet lan
ifconfig epair2b vnet br

# lan side
ifconfig epair1a inet 192.168.50.1/24 up
jexec lan ifconfig lo0 inet 127.0.0.1/8 up
jexec lan ifconfig epair1b inet 192.168.50.2/24 up
jexec lan route -q add default 192.168.50.1

# tunnel, host end
ifconfig epair2a inet6 2001:db8::1/64 no_dad up
./tunnel.sh

# tunnel, far end
jexec br ifconfig lo0 inet 127.0.0.1/8 up
jexec br ifconfig epair2b inet6 2001:db8::2/64 no_dad up
jexec br ifconfig gif0 create
jexec br ifconfig gif0 inet6 tunnel 2001:db8::2 2001:db8::1 mtu 1460
jexec br ifconfig gif0 inet 192.0.0.1 203.0.113.9 netmask 255.255.255.255 up
jexec br ifconfig gif0 noclamp
for n in 1 2 3 4; do
	jexec br ifconfig lo0 inet 198.51.100.$n/32 alias
done

pfctl -q -f pf.conf
pfctl -q -e
jexec lan ping -q -c 2 -t 5 198.51.100.1
