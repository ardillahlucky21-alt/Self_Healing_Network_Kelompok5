"""Unit test pytest untuk detection/detector.py (format asli Ryu 4.34)."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

import config
from detection import detector
from detection.detector import cek_flow_rule, cek_kemacetan, cek_semua

TESTS_DIR = Path(__file__).parent


def _muat_sample(nama_file):
    with open(TESTS_DIR / nama_file, encoding='utf-8') as f:
        return json.load(f)


def _flow_baseline_s2():
    return [
        {'priority': 65535, 'cookie': 0,
         'match': {'dl_dst': '01:80:c2:00:00:0e', 'dl_type': 35020},
         'actions': ['OUTPUT:CONTROLLER']},
        {'priority': 10, 'cookie': 47710,
         'match': {'dl_dst': config.H2_MAC}, 'actions': ['OUTPUT:2']},
        {'priority': 10, 'cookie': 47710,
         'match': {'dl_dst': config.H1_MAC}, 'actions': ['OUTPUT:1']},
        {'priority': 10, 'cookie': 47710,
         'match': {'dl_dst': config.H3_MAC}, 'actions': ['OUTPUT:3']},
        {'priority': 0, 'cookie': 0,
         'match': {}, 'actions': ['OUTPUT:CONTROLLER']},
    ]


# ---------------------------------------------------------------------------
# 1. Pengujian pada berkas sample ASLI dari Ryu (Anggota 1)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('nama_file', [
    'sample_flow_s1.json',
    'sample_flow_s2.json',
    'sample_flow_s3.json',
    'sample_flow_s4.json',
])
def test_sample_ryu_normal_kosong(nama_file):
    data = _muat_sample(nama_file)
    assert cek_flow_rule(data) == []


def test_sample_ryu_s2_rogue_terdeteksi():
    data = _muat_sample('sample_flow_s2_rogue.json')
    hasil = cek_flow_rule(data)

    assert len(hasil) == 1
    inc = hasil[0]
    assert inc['type'] == 'ROUTING_MANIPULATION'
    assert inc['source'] == config.SOURCE_NODE
    assert inc['target'] == config.TARGET_NODE
    assert inc['affected_switch'] == 's2'
    assert inc['affected_port'] == 3
    assert inc['detail'] == [{
        'priority': 100,
        'match': {'dl_dst': config.H2_MAC},
    }]
    assert inc['suspect'] == {
        'host': 'h3',
        'switch': 's2',
        'port': 3,
    }


# ---------------------------------------------------------------------------
# 2. Pengujian aturan sistem & variasi format OpenFlow
# ---------------------------------------------------------------------------
def test_normal_dengan_cookie_pemulihan_dan_isolasi():
    flows = {
        '2': _flow_baseline_s2() + [
            {'priority': 10, 'cookie': config.RECOVERY_COOKIE,
             'match': {'dl_dst': config.H2_MAC}, 'actions': ['OUTPUT:3']},
            {'priority': 200, 'cookie': config.ISOLATION_COOKIE,
             'match': {'in_port': 3}, 'actions': []},
        ]
    }
    assert cek_flow_rule(flows) == []


def test_cadangan_field_openflow_baru_eth_dst_dan_eth_type():
    flows = {
        '2': [
            {'priority': 65535, 'cookie': 0,
             'match': {'eth_dst': '01:80:c2:00:00:0e', 'eth_type': 35020},
             'actions': ['OUTPUT:CONTROLLER']},
            {'priority': 10, 'cookie': 47710,
             'match': {'eth_dst': config.H2_MAC}, 'actions': ['OUTPUT:2']},
            {'priority': 10, 'cookie': 47710,
             'match': {'eth_dst': config.H1_MAC}, 'actions': ['OUTPUT:1']},
            {'priority': 10, 'cookie': 47710,
             'match': {'eth_dst': config.H3_MAC}, 'actions': ['OUTPUT:3']},
            {'priority': 0, 'cookie': 0,
             'match': {}, 'actions': ['OUTPUT:CONTROLLER']},
        ]
    }
    assert cek_flow_rule(flows) == []


def test_manipulasi_ke_port_trunk_bukan_edge_suspect_none():
    flows = {
        '1': [
            {'priority': 100, 'cookie': 0,
             'match': {'dl_dst': config.H2_MAC}, 'actions': ['OUTPUT:3']},
        ]
    }
    hasil = cek_flow_rule(flows)
    assert len(hasil) == 1
    assert hasil[0]['affected_switch'] == 's1'
    assert hasil[0]['affected_port'] == 3
    assert hasil[0]['suspect'] is None


def test_aksi_output_controller_diabaikan_sebagai_port():
    flows = {
        '2': [
            {'priority': 50, 'cookie': 0,
             'match': {'dl_dst': config.H2_MAC}, 'actions': ['OUTPUT:CONTROLLER']},
        ]
    }
    hasil = cek_flow_rule(flows)
    assert len(hasil) == 1
    assert hasil[0]['affected_port'] is None
    assert hasil[0]['suspect'] is None


# ---------------------------------------------------------------------------
# 3. Pengujian Skenario B (cek_kemacetan) & cek_semua
# ---------------------------------------------------------------------------
def test_kemacetan_di_bawah_ambang_normal():
    # 5 Mbps pada link 10 Mbps (50% < 80%)
    sebelum = [{'port_no': 2, 'tx_bytes': 1_000_000}]
    sekarang = [{'port_no': 2, 'tx_bytes': 1_000_000 + 1_250_000}]  # 5 Mbps * 2s
    assert cek_kemacetan(sekarang, sebelum, selisih_detik=2, no_port=2) is None


def test_kemacetan_melebihi_ambang_terdeteksi():
    # 9 Mbps pada link 10 Mbps (90% >= 80%)
    sebelum = [{'port_no': 2, 'tx_bytes': 1_000_000}]
    sekarang = [{'port_no': 2, 'tx_bytes': 1_000_000 + 2_250_000}]  # 9 Mbps * 2s
    inc = cek_kemacetan(sekarang, sebelum, selisih_detik=2, no_port=2, switch='s1')
    assert inc is not None
    assert inc['type'] == 'BANDWIDTH_CONGESTION'
    assert inc['affected_switch'] == 's1'
    assert inc['affected_port'] == 2
    assert inc['bandwidth_usage'] == 90.0


def test_kemacetan_counter_reset_aman():
    sebelum = [{'port_no': 2, 'tx_bytes': 9_000_000}]
    sekarang = [{'port_no': 2, 'tx_bytes': 100}]
    assert cek_kemacetan(sekarang, sebelum, selisih_detik=2, no_port=2) is None


def test_kemacetan_input_tidak_valid():
    stats = [{'port_no': 2, 'tx_bytes': 1000}]
    with pytest.raises(ValueError):
        cek_kemacetan(stats, stats, selisih_detik=0, no_port=2)
    with pytest.raises(ValueError):
        cek_kemacetan(stats, stats, selisih_detik=2, no_port=99)


def test_cek_semua_memanggil_ambil_flow():
    flows = {d: _muat_sample('sample_flow_s%d.json' % d)[str(d)] for d in (1, 3, 4)}
    flows[2] = _muat_sample('sample_flow_s2_rogue.json')['2']
    with patch('detection.detector.ambil_flow', side_effect=flows.get), \
         patch('detection.detector.cek_kemacetan_live', return_value=None):
        hasil = cek_semua()
    assert len(hasil) == 1
    assert hasil[0]['affected_switch'] == 's2'
    assert hasil[0]['suspect']['host'] == 'h3'


# ---------------------------------------------------------------------------
# 4. Aturan baseline diubah atau dihapus
# ---------------------------------------------------------------------------
def test_baseline_diubah_aksinya_terdeteksi():
    flows = _flow_baseline_s2()
    flows[1]['actions'] = ['OUTPUT:3']          # tujuan h2 dibelokkan ke h3
    hasil = cek_flow_rule({'2': flows})
    assert len(hasil) == 1
    assert hasil[0]['detail'] == [{'priority': 10, 'match': {'dl_dst': config.H2_MAC}}]
    assert hasil[0]['affected_port'] == 3
    assert hasil[0]['suspect']['host'] == 'h3'


@pytest.mark.parametrize('aksi', [[], ['OUTPUT:2', 'OUTPUT:3']])
def test_baseline_jadi_drop_atau_disalin_terdeteksi(aksi):
    flows = _flow_baseline_s2()
    flows[1]['actions'] = aksi
    hasil = cek_flow_rule({'2': flows})
    assert len(hasil) == 1
    if aksi:
        assert hasil[0]['suspect']['host'] == 'h3'


def test_baseline_dihapus_terdeteksi():
    flows = _flow_baseline_s2()
    del flows[1]                                # aturan tujuan h2 hilang
    hasil = cek_flow_rule({'2': flows})
    assert len(hasil) == 1
    assert hasil[0]['detail'] == [{'priority': 10, 'match': {'dl_dst': config.H2_MAC}}]
    assert hasil[0]['affected_port'] is None
    assert hasil[0]['suspect'] is None


def test_flow_table_kosong_semua_baseline_hilang():
    hasil = cek_flow_rule({'1': [], '3': []})   # s3 memang tanpa baseline
    assert [i['affected_switch'] for i in hasil] == ['s1']
    assert len(hasil[0]['detail']) == 3


# ---------------------------------------------------------------------------
# 5. Kemacetan live (data tiruan, format dari sample Ryu)
# ---------------------------------------------------------------------------
def _stats(utama, cadangan=0):
    return [{'port_no': 'LOCAL', 'tx_bytes': 0},
            {'port_no': 2, 'tx_bytes': utama},
            {'port_no': 3, 'tx_bytes': cadangan}]


def _jalankan_live(pembacaan):
    detector.reset_pembacaan()
    waktu = [100.0 + 2 * i for i in range(len(pembacaan))]
    with patch('detection.detector.ambil_port_stats', side_effect=pembacaan), \
         patch('detection.detector.time.monotonic', side_effect=waktu):
        return [detector.cek_kemacetan_live() for _ in pembacaan]


def test_live_pembacaan_pertama_tidak_melapor():
    assert _jalankan_live([_stats(999_000_000)]) == [None]


def test_live_di_bawah_ambang():
    assert _jalankan_live([_stats(0), _stats(1_250_000)]) == [None, None]


def test_live_di_atas_ambang_dengan_backup_usage():
    inc = _jalankan_live([_stats(0, 0), _stats(2_250_000, 1_250_000)])[1]
    assert inc['type'] == 'BANDWIDTH_CONGESTION'
    assert (inc['affected_switch'], inc['affected_port']) == ('s1', 2)
    assert inc['bandwidth_usage'] == 90.0
    assert inc['backup_usage'] == 10.0          # 5 Mbps dari 50 Mbps
    assert inc['latency'] is None and inc['packet_loss'] is None


def test_live_counter_reset_aman():
    assert _jalankan_live([_stats(9_000_000), _stats(100)]) == [None, None]


def test_live_counter_cadangan_reset_jadi_none():
    inc = _jalankan_live([_stats(0, 5_000_000), _stats(2_250_000, 10)])[1]
    assert inc['backup_usage'] is None


@pytest.mark.parametrize('nama', ['idle', 'beban_a', 'beban_b'])
def test_format_asli_port_stats_terbaca(nama):
    data = _muat_sample('sample_port_s1_%s.json' % nama)['1']
    assert detector._tx_bytes(data, 2) > 0
    assert detector._tx_bytes(data, 3) > 0


def test_cek_semua_port_gagal_routing_tetap_dilaporkan():
    with patch('detection.detector.ambil_flow', return_value=[]), \
         patch('detection.detector.ambil_port_stats', side_effect=RuntimeError('mati')):
        hasil = cek_semua()
    assert [i['affected_switch'] for i in hasil] == ['s1', 's2', 's4']
