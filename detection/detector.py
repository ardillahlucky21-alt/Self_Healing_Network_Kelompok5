"""detector.py (Anggota 2): tahap DETECT.

Analogi kota: flow rule = rambu lalu lintas di persimpangan (switch).
Detektor berkeliling, membaca semua rambu, lalu membandingkannya dengan
"buku rambu resmi" (config.BASELINE). Rambu yang tidak ada di buku, bukan
rambu bawaan sistem, dan bukan buatan petugas pemulihan = dicurigai.

Struktur file:
  - fungsi MURNI  : cek_flow_rule(), cek_kemacetan()  -> bisa dites tanpa Ryu
  - fungsi TIPIS  : ambil_flow(), cek_semua()         -> BELUM DIUJI ke Ryu asli
Semua angka diambil dari config.py (jangan menulis ulang di sini).
"""
import json
import re
import time

import config

# Nama node ujung jalur sesuai kontrak data (bukan angka konfigurasi jaringan).
# USULAN: pindahkan ke config.py sebagai SOURCE_NODE dan TARGET_NODE.
SOURCE_NODE = 's1'
TARGET_NODE = 's4'

_POLA_OUTPUT = re.compile(r'OUTPUT:(\d+)')


# ---------------------------------------------------------------------------
# Pembantu kecil
# ---------------------------------------------------------------------------
def _sekarang():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def _ke_int(nilai):
    """Ubah 35020, '35020', atau '0x88cc' menjadi int; gagal -> None."""
    try:
        return int(str(nilai), 0)
    except (TypeError, ValueError):
        return None


def _cookie_sah():
    """Cookie milik sistem sendiri: hasil reroute dan isolasi (bukan serangan)."""
    # getattr: kalau ISOLATION_COOKIE belum ada di config.py, tidak error.
    daftar = (getattr(config, 'RECOVERY_COOKIE', None),
              getattr(config, 'ISOLATION_COOKIE', None))
    return {c for c in daftar if c is not None}


def _mac_ke_host():
    return {config.H1_MAC.lower(): 'h1',
            config.H2_MAC.lower(): 'h2',
            config.H3_MAC.lower(): 'h3'}


def _mac_baseline(dpid):
    """Kumpulan MAC tujuan yang sah untuk switch ini menurut config.BASELINE."""
    return {mac.lower() for mac, _port in config.BASELINE.get(dpid, [])}


def _port_keluar(flow):
    """Ambil nomor port keluar dari aksi flow; tidak ketemu -> None."""
    # ASUMSI: aksi tampil sebagai teks 'OUTPUT:3' (cara praktis dari blueprint).
    cocok = _POLA_OUTPUT.search(json.dumps(flow, default=str))
    if cocok:
        return int(cocok.group(1))
    # ASUMSI alternatif: aksi berupa dict {'type': 'OUTPUT', 'port': 3}.
    for aksi in flow.get('actions') or []:
        if isinstance(aksi, dict) and str(aksi.get('type', '')).upper() == 'OUTPUT':
            port = _ke_int(aksi.get('port'))
            if port is not None:
                return port
    return None


# ---------------------------------------------------------------------------
# FUNGSI MURNI 1: bandingkan flow table dengan baseline
# ---------------------------------------------------------------------------
def flow_sah(dpid, flow):
    """True bila flow ini resmi. Yang dibandingkan HANYA priority dan match."""
    match = flow.get('match') or {}                      # ASUMSI: 'match' = dict
    prioritas = flow.get('priority')

    # (b) table-miss: rambu bawaan sistem (priority 0, match kosong)
    if prioritas == config.TABLE_MISS_PRIORITY and not match:
        return True
    # (c) LLDP: aturan topology discovery Ryu (--observe-links)
    if _ke_int(match.get('eth_type')) == config.LLDP_ETH_TYPE:
        return True
    # (d) buatan sistem sendiri (reroute / isolasi)
    if _ke_int(flow.get('cookie')) in _cookie_sah():
        return True
    # (a) ada di buku rambu resmi: priority baseline + MAC tujuan terdaftar
    eth_dst = str(match.get('eth_dst', '')).lower()      # ASUMSI: kunci 'eth_dst'
    if prioritas == config.BASELINE_PRIORITY and eth_dst in _mac_baseline(dpid):
        return True
    return False


def _cari_suspect(nama_switch, flows_palsu):
    """Aturan palsu yang membelokkan paket ke host BUKAN pemilik MAC tujuannya."""
    edge_ports = getattr(config, 'EDGE_PORTS', {})
    mac_ke_host = _mac_ke_host()
    for flow in flows_palsu:
        port = _port_keluar(flow)
        if port is None:
            continue
        host = edge_ports.get((nama_switch, port))
        if host is None:
            continue                      # port itu bukan menghadap host
        eth_dst = str((flow.get('match') or {}).get('eth_dst', '')).lower()
        pemilik = mac_ke_host.get(eth_dst)
        if host != pemilik:               # dibelokkan ke host yang salah
            return {'host': host, 'switch': nama_switch, 'port': port}
    return None


def cek_flow_rule(flows_per_switch):
    """Input {dpid: [flow, ...]}; output list incident (kosong = normal).

    Satu incident per switch yang memiliki flow tidak sah.
    """
    flows_int = {int(k): v for k, v in flows_per_switch.items()}  # kunci int/str
    hasil = []
    for dpid in sorted(flows_int):
        palsu = [f for f in flows_int[dpid] if not flow_sah(dpid, f)]
        if not palsu:
            continue
        nama = 's%d' % dpid
        port_palsu = next((p for p in (_port_keluar(f) for f in palsu)
                           if p is not None), None)
        hasil.append({
            'type': 'ROUTING_MANIPULATION',
            'source': SOURCE_NODE,
            'target': TARGET_NODE,
            'affected_switch': nama,
            'affected_port': port_palsu,
            'latency': None,
            'packet_loss': None,
            'bandwidth_usage': None,
            'detail': [{'priority': f.get('priority'),
                        'match': f.get('match') or {}} for f in palsu],
            'suspect': _cari_suspect(nama, palsu),
            'timestamp': _sekarang(),
        })
    return hasil


# ---------------------------------------------------------------------------
# FUNGSI MURNI 2 (BONUS Skenario B): kemacetan dari statistik port
# ---------------------------------------------------------------------------
def _tx_bytes(port_stats, no_port):
    # ASUMSI: port_stats = list dict dari GET /stats/port/<dpid>,
    # tiap dict punya 'port_no' dan 'tx_bytes' (counter kumulatif).
    for p in port_stats:
        if _ke_int(p.get('port_no')) == no_port:
            return int(p['tx_bytes'])
    raise ValueError('port %s tidak ditemukan di statistik' % no_port)


def cek_kemacetan(port_stats_sekarang, port_stats_sebelumnya, selisih_detik,
                  no_port, switch='s1'):
    """Incident BANDWIDTH_CONGESTION bila utilisasi >= CONGESTION_THRESHOLD, else None.

    Counter byte bertambah terus, jadi kecepatan dihitung dari SELISIH dua pembacaan.
    """
    if selisih_detik <= 0:
        raise ValueError('selisih_detik harus > 0')
    selisih_byte = max(0, _tx_bytes(port_stats_sekarang, no_port)
                       - _tx_bytes(port_stats_sebelumnya, no_port))  # reset -> 0
    mbps = (selisih_byte * 8) / (selisih_detik * 1_000_000)
    utilisasi = mbps / config.PRIMARY_BW
    if utilisasi < config.CONGESTION_THRESHOLD:
        return None
    return {
        'type': 'BANDWIDTH_CONGESTION',
        'source': SOURCE_NODE,
        'target': TARGET_NODE,
        'affected_switch': switch,
        'affected_port': no_port,
        'latency': None,
        'packet_loss': None,
        'bandwidth_usage': round(utilisasi * 100, 2),
        'detail': [],
        'suspect': None,
        'timestamp': _sekarang(),
    }


# ---------------------------------------------------------------------------
# FUNGSI TIPIS: bicara dengan Ryu. BELUM DIUJI ke Ryu asli.
# ---------------------------------------------------------------------------
def ambil_flow(dpid):
    """BELUM DIUJI. GET {RYU_URL}/stats/flow/<dpid> -> list flow."""
    import requests                                   # impor di sini: tes murni tak butuh
    url = '%s/stats/flow/%s' % (config.RYU_URL, dpid)
    try:
        respons = requests.get(url, timeout=3)
        respons.raise_for_status()
        # ASUMSI: kunci hasil berupa string dpid, mis. {'2': [...]} (blueprint).
        return respons.json()[str(dpid)]
    except requests.RequestException as e:
        raise RuntimeError('Gagal menghubungi Ryu di %s (%s). Pastikan ryu-manager '
                           'sudah jalan dan ofctl_rest aktif.' % (url, e))


def cek_semua():
    """BELUM DIUJI. Ambil flow semua switch lalu periksa."""
    flows = {dpid: ambil_flow(dpid) for dpid in config.DPID.values()}
    return cek_flow_rule(flows)
