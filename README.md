# gif_rss

A FreeBSD kernel module that spreads IPv4 packets received on `gif(4)` over the CPUs.

All packets of one tunnel (for example MAP-E or DS-Lite) have the same outer addresses, so the NIC puts them on one RX queue and one CPU does all the work. The module hashes the inner IPv4 addresses and ports and queues each packet to a netisr thread chosen by that hash. Packets of one connection stay on one thread, so they stay in order. Fragments are hashed by address and protocol only.

It uses the input hook meant for `ng_gif(4)`, so the two cannot be used together. Packets other than IPv4 in `gif(4)` are left alone.

## Download

The [releases](../../releases) have a prebuilt module for each FreeBSD amd64 GENERIC kernel since 15.2, including patch levels. **Use only the one whose `kernel-version.txt` is exactly what `uname -v` prints.** Another one can panic the system.

A daily GitHub Actions workflow looks for new kernels in the FreeBSD base package repository. For each one it updates a VM to that kernel, builds the module, runs the tests, and publishes a release if the test passes. `ci/detect.py` finds the kernels; `ci/prepare.sh` and `ci/build.sh` run in the VM.

To release a changed module for all current kernels, raise the number in `VERSION`.

The VM comes from `vmactions/freebsd-vm@v1`. A new FreeBSD release is built once `v1` supports it.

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

**Run these in a FreeBSD VM, not on a machine in use.** They replace the `pf` rules, destroy `gif0`, and remove jails named `lan` and `br`.

Run everything as root, in a copy of this repository inside the VM.

1. Set `net.isr.maxthreads` and `net.isr.bindthreads` in `/boot/loader.conf` as shown in [Use](#use), and reboot.
2. Install the tools. `uv` downloads pytest and scapy on the first run.

   ```sh
   pkg install python3 uv
   ```

3. Build the module as shown in [Build](#build), and load it:

   ```sh
   kldload ./gif_rss.ko
   ```

4. Run the tests. They take about 20 seconds.

   ```sh
   uv run pytest -v
   ```

   To run only some of them, give a part of the name, such as `uv run pytest -v -k udp`.

To compare the throughput with the module off and on:

```sh
pkg install iperf3
uv run python test/perf.py
````

## License

BSD 2-Clause. See [LICENSE](LICENSE).
