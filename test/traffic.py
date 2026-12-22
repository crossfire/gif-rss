#!/usr/bin/env python3
"""Traffic generator. The tests run "serve" and "malformed" in the br jail, "tcp" and "udp" in lan."""
import argparse
import json
import os
import random
import socket
import socketserver
import threading
import time
from concurrent.futures import ThreadPoolExecutor

SERVERS = [f"198.51.100.{n}" for n in range(1, 5)]
TCP_PORT = 7000
UDP_PORT = 7001


def datagram(flow, number, size):
    """Repeat the flow and number, so that fragments of different datagrams cannot be mixed unnoticed."""
    block = flow.to_bytes(4, "big") + number.to_bytes(4, "big")
    return (block * (size // 8 + 1))[:size]


class TcpEcho(socketserver.StreamRequestHandler):
    """Receive everything, then send it back."""

    def handle(self):
        self.wfile.write(self.rfile.read())


class UdpSender(socketserver.BaseRequestHandler):
    """Answer one request with a series of numbered datagrams."""

    def handle(self):
        data, sock = self.request
        request = json.loads(data)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 20)
        for number in range(request["count"]):
            try:
                sock.sendto(datagram(request["flow"], number, request["size"]), self.client_address)
            except OSError:
                pass  # the send buffer is full, which counts as loss
            if number % 8 == 7:
                time.sleep(request["pause"])


def serve(args):
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    socketserver.ThreadingTCPServer.request_queue_size = 128
    for address in SERVERS:
        for server in (
            socketserver.ThreadingTCPServer((address, TCP_PORT), TcpEcho),
            socketserver.ThreadingUDPServer((address, UDP_PORT), UdpSender),
        ):
            server.daemon_threads = True
            threading.Thread(target=server.serve_forever).start()
    print("ready", flush=True)


def tcp(args):
    """Check that every byte survives the trip to the server and back."""
    connections = [socket.create_connection((SERVERS[n % 4], TCP_PORT), timeout=40) for n in range(args.flows)]
    print("connected", flush=True)

    def flow(n):
        sent = os.urandom(args.size)
        with connections[n] as sock:
            sock.sendall(sent)
            sock.shutdown(socket.SHUT_WR)
            received = sock.makefile("rb").read()
        assert received == sent, f"flow {n}: content differs, got {len(received)} bytes"

    run_flows(flow, args.flows)
    print(f"tcp: {args.flows} flows ok")


def udp(args):
    """Check the content and order of every flow. Some loss is normal without a pause."""

    def flow(n):
        numbers = []
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2 << 20)
            sock.settimeout(2)
            request = {"flow": n, "count": args.count, "size": args.size, "pause": args.pause}
            sock.sendto(json.dumps(request).encode(), (SERVERS[n % 4], UDP_PORT))
            try:
                while len(numbers) < args.count:
                    data = sock.recv(65535)
                    number = int.from_bytes(data[4:8], "big")
                    assert data == datagram(n, number, args.size), f"flow {n}: content differs"
                    numbers.append(number)
            except socket.timeout:
                pass
        assert numbers == sorted(numbers), f"flow {n}: reordered"
        return len(numbers)

    received = sum(run_flows(flow, args.flows))
    expected = args.flows * args.count
    print(f"udp: {args.flows} flows in order, received {received} of {expected}")
    assert received > expected * args.min_received, "too much loss"


def run_flows(flow, count):
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(flow, range(count)))


def malformed(args):
    """Send broken and unusual IPv4 packets through the tunnel."""
    from scapy.layers.inet import IP
    from scapy.packet import Raw

    rand = random.Random(1)

    def packet(max_payload=60, **fields):
        header = IP(src=f"198.51.100.{rand.randrange(1, 255)}", dst="203.0.113.9", **{"proto": 17, **fields})
        return bytes(header / Raw(rand.randbytes(rand.randrange(max_payload + 1))))

    kinds = [
        lambda: rand.randbytes(rand.randrange(20)),  # shorter than a header
        lambda: rand.randbytes(rand.randrange(20, 1400)),  # noise
        lambda: packet(version=rand.randrange(16)),
        lambda: packet(ihl=rand.randrange(5)),  # header length too small
        lambda: packet(ihl=rand.randrange(6, 16)),  # options, or longer than the packet
        lambda: packet(len=rand.randrange(65536)),
        lambda: packet(max_payload=3),  # no complete UDP ports
        lambda: packet(max_payload=3, proto=6),  # no complete TCP ports
        lambda: packet(flags="MF"),
        lambda: packet(frag=rand.choice([1, 0x1FFF])),
        lambda: packet(flags="MF", frag=1),
        lambda: packet(proto=rand.randrange(256)),
    ]
    packets = [kind() for kind in kinds for _ in range(500)]
    rand.shuffle(packets)
    with socket.socket(socket.AF_INET6, socket.SOCK_RAW, socket.IPPROTO_IPV4) as sock:
        for n in range(args.count):
            sock.sendto(packets[n % len(packets)], ("2001:db8::1", 0))
    print(f"malformed: {args.count} packets sent")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)

    command = commands.add_parser("serve")
    command.set_defaults(run=serve)

    command = commands.add_parser("tcp")
    command.set_defaults(run=tcp)
    command.add_argument("--flows", type=int, default=32)
    command.add_argument("--size", type=int, default=4_000_000)

    command = commands.add_parser("udp")
    command.set_defaults(run=udp)
    command.add_argument("--flows", type=int, default=24)
    command.add_argument("--size", type=int, default=1000)
    command.add_argument("--count", type=int, default=3000)
    command.add_argument("--pause", type=float, default=0, help="seconds to wait after every 8 datagrams")
    command.add_argument("--min-received", type=float, default=0.1)

    command = commands.add_parser("malformed")
    command.set_defaults(run=malformed)
    command.add_argument("--count", type=int, default=100_000)

    args = parser.parse_args()
    args.run(args)


main()
