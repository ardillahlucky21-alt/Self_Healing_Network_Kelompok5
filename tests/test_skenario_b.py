
from config import H1_MAC, H2_MAC
from recovery.recovery import turunkan_aturan
from verification.verifier import BERKAS_LOG_SERVER, baca_bitrate, mulai_beban

LOG_SERVER = """Server listening on 5201 (test #1)
Accepted connection from 10.0.0.1, port 51234
[  5] local 10.0.0.2 port 5201 connected to 10.0.0.1 port 51236
[ ID] Interval           Transfer     Bitrate
[  5]   0.00-1.00   sec  1.12 MBytes  9.43 Mbits/sec
[  5]   1.00-2.00   sec  1.12 MBytes  9.40 Mbits/sec
[  5]   2.00-3.00   sec  5.60 MBytes  45.10 Mbits/sec
[  5]   0.00-3.00   sec  7.84 MBytes  21.90 Mbits/sec                  receiver
"""


def test_turunkan_aturan_jalur_cadangan():
    assert set(turunkan_aturan(['s1', 's3', 's4'])) == {
        (1, H2_MAC, 3), (3, H2_MAC, 2), (3, H1_MAC, 1), (4, H1_MAC, 2)
    }


def test_turunkan_aturan_jalur_utama():
    assert set(turunkan_aturan(['s1', 's2', 's4'])) == {
        (1, H2_MAC, 2), (2, H2_MAC, 2), (2, H1_MAC, 1), (4, H1_MAC, 1)
    }


def test_baca_bitrate_daftar_waktu_mbps_ringkasan_dilewati():
    assert baca_bitrate(LOG_SERVER) == [
        (0.0, 9.43),
        (1.0, 9.4),
        (2.0, 45.1)
    ]


def test_baca_bitrate_satuan_kbits_dan_gbits():
    teks = (
        "[  5]   0.00-1.00   sec  120 KBytes   980 Kbits/sec\n"
        "[  5]   1.00-2.00   sec  1.10 GBytes  9.40 Gbits/sec\n"
    )
    assert baca_bitrate(teks) == [
        (0.0, 0.98),
        (1.0, 9400.0)
    ]


def test_baca_bitrate_tak_terbaca_kosong():
    assert baca_bitrate("iperf3: error - unable to connect") == []


class _HostPalsu:
    def __init__(self):
        self.perintah = []

    def cmd(self, teks):
        self.perintah.append(teks)
        return ''


class _NetPalsu:
    def __init__(self):
        self.host = {
            'h1': _HostPalsu(),
            'h2': _HostPalsu()
        }

    def get(self, nama):
        return self.host[nama]


def test_mulai_beban_server_berlog_dan_klien():
    net = _NetPalsu()
    mulai_beban(net, detik=40, jeda_server=0)

    server = net.host['h2'].perintah[0]

    assert 'iperf3 -s -D' in server
    assert f'--logfile {BERKAS_LOG_SERVER}' in server
    assert '-t 40' in net.host['h1'].perintah[0]

