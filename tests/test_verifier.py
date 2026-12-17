from verification.verifier import parse_ping

PING_NORMAL = """PING 10.0.0.2 (10.0.0.2) 56(84) bytes of data.
64 bytes from 10.0.0.2: icmp_seq=1 ttl=64 time=0.912 ms
64 bytes from 10.0.0.2: icmp_seq=2 ttl=64 time=0.071 ms
64 bytes from 10.0.0.2: icmp_seq=3 ttl=64 time=0.060 ms

--- 10.0.0.2 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2003ms
rtt min/avg/max/mdev = 0.060/0.347/0.912/0.401 ms
"""

PING_GAGAL = """PING 10.0.0.2 (10.0.0.2) 56(84) bytes of data.

--- 10.0.0.2 ping statistics ---
3 packets transmitted, 0 received, 100% packet loss, time 2037ms
"""


def test_parse_ping_normal():
    hasil = parse_ping(PING_NORMAL)
    assert hasil['loss'] == 0.0
    assert hasil['latency'] == 0.347


def test_parse_ping_loss_100():
    hasil = parse_ping(PING_GAGAL)
    assert hasil['loss'] == 100.0
    assert hasil['latency'] is None


def test_parse_ping_teks_tak_dikenal_dianggap_loss_100():
    assert parse_ping("connect: Network is unreachable")['loss'] == 100.0







from verification.verifier import parse_iperf


def test_parse_iperf_normal():
    teks = '{"end": {"sum_received": {"bits_per_second": 9400000.0}}}'
    assert parse_iperf(teks) == 9.4


def test_parse_iperf_rusak_dikembalikan_none():
    assert parse_iperf("iperf3: error - unable to connect") is None
    assert parse_iperf('{"error": "x"}') is None
