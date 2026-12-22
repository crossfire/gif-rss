#!/bin/sh
sh /root/test/topo.sh >/dev/null 2>&1; for p in 1 2; do jexec br iperf3 -s -D -p 520$p; done; sleep 1
for j in lan br; do jexec $j sysctl -q net.inet.tcp.hostcache.enable=0 >/dev/null; done
for r in 1 2 3; do for e in 0 1; do sysctl -q net.gif_rss.enable=$e >/dev/null
 a=$(sysctl -n kern.cp_times)
 for p in 1 2; do jexec lan iperf3 -c 198.51.100.$p -p 520$p -R -P 8 -t 5 -O 1 -f g > /tmp/i$p & done; wait
 b=$(sysctl -n kern.cp_times)
 printf "enable=$e: "; cat /tmp/i1 /tmp/i2 | awk '/SUM.*receiver/{s+=$6} /SUM.*sender/{r+=$8} END{printf "%.2f Gbps retr %d  busy%%: ",s,r}'
 echo "$a $b" | awk '{n=NF/2; for(c=0;c<n/5;c++){t=0;for(k=1;k<=5;k++)t+=$(n+c*5+k)-$(c*5+k); i=$(n+c*5+5)-$(c*5+5); printf "%.0f ",100*(1-i/t)} print ""}'
done; done; pkill iperf3; sysctl -q net.gif_rss.enable=1 >/dev/null
