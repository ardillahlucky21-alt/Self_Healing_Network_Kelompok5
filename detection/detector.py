"""detector.py (Anggota 2): tahap DETECT.

Analogi kota: flow rule = rambu lalu lintas di persimpangan (switch).
Detektor berkeliling, membaca semua rambu, lalu membandingkannya dengan
"buku rambu resmi" (config.BASELINE). Rambu yang tidak ada di buku, bukan
rambu bawaan sistem, dan bukan buatan petugas pemulihan = dicurigai.

Struktur file:
- fungsi MURNI  : cek_flow_rule(), cek_kemacetan()  -> bisa dites tanpa Ryu
- fungsi TIPIS  : ambil_flow(), ambil_port_stats(), cek_kemacetan_live(),
                  cek_semua()                        -> memanggil REST API Ryu
Semua angka diambil dari config.py (jangan menulis ulang di sini).
"""
import json
import re
import time

import config

SOURCE_NODE = getattr(config, 'SOURCE_NODE', 's1')
TARGET_NODE = getattr(config, 'TARGET_NODE', 's4')

_POLA_OUTPUT = re.compile(r'OUTPUT:(\d+)')

# Port s1 pada peta port (bisa dipindah ke config.py)
PORT_UTAMA = getattr(config, 'PRIMARY_PORT', 2)      # s1 -> s2
PORT_CADANGAN = getattr(config, 'BACKUP_PORT', 3)    # s1 -> s3

# Pembacaan port s1 pada siklus sebelumnya: (stats, waktu) atau None
_pembacaan_sebelumnya = None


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


def _mac_tujuan(match):
    """Baca MAC tujuan dari format asli Ryu ('dl_dst') atau cadangan ('eth_dst')."""
    val = match.get('dl_dst') or match.get('eth_dst') or ''
    return str(val).lower()


def _tipe_paket(match):
    """Baca EtherType dari format asli Ryu ('dl_type') atau cadangan ('eth_type')."""
    val = match.get('dl_type') if match.get('dl_type') is not None else match.get('eth_type')
    return _ke_int(val)


def _cookie_sah():
    """Cookie milik sistem sendiri: hasil reroute dan isolasi (bukan serangan)."""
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
    """Ambil nomor port keluar dari aksi flow; OUTPUT:CONTROLLER / tidak ketemu -> None."""
    cocok = _POLA_OUTPUT.search(json.dumps(flow, default=str))
    if cocok:
        return int(cocok.group(1))
    for aksi in flow.get('actions') or []:
        if isinstance(aksi, dict) and str(aksi.get('type', '')).upper() == 'OUTPUT':
            port = _ke_int(aksi.get('port'))
            if port is not None:
                return port
    return None


def _semua_port_keluar(flow):
    """Semua nomor port OUTPUT pada flow (aturan bisa menyalin paket ke >1 port)."""
    return [int(p) for p in _POLA_OUTPUT.findall(' '.join(_aksi(flow)))]


def _aksi(flow):
    """Seragamkan aksi menjadi list string, mis. ['OUTPUT:2']; drop = []."""
    hasil = []
    for aksi in flow.get('actions') or []:
        if isinstance(aksi, dict):
            aksi = '%s:%s' % (str(aksi.get('type', '')).upper(), aksi.get('port'))
        hasil.append(str(aksi))
    return hasil


# ---------------------------------------------------------------------------
# FUNGSI MURNI 1: bandingkan flow table dengan baseline
# ---------------------------------------------------------------------------
def _aturan_sistem(flow):
    """Table-miss, LLDP, atau buatan sistem sendiri (reroute / isolasi)."""
    match = flow.get('match') or {}
    if flow.get('priority') == config.TABLE_MISS_PRIORITY and not match:
        return True
    if _tipe_paket(match) == config.LLDP_ETH_TYPE:
        return True
    return _ke_int(flow.get('cookie')) in _cookie_sah()


def _mac_aturan_baseline(dpid, flow):
    """MAC tujuan bila priority + match flow sama dengan satu aturan baseline, else None."""
    match = flow.get('match') or {}
    mac = _mac_tujuan(match)
    if (flow.get('priority') == config.BASELINE_PRIORITY
            and set(match) <= {'dl_dst', 'eth_dst'}
            and mac in _mac_baseline(dpid)):
        return mac
    return None


def flow_sah(dpid, flow):
    """True bila flow resmi: aturan sistem, atau aturan baseline dengan aksi yang benar.

    Yang dibandingkan priority, match, dan aksi. Counter diabaikan.
    """
    if _aturan_sistem(flow):
        return True
    mac = _mac_aturan_baseline(dpid, flow)
    if mac is None:
        return False
    port_resmi = {m.lower(): port for m, port in config.BASELINE.get(dpid, [])}[mac]
    return _aksi(flow) == ['OUTPUT:%d' % port_resmi]


def _aturan_hilang(dpid, flows):
    """Aturan di config.BASELINE yang tidak ada di switch (format item 'detail')."""
    ada = {_mac_aturan_baseline(dpid, f) for f in flows if not _aturan_sistem(f)}
    return [{'priority': config.BASELINE_PRIORITY, 'match': {'dl_dst': mac.lower()}}
            for mac, _port in config.BASELINE.get(dpid, [])
            if mac.lower() not in ada]


def _cari_suspect(nama_switch, flows_palsu):
    """Aturan palsu yang membelokkan paket ke host BUKAN pemilik MAC tujuannya."""
    edge_ports = getattr(config, 'EDGE_PORTS', {})
    mac_ke_host = _mac_ke_host()
    for flow in flows_palsu:
        pemilik = mac_ke_host.get(_mac_tujuan(flow.get('match') or {}))
        for port in _semua_port_keluar(flow):
            host = edge_ports.get((nama_switch, port))
            if host is not None and host != pemilik:
                return {'host': host, 'switch': nama_switch, 'port': port}
    return None


def cek_flow_rule(flows_per_switch):
    """Input {dpid: [flow, ...]}; output list incident (kosong = normal).

    Satu incident per switch yang memiliki flow tidak sah (asing atau diubah
    aksinya) atau kehilangan aturan baseline. Hanya switch yang ada di input
    yang diperiksa.
    """
    flows_int = {int(k): v for k, v in flows_per_switch.items()}
    hasil = []
    for dpid in sorted(flows_int):
        palsu = [f for f in flows_int[dpid] if not flow_sah(dpid, f)]
        hilang = _aturan_hilang(dpid, flows_int[dpid])
        if not palsu and not hilang:
            continue
        nama = 's%d' % dpid
        suspect = _cari_suspect(nama, palsu)
        if suspect:
            port_palsu = suspect['port']
        else:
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
                        'match': f.get('match') or {}} for f in palsu] + hilang,
            'suspect': suspect,
            'timestamp': _sekarang(),
        })
    return hasil


# ---------------------------------------------------------------------------
# FUNGSI MURNI 2 (BONUS Skenario B): kemacetan dari statistik port
# ---------------------------------------------------------------------------
def _tx_bytes(port_stats, no_port):
    for p in port_stats:
        if _ke_int(p.get('port_no')) == no_port:
            return int(p['tx_bytes'])
    raise ValueError('port %s tidak ditemukan di statistik' % no_port)


def cek_kemacetan(port_stats_sekarang, port_stats_sebelumnya, selisih_detik,
                  no_port, switch='s1'):
    """Incident BANDWIDTH_CONGESTION bila utilisasi >= CONGESTION_THRESHOLD, else None."""
    if selisih_detik <= 0:
        raise ValueError('selisih_detik harus > 0')
    selisih_byte = max(0, _tx_bytes(port_stats_sekarang, no_port)
                          - _tx_bytes(port_stats_sebelumnya, no_port))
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
# FUNGSI TIPIS: bicara dengan Ryu.
# ---------------------------------------------------------------------------
def ambil_flow(dpid):
    """GET {RYU_URL}/stats/flow/<dpid> -> list flow."""
    import requests
    url = '%s/stats/flow/%s' % (config.RYU_URL, dpid)
    try:
        respons = requests.get(url, timeout=3)
        respons.raise_for_status()
        return respons.json()[str(dpid)]
    except requests.RequestException as e:
        raise RuntimeError('Gagal menghubungi Ryu di %s (%s). Pastikan ryu-manager '
                           'sudah jalan dan ofctl_rest aktif.' % (url, e))


def ambil_port_stats(dpid):
    """GET {RYU_URL}/stats/port/<dpid> -> list statistik port."""
    import requests
    url = '%s/stats/port/%s' % (config.RYU_URL, dpid)
    try:
        respons = requests.get(url, timeout=3)
        respons.raise_for_status()
        return respons.json()[str(dpid)]
    except requests.RequestException as e:
        raise RuntimeError('Gagal mengambil statistik port di %s (%s).' % (url, e))


def reset_pembacaan():
    """Lupakan pembacaan port sebelumnya (dipakai tes atau saat jaringan diulang)."""
    global _pembacaan_sebelumnya
    _pembacaan_sebelumnya = None


def _persen_cadangan(sekarang, sebelumnya, selisih_detik):
    """Utilisasi (persen) port cadangan s1; None bila counter reset."""
    selisih = _tx_bytes(sekarang, PORT_CADANGAN) - _tx_bytes(sebelumnya, PORT_CADANGAN)
    if selisih < 0:
        return None
    mbps = selisih * 8 / (selisih_detik * 1_000_000)
    return round(mbps / config.BACKUP_BW * 100, 2)


def cek_kemacetan_live():
    """Bandingkan statistik port s1 dengan siklus sebelumnya.

    Pembacaan pertama hanya disimpan. Hasil: incident (dengan 'backup_usage') atau None.
    """
    global _pembacaan_sebelumnya
    stats = ambil_port_stats(config.DPID[SOURCE_NODE])
    waktu = time.monotonic()
    lama, _pembacaan_sebelumnya = _pembacaan_sebelumnya, (stats, waktu)
    if lama is None or waktu <= lama[1]:
        return None
    selisih = waktu - lama[1]
    incident = cek_kemacetan(stats, lama[0], selisih, PORT_UTAMA, switch=SOURCE_NODE)
    if incident:
        incident['backup_usage'] = _persen_cadangan(stats, lama[0], selisih)
    return incident


def cek_semua():
    """Incident routing (semua switch) + incident kemacetan (s1 port utama)."""
    flows = {dpid: ambil_flow(dpid) for dpid in config.DPID.values()}
    hasil = cek_flow_rule(flows)
    try:
        kemacetan = cek_kemacetan_live()
    except (RuntimeError, ValueError, KeyError) as e:
        # statistik port gagal tidak boleh menghilangkan temuan routing
        print('[PERINGATAN] Cek kemacetan dilewati: %s' % e, flush=True)
        kemacetan = None
    if kemacetan:
        hasil.append(kemacetan)
    return hasil
