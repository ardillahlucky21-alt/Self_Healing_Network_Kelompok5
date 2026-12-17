"""Pemulihan flow rule + (bonus) hitung jalur Dijkstra. Milik Anggota 4."""
import networkx as nx
import logging

from config import (BASELINE, BASELINE_COOKIE, BASELINE_PRIORITY, DPID, H1_MAC, H2_MAC, H3_MAC)
from isolation.isolation import isolasi_port
from recovery import rest_client

MAC_HOST = {'h1': H1_MAC, 'h2': H2_MAC, 'h3': H3_MAC}
EDGES = [('s1', 's2'),('s2', 's4'), ('s1', 's3'), ('s3', 's4')]
BOBOT_NORMAL = 1
BOBOT_MACET = 1000
logger = logging.getLogger(__name__)


def bangun_body_add(dpid, priority, cookie, match, actions):
    """MURNI: susun body JSON untuk POST /stats/flowentry/add."""
    return {
        'dpid': dpid,
        'cookie': cookie,
        'priority': priority,
        'match': match,
        'actions': actions,
    }


def pasang_baseline(dpid):
    """Kirim semua aturan baseline untuk switch 'dpid' (int).
    Switch tanpa aturan baseline (mis. s3) tidak mengirim apa pun.
    Mengembalikan jumlah aturan yang dikirimkan."""
    aturan = BASELINE.get(dpid, [])
    for mac, port in aturan:
        body = bangun_body_add(
            dpid, BASELINE_PRIORITY, BASELINE_COOKIE,
            {'eth_dst': mac},
            [{'type': 'OUTPUT', 'port': port}],
        )
        rest_client.kirim('/stats/flowentry/add', body)
    return len(aturan)


def hapus_flow_palsu(dpid, detail):
    """delete_strict untuk tiap item detail ({'priority', 'match'}).
    Mengembalikan jumlah aturan yang dihapus."""

    for item in detail:
        body = {
            'dpid': dpid,
            'priority': item['priority'],
            'match': item['match'],
        }
        rest_client.kirim('/stats/flowentry/delete_strict', body)
    return len(detail)


def pulihkan(decision):
    """Urutkan: (1) isolasi (jika diminta), (2) hapus aturan palsu, (3) pasang ulang baseline diswitch terdampak."""
    dpid = DPID[decision['affected_switch']]

    isolasi_dijalankan = False
    if decision.get('support_action') == 'ISOLATE_PORT' and decision.get('isolate'):
        iso = decision['isolate']
        isolasi_port(iso['switch'], iso['port'], MAC_HOST[iso['host']])
        isolasi_dijalankan = True

    dihapus = hapus_flow_palsu(dpid, decision.get('detail') or [])
    dipasang = pasang_baseline(dpid)
    return {'isolasi': isolasi_dijalankan, 'dihapus': dihapus, 'baseline_dipasang': dipasang}


def hitung_jalur(edge_macet=None):
    """BONUS Skenario B (MURNI): jalur terpendek s1 -> s4 dengan Dijkstra."""
    g = nx.Graph()
    for a, b in EDGES:
        g.add_edge(a, b, weight=BOBOT_NORMAL)
    if edge_macet is not None:
        a, b = edge_macet
        g[a][b]['weight'] =BOBOT_MACET
    return nx.shortest_path(g, 's1', 's4', weight='weight')


# ---- BONUS Skenario B: reroute ke jalur cadangan (s1-s3-s4) ----
from config import RECOVERY_COOKIE

# USULAN: pindahkan ke config.py (prioritas 20 mengalahkan baseline 10).
REROUTE_PRIORITY = 20

# (dpid, MAC tujuan, port keluar) sesuai blueprint bagian 8 langkah 4
ATURAN_CADANGAN = [
    (1, H2_MAC, 3),  # s1: tujuan h2 keluar port 3 (menuju s3)
    (3, H2_MAC, 2),  # s3: tujuan h2 keluar port 2 (menuju s4)
    (3, H1_MAC, 1),  # s3: tujuan h1 keluar port 1 (menuju s1)
    (4, H1_MAC, 2),  # s4: tujuan h1 keluar port 2 (menuju s3)
]


def alihkan_ke_cadangan():
    """Hitung jalur alternatif dengan Dijkstra dan pasang aturan reroute."""

    # Hitung jalur dengan menganggap koneksi s1-s2 sedang macet
    jalur = hitung_jalur(('s1', 's2'))

    # Catat jalur yang dipilih
    logger.info("[RECOVERY] Jalur cadangan terpilih: %s", " -> ".join(jalur))

    # Buat aturan berdasarkan jalur hasil Dijkstra
    aturan = turunkan_aturan(jalur)

    # Kirim aturan reroute ke Ryu
    for dpid, mac, port in aturan:
        body = bangun_body_add(
            dpid, REROUTE_PRIORITY, RECOVERY_COOKIE,
            {'eth_dst': mac},
            [{'type': 'OUTPUT', 'port': port}],
        )
        rest_client.kirim('/stats/flowentry/add', body)

    return len(aturan)



def turunkan_aturan(jalur):
    """Turunkan aturan flow untuk jalur utama atau jalur cadangan."""

    port_keluar = {
        ('s1', 's2'): 2,
        ('s2', 's1'): 1,
        ('s1', 's3'): 3,
        ('s3', 's1'): 1,
        ('s2', 's4'): 2,
        ('s4', 's2'): 1,
        ('s3', 's4'): 2,
        ('s4', 's3'): 2,
    }

    aturan = []

    # Aturan dari h1 menuju h2
    for asal, tujuan in zip(jalur, jalur[1:]):
        port = port_keluar[(asal, tujuan)]
        aturan.append((DPID[asal], H2_MAC, port))

    # Aturan dari h2 menuju h1
    jalur_balik = list(reversed(jalur))

    for asal, tujuan in zip(jalur_balik, jalur_balik[1:]):
        port = port_keluar[(asal, tujuan)]
        aturan.append((DPID[asal], H1_MAC, port))

    return aturan
