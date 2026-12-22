# gif_rss

A FreeBSD kernel module that spreads IPv4 packets received on `gif(4)` over the CPUs.

All packets of one tunnel (for example MAP-E or DS-Lite) have the same outer addresses, so the NIC puts them on one RX queue and one CPU does all the work. The module hashes the inner IPv4 addresses and ports and queues each packet to a netisr thread chosen by that hash. Packets of one connection stay on one thread, so they stay in order. Fragments are hashed by address and protocol only.

It uses the input hook meant for `ng_gif(4)`, so the two cannot be used together. Packets other than IPv4 in `gif(4)` are left alone.

## Build

Needs the FreeBSD source of the running kernel in `/usr/src`:

```
make SYSDIR=/usr/src/sys
```

**Rebuild the module whenever the kernel changes.** A module built for another kernel can panic the system.

## Use

`/boot/loader.conf` (needs a reboot):

```
net.isr.maxthreads="4"
net.isr.bindthreads="1"
```

`/etc/sysctl.conf`:

```
net.inet.ip.intr_queue_maxlen=4096
```

`net.isr.dispatch` can stay `direct`, so other traffic is not affected. Then load it with `kldload ./gif_rss.ko`.

| sysctl | meaning |
|---|---|
| `net.gif_rss.enable` | 1: spread packets, 0: normal `gif(4)` behavior |
| `net.gif_rss.queued` | packets handed to a netisr thread |
| `net.gif_rss.dropped` | packets dropped because the netisr queue was full |

The module cannot be unloaded, because the kernel reads the hook without synchronization. Set `net.gif_rss.enable=0` to stop it, or reboot to remove it.

## Results

FreeBSD 15.2-RELEASE, i5-7500 (4 cores), AQC107 WAN, 82599 LAN, MAP-E with `pf` NAT, 12 TCP downloads, 4 alternating runs each:

| | off | on |
|---|---|---|
| Throughput | 6.0-6.3 Gbps | 6.9-7.1 Gbps |
| Busiest CPU | 96-100% | 52-75% |
| WAN RX drops per run | 33,000-330,000 | 0 |

## Tests

**Run these only in a throwaway VM.** They replace the `pf` rules, destroy `gif0`, and remove jails named `lan` and `br`. They need root, `python3` and `iperf3`, the `test` directory at `/root/test`, and the module loaded.

- `all.sh`: TCP content, UDP order, fragments, malformed packets
- `order.sh`: UDP order at a high rate
- `stress.sh`: toggles the module and recreates `gif0` under load
- `perf.sh`: throughput with the module off and on

On 15.2-RELEASE, `all.sh` and `stress.sh` passed on the GENERIC and GENERIC-DEBUG (INVARIANTS, WITNESS) kernels, and `order.sh` on GENERIC-DEBUG.

## License

BSD 2-Clause. See [LICENSE](LICENSE).
