import pytest

import lab


@pytest.fixture(scope="session", autouse=True)
def network():
    assert int(lab.sysctl("net.isr.numthreads")) > 1, "set net.isr.maxthreads in loader.conf"
    lab.build_network()
    server = lab.start_traffic("br", "serve")
    assert server.stdout.readline() == "ready\n"
    yield
    server.kill()


@pytest.fixture(autouse=True)
def clean_state(network):
    # The NAT has only 240 ports for each destination, and closed connections keep theirs for a while.
    lab.run("pfctl", "-q", "-F", "states")
    lab.enable(True)
    yield
    lab.enable(True)
    lab.show_drops()
