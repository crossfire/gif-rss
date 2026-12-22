#!/usr/bin/env python3
"""Compare the throughput with the module off and on. Needs iperf3."""
import json
import subprocess

import lab

PORTS = {"198.51.100.1": "5201", "198.51.100.2": "5202"}


def cpu_times():
    """[user, nice, system, interrupt, idle] for each CPU."""
    times = [int(t) for t in lab.sysctl("kern.cp_times").split()]
    return [times[i : i + 5] for i in range(0, len(times), 5)]


def busy_percent(before, after):
    result = []
    for old, new in zip(before, after):
        spent = [b - a for a, b in zip(old, new)]
        result.append(round(100 * (1 - spent[4] / sum(spent))))
    return result


def measure():
    before = cpu_times()
    clients = [
        subprocess.Popen(
            ["jexec", "lan", "iperf3", "-c", address, "-p", port, "-R", "-P", "8", "-t", "5", "-O", "1", "-J"],
            stdout=subprocess.PIPE,
        )
        for address, port in PORTS.items()
    ]
    results = [json.loads(client.communicate()[0]) for client in clients]
    gbps = sum(result["end"]["sum_received"]["bits_per_second"] for result in results) / 1e9
    return gbps, busy_percent(before, cpu_times())


def main():
    lab.build_network()
    for jail in ("lan", "br"):
        lab.run("jexec", jail, "sysctl", "net.inet.tcp.hostcache.enable=0")
    servers = [subprocess.Popen(["jexec", "br", "iperf3", "-s", "-p", port], stdout=subprocess.DEVNULL) for port in PORTS.values()]
    try:
        for _ in range(3):
            for on in (False, True):
                lab.enable(on)
                gbps, busy = measure()
                print(f"{'on ' if on else 'off'} {gbps:.2f} Gbps, CPU busy % {busy}")
    finally:
        lab.enable(True)
        for server in servers:
            server.kill()


main()
