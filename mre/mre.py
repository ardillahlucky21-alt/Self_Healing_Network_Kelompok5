"""Modul MRE (Monitoring-Reasoning-Execution), bagian Reasoning.

Tugasnya: menerima incident dari detektor, lalu memutuskan tindakan (decision).
Fungsi analisis_dan_putuskan() MURNI (tanpa jaringan, tanpa file), jadi mudah dites.
"""
from datetime import datetime

import config  # dibaca saat fungsi dipanggil, supaya tes bisa mengubah ENABLE_ISOLATION


def analisis_dan_putuskan(incident, jalur_cadangan_layak=False):
    """Terima satu incident (dictionary), kembalikan decision (dictionary).

    jalur_cadangan_layak: hanya dipakai untuk BANDWIDTH_CONGESTION (Skenario B).
    Nilainya dihitung pihak lain (cek utilisasi port jalur cadangan), bukan di sini.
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
        if jalur_cadangan_layak:
            decision['action'] = 'REROUTE_TRAFFIC'
            decision['reason'] = 'Jalur utama macet dan jalur cadangan masih longgar, trafik dialihkan.'
        else:
            decision['action'] = 'MONITOR'
            decision['reason'] = 'Jalur utama macet tetapi jalur cadangan tidak layak, jadi tidak dialihkan (hindari reroute buta).'

    # Kasus 4: tipe tidak dikenal -> jangan bertindak
    else:
        decision['action'] = 'MONITOR'
        decision['reason'] = 'Tipe insiden tidak dikenal (%s), hanya dipantau.' % tipe

    return decision


def catat_audit(decision, path=None):
    """Tambah satu baris ke audit.log: timestamp | incident | action | support_action | reason."""
    path = path or config.AUDIT_LOG_FILE  # nama file dari config.py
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
