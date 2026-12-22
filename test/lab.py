"""Helpers shared by the tests and perf.py."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(*command, timeout=60):
    """Run a command, fail if it fails, and return its output."""
    result = subprocess.run(command, text=True, timeout=timeout, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(result.stdout, end="")
    assert result.returncode == 0, f"{' '.join(command)}\n{result.stdout}"
    return result.stdout


def sysctl(name):
    return run("sysctl", "-n", name).strip()


def enable(on):
    run("sysctl", "-q", f"net.gif_rss.enable={int(on)}")


def traffic_command(jail, *args):
    return ["jexec", jail, sys.executable, str(HERE / "traffic.py"), *args]


def traffic(jail, *args):
    return run(*traffic_command(jail, *args))


def start_traffic(jail, *args):
    """Like traffic(), but in the background."""
    return subprocess.Popen(traffic_command(jail, *args), text=True, stdout=subprocess.PIPE)


def show_drops():
    """Print where packets were lost. pytest shows this only when a test fails."""
    run("sysctl", "net.gif_rss.dropped")
    run("netstat", "-Q")
    run("netstat", "-id")
    run("pfctl", "-s", "info")
    run("jexec", "lan", "netstat", "-s", "-p", "udp")


def build_network():
    run(str(HERE / "network.sh"))
