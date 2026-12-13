"""Tes detector.py dengan data tiruan (tanpa Ryu/Mininet).
Jalankan dari akar repo:  python -m pytest -q
# ASUMSI: bentuk flow di bawah = tebakan format Ryu. Setelah ada
# tests/sample_flow_s1.json dari Anggota 1, samakan make_flow() dengan file itu."""
import sys
import types

import pytest

import config
from detection import detector

ADA_ISOLASI = hasattr(config, 'ISOLATION_COOKIE')
ADA_EDGE = hasattr(config, 'EDGE_PORTS')


def make_flow(priority, eth_dst=None, out=None, cookie=0, match=None, aksi=None):
    m = dict(match) if match is not None else {}
    if eth_dst is not None:
        m['eth_dst'] = eth_dst
    if aksi is None:
        aksi = ['OUTPUT:%d' % out] if out is not None else []
    return {'priority': priority, 'cookie': cookie, 'match': m, 'actions': aksi,
            'packet_count': 7, 'byte_count': 700, 'duration_sec': 12}


TABLE_MISS = make_flow(config.TABLE_MISS_PRIORITY, aksi=['OUTPUT:CONTROLLER'])
LLDP = make_flow(65535, match={'eth_type': config.LLDP_ETH_TYPE},
                 aksi=['OUTPUT:CONTROLLER'])


def flows_normal():
    """Kondisi normal: persis config.BASELINE + table-miss di semua switch."""
    hasil = {}
    for dpid in config.DPID.values():
        hasil[dpid] = [TABLE_MISS] + [
            make_flow(config.BASELINE_PRIORITY, mac, port,
                      cookie=config.BASELINE_COOKIE)
            for mac, port in config.BASELINE.get(dpid, [])]
    return hasil


# (a) kondisi normal
def test_normal_tidak_ada_incident():
    assert detector.cek_flow_rule(flows_normal()) == []


# (b) aturan palsu di s2 -> 1 incident, tersangka h3
@pytest.mark.skipif(not ADA_EDGE, reason='config.EDGE_PORTS belum ada')
def test_aturan_palsu_di_s2():
    flows = flows_normal()
    flows[2].append(make_flow(100, config.H2_MAC, 3))
    hasil = detector.cek_flow_rule(flows)
    assert len(hasil) == 1
    inc = hasil[0]
    assert inc['type'] == 'ROUTING_MANIPULATION'
    assert (inc['source'], inc['target']) == ('s1', 's4')
    assert inc['affected_switch'] == 's2'
    assert inc['affected_port'] == 3
    assert inc['detail'] == [{'priority': 100, 'match': {'eth_dst': config.H2_MAC}}]
    assert inc['suspect'] == {'host': 'h3', 'switch': 's2', 'port': 3}
    assert inc['latency'] is None and inc['bandwidth_usage'] is None


# (c) table-miss dan LLDP diabaikan
def test_table_miss_dan_lldp_diabaikan():
    flows = flows_normal()
    for dpid in flows:
        flows[dpid] += [LLDP]
    assert detector.cek_flow_rule(flows) == []


# (d) flow ber-ISOLATION_COOKIE (dan RECOVERY_COOKIE) diabaikan
@pytest.mark.skipif(not ADA_ISOLASI, reason='config.ISOLATION_COOKIE belum ada')
def test_cookie_isolasi_dan_recovery_diabaikan():
    flows = flows_normal()
    flows[2].append(make_flow(200, match={'in_port': 3}, cookie=config.ISOLATION_COOKIE))
    flows[1].append(make_flow(20, config.H2_MAC, 3, cookie=config.RECOVERY_COOKIE))
    assert detector.cek_flow_rule(flows) == []


def test_kunci_dpid_string_diterima():
    flows = {str(k): v for k, v in flows_normal().items()}
    flows['2'].append(make_flow(100, config.H2_MAC, 3))
    assert detector.cek_flow_rule(flows)[0]['affected_switch'] == 's2'


def test_prioritas_baseline_tapi_mac_asing_dianggap_palsu():
    flows = flows_normal()
    flows[1].append(make_flow(config.BASELINE_PRIORITY, 'aa:bb:cc:dd:ee:ff', 2))
    assert len(detector.cek_flow_rule(flows)) == 1


@pytest.mark.skipif(not ADA_EDGE, reason='config.EDGE_PORTS belum ada')
def test_belokan_ke_host_yang_benar_bukan_suspect():
    flows = flows_normal()
    flows[4].append(make_flow(100, config.H2_MAC, 3))   # port 3 s4 memang h2
    inc = detector.cek_flow_rule(flows)[0]
    assert inc['affected_switch'] == 's4' and inc['suspect'] is None


def test_aksi_berbentuk_dict_tetap_terbaca():
    flow = make_flow(100, config.H2_MAC, aksi=[{'type': 'OUTPUT', 'port': 3}])
    assert detector._port_keluar(flow) == 3


def test_hanya_satu_incident_per_switch():
    flows = flows_normal()
    flows[2] += [make_flow(100, config.H2_MAC, 3), make_flow(101, config.H1_MAC, 3)]
    hasil = detector.cek_flow_rule(flows)
    assert len(hasil) == 1 and len(hasil[0]['detail']) == 2


# ---- BONUS: kemacetan ----
def stats(tx_bytes, port=2):
    return [{'port_no': 1, 'tx_bytes': 0}, {'port_no': port, 'tx_bytes': tx_bytes}]


def byte_untuk(utilisasi, detik):
    return int(utilisasi * config.PRIMARY_BW * 1_000_000 / 8 * detik)


def test_kemacetan_di_atas_ambang():
    inc = detector.cek_kemacetan(stats(byte_untuk(0.95, 3)), stats(0), 3, 2)
    assert inc['type'] == 'BANDWIDTH_CONGESTION'
    assert inc['affected_switch'] == 's1' and inc['affected_port'] == 2
    assert inc['bandwidth_usage'] == pytest.approx(95.0, abs=0.01)


def test_kemacetan_di_bawah_ambang_none():
    assert detector.cek_kemacetan(stats(byte_untuk(0.5, 3)), stats(0), 3, 2) is None


def test_counter_reset_tidak_dianggap_macet():
    assert detector.cek_kemacetan(stats(10), stats(10_000_000), 3, 2) is None


def test_kemacetan_input_salah():
    with pytest.raises(ValueError):
        detector.cek_kemacetan(stats(1), stats(0), 0, 2)
    with pytest.raises(ValueError):
        detector.cek_kemacetan(stats(1), stats(0), 3, 9)


# ---- ambil_flow dengan 'requests' palsu (BUKAN bukti ke Ryu asli) ----
def _requests_palsu(monkeypatch, payload=None, error=False):
    modul = types.ModuleType('requests')

    class RequestException(Exception):
        pass

    class Respons:
        def raise_for_status(self):
            pass

        def json(self):
            return payload

    def get(url, timeout=None):
        if error:
            raise RequestException('koneksi ditolak')
        modul.url_terakhir = url
        return Respons()

    modul.RequestException, modul.get = RequestException, get
    monkeypatch.setitem(sys.modules, 'requests', modul)
    return modul


def test_ambil_flow_memakai_kunci_string(monkeypatch):
    m = _requests_palsu(monkeypatch, {'2': [TABLE_MISS]})
    assert detector.ambil_flow(2) == [TABLE_MISS]
    assert m.url_terakhir.endswith('/stats/flow/2')


def test_ambil_flow_pesan_error_jelas(monkeypatch):
    _requests_palsu(monkeypatch, error=True)
    with pytest.raises(RuntimeError, match='ryu-manager'):
        detector.ambil_flow(1)
