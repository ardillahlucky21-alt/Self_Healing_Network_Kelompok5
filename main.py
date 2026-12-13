"""main.py: perangkai siklus DETECT -> ANALYZE -> DECIDE -> ACT -> VERIFY.

USE_DUMMY = True  : memakai fungsi tiruan (stub), jalan di laptop mana pun tanpa Mininet/Ryu.
USE_DUMMY = False : mencoba memakai modul asli; bagian yang belum ada otomatis kembali ke stub.
"""
import time
from datetime import datetime

import config
from mre.mre import analisis_dan_putuskan, catat_audit

USE_DUMMY = True        # ganti ke False setelah modul asli ada di repo
MAX_SIKLUS_DUMMY = 4    # mode dummy berhenti sendiri setelah sekian siklus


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


# ---------------------------------------------------------------------------
# Pilih modul asli atau stub. Tiap modul dicoba sendiri-sendiri.
# ---------------------------------------------------------------------------
cek_semua, pulihkan, verifikasi_ping = cek_semua_stub, pulihkan_stub, verifikasi_ping_stub
build = None

if not USE_DUMMY:
    try:
        from detection.detector import cek_semua  # ASUMSI: nama fungsi & modul dari Anggota 2
    except ImportError:
        log('INFO', 'detector asli belum ada, pakai stub')
    try:
        from recovery.recovery import pulihkan  # ASUMSI: nama folder/modul dari Anggota 4
    except ImportError:
        log('INFO', 'recovery asli belum ada, pakai stub')
    try:
        from verification.verifier import verifikasi_ping  # ASUMSI: nama folder/modul dari Anggota 4
    except ImportError:
        log('INFO', 'verifier asli belum ada, pakai stub')
    try:
        from topology.diamond import build  # ASUMSI: build() mengembalikan objek Mininet (Anggota 1)
    except ImportError:
        log('INFO', 'topology.diamond belum ada, Mininet tidak dibuat')


def siapkan_jaringan():
    """Bangun Mininet bila tersedia. Mengembalikan objek net atau None."""
    if USE_DUMMY or build is None:
        return None
    return build()  # ASUMSI: sudah start & baseline terpasang; cek dengan Anggota 1


def main():
    if USE_DUMMY:
        log('INFO', 'MODE DUMMY: semua hasil di bawah ini tiruan, bukan pengukuran nyata')
    net = siapkan_jaringan()
    siklus = 0
    try:
        while True:
            siklus += 1
            incidents = cek_semua()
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

            if USE_DUMMY and siklus >= MAX_SIKLUS_DUMMY:
                break
            time.sleep(config.POLL_INTERVAL)
    except KeyboardInterrupt:
        log('INFO', 'Dihentikan pengguna (Ctrl+C)')


if __name__ == '__main__':
    main()
