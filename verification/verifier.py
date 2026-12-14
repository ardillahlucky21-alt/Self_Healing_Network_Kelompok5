"""Verifikasi pemulihan lewat ping. Milik Anggota 4."""
import re

from config import H1_IP, H2_IP


def parse_ping(teks):
    """MURNI: ambil loss (%) dan latency rata-rata (ms) dari keluaran ping Linux.
    latency = None bila tidak ada baris rtt (mis. loss 100%)."""

    m_loss = re.search(r'(\d+(?:\.\d+)?)% packet loss', teks)

    loss = float(m_loss.group(1)) if m_loss else 100.0

    m_rtt = re.search(
        r'(?:rtt|round-trip) min/avg/max/(?:mdev|stddev) = '
        r'[\d.]+/([\d.]+)/[\d.]+/[\d.]+ ms', teks)
    latency = float(m_rtt.group(1)) if m_rtt else None
    return {'loss': loss, 'latency': latency}


def verifikasi_ping(net):
    """h1 ping h2 lewat objek Mininet `net`. ok bila loss == 0."""

    keluaran = net.get('h1').cmd(f'ping -c 3 -W 1 {H2_IP}')
    hasil = parse_ping(keluaran)
    return {'ok': hasil['loss'] == 0.0,
            'loss': hasil['loss'],
            'latency': hasil['latency']}


def verifikasi_isolasi(net):
    """h3 ping h1; isolasi berhasil bila loss == 100."""

    keluaran = net.get('h3').cmd(f'ping -c 3 -W 1 {H1_IP}')
    hasil = parse_ping(keluaran)
    return {'ok': hasil['loss'] == 100.0,
            'loss': hasil['loss'],
            'latency': hasil['latency']}
