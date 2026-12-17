"""Modul MRE (Monitoring-Reasoning-Execution), bagian Reasoning.

Tugasnya: menerima incident dari detektor, lalu memutuskan tindakan (decision).
Fungsi analisis_dan_putuskan() MURNI (tanpa jaringan, tanpa file), jadi mudah dites.
"""
from datetime import datetime

import config  # dibaca saat fungsi dipanggil, supaya tes bisa mengubah ENABLE_ISOLATION


def _pemakaian_cadangan(incident):
    """Ambil incident['backup_usage'] (persen). Tidak ada / bukan angka -> None."""
    nilai = incident.get('backup_usage')
    if isinstance(nilai, bool) or not isinstance(nilai, (int, float)):
        return None
    return nilai


def jalur_cadangan_layak_dari_incident(incident):
    """Murni: jalur cadangan layak bila pemakaiannya di bawah ambang (dalam persen)."""
    pakai = _pemakaian_cadangan(incident)
    if pakai is None:
        return False  # data tidak ada -> anggap tidak layak (hindari reroute buta)
    return pakai < config.CONGESTION_THRESHOLD * 100


def analisis_dan_putuskan(incident, jalur_cadangan_layak=None):
    """Terima satu incident (dictionary), kembalikan decision (dictionary).

    jalur_cadangan_layak: hanya dipakai untuk BANDWIDTH_CONGESTION (Skenario B).
      None  -> dihitung dari incident['backup_usage'] (persen, dari detektor).
      True/False -> dipakai apa adanya (untuk tes atau penentuan dari luar).
    """
    # Kerangka decision. Semua field kontrak selalu ada supaya modul lain tidak error.
    decision = {
        'incident': 'NORMAL',
        'action': 'MONITOR',
        'support_action': None,
        'isolate': None,
        'source': None,
        'target': None,
        'affected_switch': None,
        'affected_port': None,
        'detail': [],
        'reason': '',
        'status': 'APPROVED',
    }

    # Kasus 1: tidak ada incident -> jaringan normal
    if incident is None or incident.get('type') == 'NORMAL':
        decision['reason'] = 'Tidak ada insiden, jaringan normal. Cukup dipantau.'
        return decision

    # Salin informasi dari incident ke decision
    decision['incident'] = incident.get('type')
    decision['source'] = incident.get('source')
    decision['target'] = incident.get('target')
    decision['affected_switch'] = incident.get('affected_switch')
    decision['affected_port'] = incident.get('affected_port')
    decision['detail'] = incident.get('detail') or []

    tipe = incident.get('type')

    # Kasus 2: aturan forwarding diubah tanpa izin -> pulihkan baseline
    if tipe == 'ROUTING_MANIPULATION':
        decision['action'] = 'RESTORE_FLOW_RULES'
        suspect = incident.get('suspect')
        switch = incident.get('affected_switch')
        jumlah = len(decision['detail'])
        alasan = 'Ada %d flow rule di %s yang tidak ada di baseline.' % (jumlah, switch)
        if suspect and config.ENABLE_ISOLATION:
            decision['support_action'] = 'ISOLATE_PORT'
            decision['isolate'] = suspect
            alasan += ' Aturan palsu mengarah ke %s (%s port %s), port itu dikarantina.' % (
                suspect.get('host'), suspect.get('switch'), suspect.get('port'))
        elif suspect:
            alasan += ' Tersangka %s terdeteksi, tetapi isolasi dimatikan (ENABLE_ISOLATION=False).' % suspect.get('host')
        decision['reason'] = alasan

    # Kasus 3: link penuh -> alihkan trafik, tapi hanya bila jalur cadangan layak
    elif tipe == 'BANDWIDTH_CONGESTION':
        if jalur_cadangan_layak is None:
            jalur_cadangan_layak = jalur_cadangan_layak_dari_incident(incident)
        pakai = _pemakaian_cadangan(incident)
        if jalur_cadangan_layak:
            decision['action'] = 'REROUTE_TRAFFIC'
            info = ' (pemakaian %s%%)' % pakai if pakai is not None else ''
            decision['reason'] = 'Jalur utama macet dan jalur cadangan masih longgar%s, trafik dialihkan.' % info
        else:
            decision['action'] = 'MONITOR'
            if pakai is None:
                decision['reason'] = ('Jalur utama macet, tetapi data pemakaian jalur cadangan tidak ada, '
                                      'jadi dianggap tidak layak dan tidak dialihkan.')
            else:
                decision['reason'] = ('Jalur utama macet tetapi jalur cadangan tidak layak (pemakaian %s%%), '
                                      'jadi tidak dialihkan (hindari reroute buta).' % pakai)

    # Kasus 4: tipe tidak dikenal -> jangan bertindak
    else:
        decision['action'] = 'MONITOR'
        decision['reason'] = 'Tipe insiden tidak dikenal (%s), hanya dipantau.' % tipe

    return decision


def catat_audit(decision, path=None):
    """Tambah satu baris ke audit.log: timestamp | incident | action | support_action | reason."""
    # Nama file dari config.py bila ada; kalau tidak, pakai 'audit.log'.
    path = path or getattr(config, 'AUDIT_LOG_FILE', 'audit.log')
    waktu = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    baris = ' | '.join([
        waktu,
        str(decision.get('incident')),
        str(decision.get('action')),
        str(decision.get('support_action')),
        str(decision.get('reason')),
    ])
    with open(path, 'a', encoding='utf-8') as f:  # 'a' = append, tidak menimpa baris lama
        f.write(baris + '\n')
    return baris