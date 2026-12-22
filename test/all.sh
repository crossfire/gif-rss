#!/bin/sh
# functional test of the module; run as root in the VM
cd /root/test; sh topo.sh; pkill -f srv.py; jexec br python3 /root/test/srv.py & sleep 1.5
c(){ jexec lan python3 /root/test/cli.py "$@"; }
[ "$1" = off ] && sysctl net.gif_rss.enable=0
./cpu.sh; c tcp 32 ${2:-8000000}; ./cpu.sh; c udp 24 1000; c udp 12 8000; ./cpu.sh
jexec br python3 /root/test/fuzz.py 20000; jexec lan ping -q -c 20 -i 0.05 198.51.100.1 | tail -2; ./cpu.sh
pkill -f srv.py
