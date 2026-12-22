#!/bin/sh
# lan jail -- vm host (gateway: pf NAT + gif0) -- br jail (gif0 + servers)
kldload -n if_epair pf 2>/dev/null
pfctl -d 2>/dev/null; jail -r lan br 2>/dev/null; sleep 1
for i in gif0 epair1a epair2a; do ifconfig $i destroy 2>/dev/null; done
sysctl -q net.inet.ip.forwarding=1 net.inet6.ip6.forwarding=1 net.inet6.ip6.redirect=0 net.inet6.ip6.dad_count=0 net.inet.ip.intr_queue_maxlen=4096
ifconfig epair1 create >/dev/null; ifconfig epair2 create >/dev/null
for j in lan br; do jail -c name=$j persist vnet allow.raw_sockets path=/; done
ifconfig epair1b vnet lan; ifconfig epair2b vnet br
ifconfig epair1a inet 192.168.50.1/24 up; jexec lan ifconfig epair1b inet 192.168.50.2/24 up; jexec lan ifconfig lo0 127.0.0.1/8 up; jexec lan route -q add default 192.168.50.1
ifconfig epair2a inet6 2001:db8::1/64 no_dad up; jexec br sysctl -q net.inet6.ip6.dad_count=0
jexec br ifconfig epair2b inet6 2001:db8::2/64 no_dad up; jexec br ifconfig lo0 127.0.0.1/8 up
ifconfig gif0 create; ifconfig gif0 inet6 tunnel 2001:db8::1 2001:db8::2 mtu 1460; ifconfig gif0 inet 203.0.113.9 192.0.0.1 netmask 255.255.255.255 up
jexec br ifconfig gif0 create >/dev/null; jexec br ifconfig gif0 inet6 tunnel 2001:db8::2 2001:db8::1 mtu 1460; jexec br ifconfig gif0 inet 192.0.0.1 203.0.113.9 netmask 255.255.255.255 up
ifconfig gif0 noclamp; jexec br ifconfig gif0 noclamp
for a in 1 2 3 4; do jexec br ifconfig lo0 inet 198.51.100.$a/32 alias; done
route -q add 198.51.100.0/24 192.0.0.1
cat > /tmp/pf.conf <<P
set skip on lo0
scrub on gif0 max-mss 1420
binat on gif0 inet proto icmp from 192.168.50.2 to any -> 203.0.113.9
nat on gif0 inet proto { tcp udp } from 192.168.50.0/24 to any -> 203.0.113.9 map-e-portset 4/8/0x34
pass all keep state
P
pfctl -q -f /tmp/pf.conf; pfctl -q -e
jexec lan ping -c2 -t3 198.51.100.1 | tail -2
