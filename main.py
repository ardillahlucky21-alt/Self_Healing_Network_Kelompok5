"""main.py: perangkai siklus DETECT -> ANALYZE -> DECIDE -> ACT -> VERIFY.

USE_DUMMY = True  : memakai fungsi tiruan (stub), jalan di laptop mana pun tanpa Mininet/Ryu.
USE_DUMMY = False : memakai modul asli; yang belum ada kembali ke stub dan DIPERINGATKAN.

Mode asli dijalankan di laptop demo (Debian): sudo /usr/bin/python3 main.py
"""
import time
from datetime import datetime

import config
from mre.mre import analisis_dan_putuskan, catat_audit

USE_DUMMY = True        # ganti ke False hanya di laptop demo, setelah modul asli ada
MAX_SIKLUS_DUMMY = 4    # mode dummy berhenti sendiri setelah sekian siklus
JEDA_SETELAH_BASELINE = 2   # detik, beri waktu switch memproses aturan sebelum ping pertama


def log(tag, pesan):
    """Satu format log untuk semua: [TAG] pesan."""
    print('[%s] %s' % (tag, pesan), flush=True)


# ---------------------------------------------------------------------------
# STUB (fungsi tiruan). Hasilnya BUKAN pengukuran nyata.
# ---------------------------------------------------------------------------
_status_dummy = {'siklus': 0, 'diserang': False}


def cek_semua_stub():
    """Tiruan detektor: siklus ke-2 berpura-pura ada aturan palsu di s2."""
    _status_dummy['siklus'] += 1
    if _status_dummy['siklus'] == 2:
        _status_dummy['diserang'] = True
    if not _status_dummy['diserang']:
        return []
    return [{
        'type': 'ROUTING_MANIPULATION', 'source': 's1', 'target': 's4',
        'affected_switch': 's2', 'affected_port': None,
        'latency': None, 'packet_loss': None, 'bandwidth_usage': None,
        'detail': [{'priority': 100, 'match': {'eth_dst': config.H2_MAC}}],
        'suspect': {'host': 'h3', 'switch': 's2', 'port': 3},
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    }]


def pulihkan_stub(decision):
    """Tiruan recovery: anggap serangan sudah dibersihkan."""
    _status_dummy['diserang'] = False
    return True


def verifikasi_ping_stub(net):
    """Tiruan verifier: angka karangan, hanya untuk mengisi format log."""
    return {'ok': True, 'loss': 0.0, 'latency': 0.0}


def verifikasi_isolasi_stub(net):
    """Tiruan: pura-pura ping dari host terisolasi ke h1 gagal (loss 100%)."""
    return {'ok': True, 'loss': 100.0, 'latency': None}


# ---------------------------------------------------------------------------
# Pilih modul asli atau stub. Tiap modul dicoba sendiri-sendiri.
# ---------------------------------------------------------------------------
cek_semua, pulihkan, verifikasi_ping = cek_semua_stub, pulihkan_stub, verifikasi_ping_stub
verifikasi_isolasi = verifikasi_isolasi_stub
pasang_baseline = None
build = None
masih_stub = []   # nama modul yang belum asli (dipakai untuk peringatan)

if not USE_DUMMY:
    try:
        from detection.detector import cek_semua  # fungsi ada di detector.py Anggota 2
    except ImportError:
        masih_stub.append('detector')
    try:
        from recovery.recovery import pulihkan, pasang_baseline  # ASUMSI: nama dari blueprint (Anggota 4)
    except ImportError:
        masih_stub.append('recovery')
    try:
        from verification.verifier import verifikasi_ping  # ASUMSI: nama dari blueprint (Anggota 4)
    except ImportError:
        masih_stub.append('verifier')
    try:
        from verification.verifier import verifikasi_isolasi  # ASUMSI: verifikasi_isolasi(net) dari blueprint 7A
    except ImportError:
        masih_stub.append('verifikasi_isolasi')
    try:
        from topology.diamond import build  # build(wait=True) -> objek net yang sudah start()
    except ImportError:
        masih_stub.append('topology (Mininet)')


def siapkan_jaringan():
    """Bangun Mininet, pasang baseline, lalu ping awal. Mengembalikan net atau None."""
    if USE_DUMMY or build is None:
        return None
    net = build()  # sudah start() dan menunggu switch terhubung ke Ryu (maks 20 detik)
    if pasang_baseline is not None:
        for dpid in config.BASELINE:  # s1, s2, s4 (s3 sengaja tanpa aturan)
            pasang_baseline(dpid)  # ASUMSI: pasang_baseline(dpid) sesuai blueprint
    else:
        log('INFO', 'pasang_baseline belum ada; mengandalkan baseline_app.py dari Ryu')
    time.sleep(JEDA_SETELAH_BASELINE)
    awal = verifikasi_ping(net)
    log('VERIFY', 'Kondisi awal, ping h1 ke h2: loss %s%%, latency %s ms' % (
        awal.get('loss'), awal.get('latency')))
    return net


def main():
    if USE_DUMMY:
        log('INFO', 'MODE DUMMY: semua hasil di bawah ini tiruan, bukan pengukuran nyata')
    elif masih_stub:
        log('PERINGATAN', 'MODE CAMPURAN: masih stub untuk %s. Hasil bukan pengukuran penuh.' %
            ', '.join(masih_stub))
    net = siapkan_jaringan()
    siklus = 0
    try:
        while True:
            siklus += 1
            try:
                incidents = cek_semua()
            except Exception as e:  # Ryu belum siap / mati: catat, coba lagi siklus berikutnya
                log('ERROR', 'Detektor gagal: %s' % e)
                time.sleep(config.POLL_INTERVAL)
                continue
            for incident in incidents:
                mulai = time.monotonic()
                log('DETECT', '%s: %s' % (incident.get('affected_switch'), incident.get('detail')))

                decision = analisis_dan_putuskan(incident)  # jalur_cadangan_layak: nanti untuk Skenario B
                suspect = incident.get('suspect')
                if suspect:
                    log('ANALYZE', 'Insiden: %s di %s, tersangka %s (%s port %s)' % (
                        incident['type'], incident['affected_switch'],
                        suspect.get('host'), suspect.get('switch'), suspect.get('port')))
                else:
                    log('ANALYZE', 'Insiden: %s di %s' % (incident['type'], incident['affected_switch']))

                aksi = decision['action']
                if decision.get('support_action'):
                    aksi += ' + %s %s:%s' % (decision['support_action'],
                                             decision['isolate'].get('switch'),
                                             decision['isolate'].get('port'))
                log('DECIDE', 'Aksi: %s. Alasan: %s' % (aksi, decision['reason']))
                catat_audit(decision)

                if decision['action'] == 'MONITOR':
                    continue  # tidak ada yang perlu dieksekusi

                log('ACT', 'Menjalankan %s di %s' % (decision['action'], decision['affected_switch']))
                pulihkan(decision)

                hasil = verifikasi_ping(net)
                waktu = time.monotonic() - mulai
                log('VERIFY', 'Ping h1 ke h2: loss %s%%, latency %s ms. Waktu pemulihan: %.2f detik' % (
                    hasil.get('loss'), hasil.get('latency'), waktu))

                if decision.get('support_action') == 'ISOLATE_PORT':
                    host = (decision.get('isolate') or {}).get('host')
                    try:
                        iso = verifikasi_isolasi(net)  # ASUMSI: mengembalikan {'ok', 'loss', ...}
                        status = 'terisolasi' if iso.get('ok') else 'GAGAL terisolasi'
                        log('VERIFY', 'Ping %s ke h1: loss %s%% (harus 100%%), %s' % (
                            host, iso.get('loss'), status))
                    except Exception as e:
                        log('ERROR', 'Verifikasi isolasi gagal: %s' % e)

            if USE_DUMMY and siklus >= MAX_SIKLUS_DUMMY:
                break
            time.sleep(config.POLL_INTERVAL)
    except KeyboardInterrupt:
        log('INFO', 'Dihentikan pengguna (Ctrl+C)')
    finally:
        if net is not None:
            net.stop()  # tanpa ini Mininet nyangkut; kalau tetap nyangkut: sudo mn -c


if __name__ == '__main__':
    main()