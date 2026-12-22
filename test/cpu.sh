#!/bin/sh
netstat -Q | awk '$3=="ip"{printf "cpu%s disp=%s qdrop=%s queued=%s | ",$2,$6,$8,$9} END{print ""}'; sysctl -n net.gif_rss.queued net.gif_rss.dropped 2>/dev/null | tr '\n' ' '; netstat -idn -I gif0 | awk 'NR==2{print "gif0 in",$5,"ierr",$6}'
