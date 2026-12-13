import config
from mre.mre import analisis_dan_putuskan, catat_audit


def buat_incident(suspect=None):
    return {
        'type': 'ROUTING_MANIPULATION', 'source': 's1', 'target': 's4',
        'affected_switch': 's2', 'affected_port': None,
        'latency': None, 'packet_loss': None, 'bandwidth_usage': None,
        'detail': [{'priority': 100, 'match': {'eth_dst': config.H2_MAC}}],
        'suspect': suspect, 'timestamp': '2026-12-13 21:00:00',
    }


SUSPECT = {'host': 'h3', 'switch': 's2', 'port': 3}


def test_normal_none():
    d = analisis_dan_putuskan(None)
    assert d['action'] == 'MONITOR' and d['status'] == 'APPROVED'


def test_normal_type_normal():
    d = analisis_dan_putuskan({'type': 'NORMAL'})
    assert d['action'] == 'MONITOR' and d['support_action'] is None


def test_routing_tanpa_suspect():
    d = analisis_dan_putuskan(buat_incident(suspect=None))
    assert d['action'] == 'RESTORE_FLOW_RULES'
    assert d['support_action'] is None and d['isolate'] is None
    assert d['affected_switch'] == 's2' and d['reason']


def test_routing_dengan_suspect(monkeypatch):
    monkeypatch.setattr(config, 'ENABLE_ISOLATION', True)
    d = analisis_dan_putuskan(buat_incident(suspect=SUSPECT))
    assert d['action'] == 'RESTORE_FLOW_RULES'
    assert d['support_action'] == 'ISOLATE_PORT'
    assert d['isolate'] == SUSPECT


def test_isolasi_dimatikan(monkeypatch):
    monkeypatch.setattr(config, 'ENABLE_ISOLATION', False)
    d = analisis_dan_putuskan(buat_incident(suspect=SUSPECT))
    assert d['action'] == 'RESTORE_FLOW_RULES'
    assert d['support_action'] is None and d['isolate'] is None


def test_kemacetan_layak():
    inc = {'type': 'BANDWIDTH_CONGESTION', 'source': 's1', 'target': 's4',
           'affected_switch': 's1', 'affected_port': 2, 'detail': []}
    assert analisis_dan_putuskan(inc, jalur_cadangan_layak=True)['action'] == 'REROUTE_TRAFFIC'


def test_kemacetan_tidak_layak():
    inc = {'type': 'BANDWIDTH_CONGESTION', 'source': 's1', 'target': 's4',
           'affected_switch': 's1', 'affected_port': 2, 'detail': []}
    assert analisis_dan_putuskan(inc, jalur_cadangan_layak=False)['action'] == 'MONITOR'


def test_tipe_tidak_dikenal():
    d = analisis_dan_putuskan({'type': 'ANEH'})
    assert d['action'] == 'MONITOR'


def test_catat_audit(tmp_path):
    f = tmp_path / 'audit.log'
    d = analisis_dan_putuskan(buat_incident(suspect=SUSPECT))
    catat_audit(d, path=str(f))
    catat_audit(d, path=str(f))
    baris = f.read_text(encoding='utf-8').strip().split('\n')
    assert len(baris) == 2  # ditambah, bukan ditimpa
    assert 'RESTORE_FLOW_RULES' in baris[0] and 'ISOLATE_PORT' in baris[0]
