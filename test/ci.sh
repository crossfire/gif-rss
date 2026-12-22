#!/bin/sh
# pass/fail test for ci/build.sh; run as root in a throwaway VM with the module loaded
set -eu
cd /root/test
fail() { echo "FAIL: $*"; exit 1; }
queued() { netstat -Q | awk '$3=="ip" && $9>1000{n++} END{print n+0}'; }
c() { timeout 60 jexec lan python3 /root/test/cli.py "$@" || fail "$*"; }

[ "$(sysctl -n net.isr.numthreads)" -gt 1 ] || fail "only one netisr thread"
[ "$(sysctl -n net.gif_rss.enable)" = 1 ] || fail "module not enabled"
sh topo.sh
jexec br python3 /root/test/srv.py >/dev/null 2>&1 & sleep 2
c tcp 32 8000000
c udp 24 1000
c udp 12 8000
c udp 48 1001
./cpu.sh
[ "$(queued)" -gt 1 ] || fail "packets were not spread over the CPUs"

echo "malformed packets, toggling and tunnel re-creation under load"
jexec br python3 /root/test/fuzz.py 100000 &
fuzz=$!
i=0
while kill -0 $fuzz 2>/dev/null; do
	sysctl net.gif_rss.enable=$((i % 2)) >/dev/null; i=$((i + 1)); sleep 0.05
done
sysctl net.gif_rss.enable=1 >/dev/null
jexec br python3 /root/test/fuzz.py 100000 &
fuzz=$!
while kill -0 $fuzz 2>/dev/null; do
	ifconfig gif0 destroy; ifconfig gif0 create
	ifconfig gif0 inet6 tunnel 2001:db8::1 2001:db8::2
	ifconfig gif0 inet 203.0.113.9 192.0.0.1 netmask 255.255.255.255 up
	ifconfig gif0 noclamp
	route -q add 198.51.100.0/24 192.0.0.1 || :
	sleep 0.02
done
sleep 1
c tcp 32 8000000
jexec lan ping -q -c 3 198.51.100.1 || fail ping
./cpu.sh
pkill -f srv.py || :
echo PASS
