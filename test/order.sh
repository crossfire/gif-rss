sh /root/test/topo.sh >/dev/null 2>&1; pkill -f srv.py; jexec br python3 /root/test/srv.py & sleep 1.5
for e in 0 1 0 1; do sysctl -q net.gif_rss.enable=$e >/dev/null; printf "enable=$e fast "; jexec lan python3 /root/test/cli.py udp 48 1001; done; pkill -f srv.py; sysctl -q net.gif_rss.enable=1 >/dev/null
