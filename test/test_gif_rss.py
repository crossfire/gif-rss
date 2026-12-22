import subprocess
import time

import lab


def queued_per_cpu():
    """How many IPv4 packets each CPU got through a netisr queue."""
    rows = [line.split() for line in lab.run("netstat", "-Q").splitlines()]
    return [int(row[8]) for row in rows if len(row) == 10 and row[2] == "ip"]


def mbufs_in_use():
    return int(lab.run("netstat", "-m").split("/")[0])


def running(*processes):
    return any(process.poll() is None for process in processes)


def test_tcp_content():
    lab.traffic("lan", "tcp")


def test_udp_order():
    lab.traffic("lan", "udp", "--pause=0.0006", "--min-received=0.9")


def test_udp_order_of_fragmented_datagrams():
    lab.traffic("lan", "udp", "--pause=0.004", "--min-received=0.9", "--flows=12", "--size=8000", "--count=600")


def test_udp_order_at_full_speed():
    lab.traffic("lan", "udp", "--flows=48")


def test_packets_are_spread_over_cpus():
    before = queued_per_cpu()
    lab.traffic("lan", "tcp")
    added = [b - a for a, b in zip(before, queued_per_cpu())]
    assert sum(n > 1000 for n in added) > 1, added


def test_disabled_module_queues_nothing():
    lab.enable(False)
    before = lab.sysctl("net.gif_rss.queued")
    lab.traffic("lan", "tcp")
    assert lab.sysctl("net.gif_rss.queued") == before


def test_malformed_packets():
    lab.traffic("br", "malformed")
    lab.traffic("lan", "tcp")


def test_toggle_under_load():
    malformed = lab.start_traffic("br", "malformed")
    tcp = lab.start_traffic("lan", "tcp", "--size=8000000")
    # Toggling can reset a connection that is just being set up, so wait for that.
    assert tcp.stdout.readline() == "connected\n"
    on = True
    while running(malformed, tcp):
        time.sleep(0.02)
        on = not on
        lab.enable(on)
    assert (malformed.returncode, tcp.returncode) == (0, 0)


def test_recreate_tunnel_under_load():
    malformed = lab.start_traffic("br", "malformed")
    udp = lab.start_traffic("lan", "udp")  # loses packets here, so its result does not matter
    while running(malformed, udp):
        lab.run(str(lab.HERE / "tunnel.sh"))
        time.sleep(0.02)
    assert malformed.returncode == 0
    lab.traffic("lan", "tcp")


def test_no_mbuf_leak():
    before = mbufs_in_use()
    lab.traffic("br", "malformed")
    lab.traffic("lan", "tcp")
    time.sleep(3)
    assert mbufs_in_use() < before + 2000


def test_unload_is_refused():
    assert subprocess.run(["kldunload", "gif_rss"]).returncode != 0
    lab.run("kldstat", "-n", "gif_rss")
