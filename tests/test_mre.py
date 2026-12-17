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


def buat_kemacetan(**tambahan):
    inc = {'type': 'BANDWIDTH_CONGESTION', 'source': 's1', 'target': 's4',
           'affected_switch': 's1', 'affected_port': 2, 'detail': []}
    inc.update(tambahan)
    return inc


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
    d = analisis_dan_putuskan(buat_kemacetan(), jalur_cadangan_layak=True)
    assert d['action'] == 'REROUTE_TRAFFIC'


def test_kemacetan_tidak_layak():
    d = analisis_dan_putuskan(buat_kemacetan(), jalur_cadangan_layak=False)
    assert d['action'] == 'MONITOR'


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


# --- Skenario B: jalur_cadangan_layak dihitung dari incident['backup_usage'] ---
def test_cadangan_longgar_dari_backup_usage():
    d = analisis_dan_putuskan(buat_kemacetan(backup_usage=20.0))
    assert d['action'] == 'REROUTE_TRAFFIC'


def test_cadangan_penuh_dari_backup_usage():
    d = analisis_dan_putuskan(buat_kemacetan(backup_usage=95.0))
    assert d['action'] == 'MONITOR'


def test_field_backup_usage_tidak_ada():
    d = analisis_dan_putuskan(buat_kemacetan())
    assert d['action'] == 'MONITOR'
    assert 'tidak ada' in d['reason']


def test_tepat_di_ambang_dianggap_tidak_layak():
    batas = config.CONGESTION_THRESHOLD * 100
    d = analisis_dan_putuskan(buat_kemacetan(backup_usage=batas))
    assert d['action'] == 'MONITOR'


def test_parameter_eksplisit_mengalahkan_incident():
    d = analisis_dan_putuskan(buat_kemacetan(backup_usage=95.0), jalur_cadangan_layak=True)
    assert d['action'] == 'REROUTE_TRAFFIC'