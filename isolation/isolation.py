"""Karantina port (Skenario A). Milik Anggota 4."""
from config import DPID, ISOLATION_COOKIE, ISOLATION_PRIORITY
from recovery import rest_client


def isolasi_port(switch, port, mac):
    """Pasang dua aturan drop berprioritas tinggi di `switch`:
    1) semua trafik MASUK dari `port`
    2) semua trafik BERTUJUAN `mac`
    actions kosong ([]) = drop.
    """
    dpid = DPID[switch]

    aturan = [
        {'in_port': port},
        {'eth_dst': mac},
    ]
    for match in aturan:
        body = {
            'dpid': dpid,
            'cookie': ISOLATION_COOKIE,
            'priority': ISOLATION_PRIORITY,
            'match': match,
            'actions': [],
        }
        rest_client.kirim('/stats/flowentry/add', body)
