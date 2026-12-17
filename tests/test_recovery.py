import pytest

from config import (BASELINE_COOKIE, BASELINE_PRIORITY, H2_MAC, H3_MAC,
                    ISOLATION_COOKIE, ISOLATION_PRIORITY)
from recovery import rest_client
from recovery.recovery import (bangun_body_add, hapus_flow_palsu,
                               hitung_jalur, pasang_baseline, pulihkan)


@pytest.fixture
def terkirim(monkeypatch):
    """Ganti kirim() dengan perekam, jadi tidak butuh Ryu."""
    log = []
    monkeypatch.setattr(rest_client, 'kirim',
                        lambda path, body: log.append((path, body)))
    return log


def test_bangun_body_add():
    body = bangun_body_add(2, 10, 47710, {'eth_dst': H2_MAC},
                           [{'type': 'OUTPUT', 'port': 2}])
    assert body == {
        'dpid': 2, 'cookie': 47710, 'priority': 10,
        'match': {'eth_dst': H2_MAC},
        'actions': [{'type': 'OUTPUT', 'port': 2}],
    }


def test_pasang_baseline_s2(terkirim):
    assert pasang_baseline(2) == 3
    assert all(p == '/stats/flowentry/add' for p, _ in terkirim)
    assert all(b['dpid'] == 2 and b['cookie'] == BASELINE_COOKIE
               and b['priority'] == BASELINE_PRIORITY for _, b in terkirim)


def test_pasang_baseline_s3_tidak_ada_aturan(terkirim):
    assert pasang_baseline(3) == 0
    assert terkirim == []


def test_hapus_flow_palsu(terkirim):
    detail = [{'priority': 100, 'match': {'eth_dst': H2_MAC}}]
    assert hapus_flow_palsu(2, detail) == 1
    assert terkirim == [('/stats/flowentry/delete_strict',
                         {'dpid': 2, 'priority': 100,
                          'match': {'eth_dst': H2_MAC}})]


def _decision(dengan_isolasi):
    return {
        'incident': 'ROUTING_MANIPULATION', 'action': 'RESTORE_FLOW_RULES',
        'support_action': 'ISOLATE_PORT' if dengan_isolasi else None,
        'isolate': {'switch': 's2', 'port': 3, 'host': 'h3'} if dengan_isolasi else None,
        'source': 's1', 'target': 's4',
        'affected_switch': 's2', 'affected_port': None,
        'detail': [{'priority': 100, 'match': {'eth_dst': H2_MAC}}],
        'reason': 'tes', 'status': 'APPROVED',
    }


def test_pulihkan_urutan_dengan_isolasi(terkirim):
    hasil = pulihkan(_decision(True))
    paths = [p for p, _ in terkirim]

    assert paths == (['/stats/flowentry/add'] * 2
                     + ['/stats/flowentry/delete_strict']
                     + ['/stats/flowentry/add'] * 3)
    assert terkirim[0][1]['match'] == {'in_port': 3}
    assert terkirim[1][1]['match'] == {'eth_dst': H3_MAC}
    assert all(b['priority'] == ISOLATION_PRIORITY
               and b['cookie'] == ISOLATION_COOKIE and b['actions'] == []
               for _, b in terkirim[:2])
    assert hasil == {'isolasi': True, 'dihapus': 1, 'baseline_dipasang': 3}


def test_pulihkan_tanpa_isolasi(terkirim):
    hasil = pulihkan(_decision(False))
    paths = [p for p, _ in terkirim]
    assert paths == (['/stats/flowentry/delete_strict']
                     + ['/stats/flowentry/add'] * 3)
    assert hasil['isolasi'] is False


def test_kirim_dry_run(monkeypatch, capsys):
    monkeypatch.setenv('DRY_RUN', '1')
    assert rest_client.kirim('/stats/flowentry/add', {'dpid': 1}) is None
    assert '/stats/flowentry/add' in capsys.readouterr().out


def test_hitung_jalur_hindari_edge_macet():
    assert hitung_jalur(('s1', 's2')) == ['s1', 's3', 's4']




from config import RECOVERY_COOKIE, H1_MAC
from recovery.recovery import alihkan_ke_cadangan


def test_alihkan_ke_cadangan(terkirim):
    assert alihkan_ke_cadangan() == 4
    assert all(p == '/stats/flowentry/add' for p, _ in terkirim)
    assert all(b['priority'] == 20 and b['cookie'] == RECOVERY_COOKIE
               for _, b in terkirim)
    isi = {(b['dpid'], b['match']['eth_dst'], b['actions'][0]['port'])
           for _, b in terkirim}
    assert isi == {(1, H2_MAC, 3), (3, H2_MAC, 2),
                   (3, H1_MAC, 1), (4, H1_MAC, 2)}

