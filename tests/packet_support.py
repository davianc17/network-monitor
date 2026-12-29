from scapy.layers.inet import ICMP, IP
from scapy.layers.l2 import Ether


SOURCE = "192.0.2.1"
TARGET = "192.0.2.2"
ADAPTER = "test-adapter"


def echo(payload, *, source=SOURCE, target=TARGET, kind=8, **ip_fields):
    frame = (
        Ether(src="02:00:00:00:00:01", dst="02:00:00:00:00:02")
        / IP(src=source, dst=target, **ip_fields)
        / ICMP(type=kind)
        / payload
    )
    return Ether(bytes(frame))
