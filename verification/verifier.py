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




# ---- BONUS Skenario B: ukur throughput dengan iperf3 ----
import json


def parse_iperf(teks):
    """MURNI: ambil throughput (Mbps) dari keluaran `iperf3 -J` (JSON).
    Mengembalikan None bila keluaran tidak bisa dibaca."""
    # ASUMSI: struktur JSON iperf3 -> end.sum_received.bits_per_second
    awal = teks.find('{')
    if awal < 0:
        return None
    try:
        data = json.loads(teks[awal:])
        ujung = data['end']
        bps = (ujung.get('sum_received') or ujung['sum_sent'])['bits_per_second']
    except (ValueError, KeyError, TypeError):
        return None
    return round(bps / 1_000_000, 2)


def ukur_throughput(net, durasi=5):
    """h1 mengirim ke h2 selama `durasi` detik. Server iperf3 di h2
    harus sudah berjalan (dinyalakan oleh main.py)."""
    # BELUM DIUJI: butuh Mininet asli.
    keluaran = net.get('h1').cmd(f'iperf3 -c {H2_IP} -t {durasi} -J')
    mbps = parse_iperf(keluaran)
    return {'ok': mbps is not None, 'mbps': mbps}
