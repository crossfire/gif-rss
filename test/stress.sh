#!/bin/sh
# toggle the module and recreate the tunnel while traffic and malformed packets flow
cd /root/test; sh topo.sh >/dev/null 2>&1; pkill -f srv.py; jexec br python3 /root/test/srv.py & sleep 1.5
( for i in 1 2 3; do jexec lan python3 /root/test/cli.py tcp 32 ${1:-20000000}; done ) & T=$!
jexec br python3 /root/test/fuzz.py 60000 &
i=0; while kill -0 $T 2>/dev/null; do sysctl -q net.gif_rss.enable=$((i%2)) >/dev/null; i=$((i+1)); sleep 0.05; done; echo "toggles $i"
sysctl -q net.gif_rss.enable=1
jexec br python3 /root/test/fuzz.py 200000 & F=$!
jexec lan python3 /root/test/cli.py udp 24 1000 >/dev/null &
k=0; while kill -0 $F 2>/dev/null; do ifconfig gif0 destroy; ifconfig gif0 create; ifconfig gif0 inet6 tunnel 2001:db8::1 2001:db8::2; ifconfig gif0 inet 203.0.113.9 192.0.0.1 netmask 255.255.255.255 up; ifconfig gif0 noclamp; route -q add 198.51.100.0/24 192.0.0.1 2>/dev/null; k=$((k+1)); sleep 0.02; done; echo "gif recreated $k"
sleep 3; ./cpu.sh; jexec lan ping -q -c3 198.51.100.2 | tail -2
kldunload gif_rss; kldstat | grep gif_rss
pkill -f srv.py; netstat -m | head -3; vmstat -z | awk -F'[:,]' '/^mbuf/{print $1,"used",$4}'
