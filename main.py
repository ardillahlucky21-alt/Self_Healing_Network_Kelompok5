"""main.py: perangkai siklus DETECT -> ANALYZE -> DECIDE -> ACT -> VERIFY.

USE_DUMMY = True  : memakai fungsi tiruan (stub), jalan di laptop mana pun tanpa Mininet/Ryu.
USE_DUMMY = False : memakai modul asli; yang belum ada kembali ke stub dan DIPERINGATKAN.

Mode asli dijalankan di laptop demo (Debian): sudo /usr/bin/python3 main.py
Skenario B (bonus):                           sudo /usr/bin/python3 main.py --skenario-b
"""
import argparse
import importlib
import time
from datetime import datetime

import config
from mre.mre import analisis_dan_putuskan, catat_audit

USE_DUMMY = True        # ganti ke False hanya di laptop demo, setelah modul asli ada
MAX_SIKLUS_DUMMY = 4    # mode dummy berhenti sendiri setelah sekian siklus
JEDA_SETELAH_BASELINE = 2   # detik, beri waktu switch memproses aturan sebelum ping pertama

# Skenario B. USULAN: pindahkan ke config.py bila grup setuju.
IPERF_SERVER_LOG = '/tmp/iperf_server.txt'   # ASUMSI: sama dengan --logfile di mulai_beban (Anggota 4)
JEDA_UKUR_SETELAH_REROUTE = 8                # detik, tunggu bitrate stabil sebelum dibaca
MARGIN_PERALIHAN = 1                         # detik, interval peralihan dibuang dari rata-rata "sesudah"


def log(tag, pesan):
    """Satu format log untuk semua: jam [TAG] pesan (jam HH:MM:SS.mmm)."""
    jam = datetime.now().strftime('%H:%M:%S.%f')[:-3]
    print('%s [%s] %s' % (jam, tag, pesan), flush=True)


# ---------------------------------------------------------------------------
# STUB (fungsi tiruan). Hasilnya BUKAN pengukuran nyata.
# ---------------------------------------------------------------------------
_status_dummy = {'siklus': 0, 'diserang': False, 'mode_b': False,
                 't0_beban': None, 't_reroute': None}


def cek_semua_stub():
    """Tiruan detektor. Skenario A: aturan palsu di siklus ke-2. Skenario B: macet siklus 2-4."""
    _status_dummy['siklus'] += 1
    s = _status_dummy['siklus']
    stempel = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if _status_dummy['mode_b']:
        if 2 <= s <= 4:  # macet bertahan 3 siklus: reroute harus tetap hanya sekali
            return [{
                'type': 'BANDWIDTH_CONGESTION', 'source': 's1', 'target': 's4',
                'affected_switch': 's1', 'affected_port': 2,
                'latency': None, 'packet_loss': None, 'bandwidth_usage': 95.0,
                'backup_usage': 5.0, 'detail': [], 'suspect': None, 'timestamp': stempel,
            }]
        return []
    if s == 2:
        _status_dummy['diserang'] = True
    if not _status_dummy['diserang']:
        return []
    return [{
        'type': 'ROUTING_MANIPULATION', 'source': 's1', 'target': 's4',
        'affected_switch': 's2', 'affected_port': None,
        'latency': None, 'packet_loss': None, 'bandwidth_usage': None,
        'detail': [{'priority': 100, 'match': {'eth_dst': config.H2_MAC}}],
        'suspect': {'host': 'h3', 'switch': 's2', 'port': 3},
        'timestamp': stempel,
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


def alihkan_ke_cadangan_stub():
    """Tiruan reroute: hanya mencatat kapan reroute 'terjadi'."""
    t0 = _status_dummy['t0_beban']
    _status_dummy['t_reroute'] = (time.monotonic() - t0) if t0 else 0
    return True


def mulai_beban_stub(net, detik=40):
    """Tiruan beban iperf3."""
    _status_dummy['t0_beban'] = time.monotonic()


def baca_bitrate_stub(teks):
    """Tiruan: data (waktu, Mbps) karangan; naik tajam setelah 'reroute'."""
    tr = _status_dummy['t_reroute']
    return [(w, 9.0 if (tr is None or w < tr) else 45.0) for w in range(0, 40)]


# ---------------------------------------------------------------------------
# Pilih modul asli atau stub. Tiap fungsi dicari sendiri-sendiri.
# ---------------------------------------------------------------------------
def _cari(nama, *modul):
    """Cari fungsi 'nama' di daftar modul; tidak ada -> None."""
    for m in modul:
        try:
            return getattr(importlib.import_module(m), nama)
        except (ImportError, AttributeError):
            continue
    return None


masih_stub = []      # fungsi inti yang belum asli (dipakai untuk peringatan)
tidak_ada_b = []     # fungsi Skenario B yang belum ada


def _inti(nama, stub, *modul):
    """Fungsi inti: pakai asli bila ada, kalau tidak pakai stub dan catat sebagai 'masih stub'."""
    if USE_DUMMY:
        return stub
    asli = _cari(nama, *modul)
    if asli is None:
        masih_stub.append(nama)
        return stub
    return asli


def _opsional_b(nama, stub, *modul):
    """Fungsi Skenario B: dummy -> stub; asli -> fungsi aslinya atau None (TIDAK dipalsukan)."""
    if USE_DUMMY:
        return stub
    asli = _cari(nama, *modul)
    if asli is None:
        tidak_ada_b.append(nama)
    return asli


cek_semua = _inti('cek_semua', cek_semua_stub, 'detection.detector')               # Anggota 2
pulihkan = _inti('pulihkan', pulihkan_stub, 'recovery.recovery')                    # Anggota 4
verifikasi_ping = _inti('verifikasi_ping', verifikasi_ping_stub, 'verification.verifier')
verifikasi_isolasi = _inti('verifikasi_isolasi', verifikasi_isolasi_stub, 'verification.verifier')
build = None if USE_DUMMY else _cari('build', 'topology.diamond')                   # Anggota 1
pasang_baseline = None if USE_DUMMY else _cari('pasang_baseline', 'recovery.recovery')
if not USE_DUMMY and build is None:
    masih_stub.append('build (topology.diamond)')

# ASUMSI (Skenario B, Anggota 4): nama dan lokasi modul belum terlihat di repo.
alihkan_ke_cadangan = _opsional_b('alihkan_ke_cadangan', alihkan_ke_cadangan_stub, 'recovery.recovery')
mulai_beban = _opsional_b('mulai_beban', mulai_beban_stub, 'verification.verifier', 'recovery.recovery')
baca_bitrate = _opsional_b('baca_bitrate', baca_bitrate_stub, 'verification.verifier', 'recovery.recovery')


def siapkan_jaringan():
    """Bangun Mininet, pasang baseline, lalu ping awal. Mengembalikan net atau None."""
    if USE_DUMMY or build is None:
        return None
    net = build()  # sudah start() dan menunggu switch terhubung ke Ryu (maks 20 detik)
    if pasang_baseline is not None:
        for dpid in config.BASELINE:  # s1, s2, s4 (s3 sengaja tanpa aturan)
            pasang_baseline(dpid)
    else:
        log('INFO', 'pasang_baseline belum ada; mengandalkan baseline_app.py dari Ryu')
    time.sleep(JEDA_SETELAH_BASELINE)
    awal = verifikasi_ping(net)
    log('VERIFY', 'Kondisi awal, ping h1 ke h2: loss %s%%, latency %s ms' % (
        awal.get('loss'), awal.get('latency')))
    return net


def ambil_teks_iperf():
    """Baca log iperf3 sisi server. Mode dummy tidak punya file, kembalikan teks kosong."""
    if USE_DUMMY:
        return ''
    with open(IPERF_SERVER_LOG, encoding='utf-8', errors='replace') as f:
        return f.read()


def _rata(daftar):
    return sum(daftar) / len(daftar) if daftar else None


def lapor_bitrate(offset):
    """[VERIFY] bitrate iperf3 sebelum dan sesudah reroute.

    offset = detik sejak beban dimulai sampai reroute selesai (perkiraan; iperf3 client
    mulai sedikit setelah server, jadi batas sebelum/sesudah tidak persis).
    """
    time.sleep(1 if USE_DUMMY else JEDA_UKUR_SETELAH_REROUTE)
    try:
        data = baca_bitrate(ambil_teks_iperf())  # ASUMSI: daftar (waktu, Mbps)
    except Exception as e:
        log('ERROR', 'Gagal membaca bitrate: %s' % e)
        return
    sebelum = [m for w, m in data if w < offset]
    sesudah = [m for w, m in data if w >= offset + MARGIN_PERALIHAN]
    rs, rd = _rata(sebelum), _rata(sesudah)
    teks_sebelum = '%.2f Mbps (%d interval)' % (rs, len(sebelum)) if rs is not None else 'data belum cukup'
    teks_sesudah = '%.2f Mbps (%d interval)' % (rd, len(sesudah)) if rd is not None else 'data belum cukup'
    log('VERIFY', 'Bitrate iperf3 (sisi server) rata-rata sebelum reroute: %s; sesudah: %s' % (
        teks_sebelum, teks_sesudah))


def tangani(incident, net, ctx):
    """Satu incident: ANALYZE -> DECIDE -> ACT -> VERIFY. True bila reroute berhasil dijalankan."""
    mulai = time.monotonic()
    if incident.get('type') == 'BANDWIDTH_CONGESTION':
        log('DETECT', '%s port %s: pemakaian %s%%, jalur cadangan %s%%' % (
            incident.get('affected_switch'), incident.get('affected_port'),
            incident.get('bandwidth_usage'), incident.get('backup_usage')))
    else:
        log('DETECT', '%s: %s' % (incident.get('affected_switch'), incident.get('detail')))

    decision = analisis_dan_putuskan(incident)  # jalur_cadangan_layak dihitung MRE dari backup_usage
    suspect = incident.get('suspect')
    if suspect:
        log('ANALYZE', 'Insiden: %s di %s, tersangka %s (%s port %s)' % (
            incident['type'], incident['affected_switch'],
            suspect.get('host'), suspect.get('switch'), suspect.get('port')))
    else:
        log('ANALYZE', 'Insiden: %s di %s' % (incident['type'], incident['affected_switch']))

    aksi = decision['action']
    tampil = aksi
    if decision.get('support_action'):
        tampil += ' + %s %s:%s' % (decision['support_action'],
                                   decision['isolate'].get('switch'),
                                   decision['isolate'].get('port'))
    log('DECIDE', 'Aksi: %s. Alasan: %s' % (tampil, decision['reason']))
    try:
        catat_audit(decision)
    except Exception as e:
        log('ERROR', 'Gagal menulis audit: %s' % e)

    # ACT: pilih fungsi berdasarkan aksi (dispatch)
    if aksi == 'MONITOR':
        return False  # tidak ada aksi
    if aksi == 'RESTORE_FLOW_RULES':
        fungsi, argumen = pulihkan, (decision,)
    elif aksi == 'REROUTE_TRAFFIC':
        fungsi, argumen = alihkan_ke_cadangan, ()  # ASUMSI: tanpa argumen (sesuai pesan Anggota 1)
        if fungsi is None:
            log('ERROR', 'alihkan_ke_cadangan belum ada di repo, reroute tidak dijalankan')
            return False
    else:
        log('ERROR', 'Aksi tidak dikenal: %s' % aksi)
        return False

    log('ACT', 'Menjalankan %s di %s' % (aksi, decision['affected_switch']))
    try:
        fungsi(*argumen)
    except Exception as e:  # error REST jangan menghentikan loop; siklus berikutnya mencoba lagi
        log('ERROR', 'Aksi %s gagal: %s' % (aksi, e))
        return False
    t_aksi = time.monotonic() - mulai
    offset = (time.monotonic() - ctx['t_beban']) if ctx.get('t_beban') else None
    log('ACT', 'Aksi selesai dalam %.2f detik' % t_aksi)

    reroute_ok = (aksi == 'REROUTE_TRAFFIC')
    try:
        hasil = verifikasi_ping(net)
    except Exception as e:
        log('ERROR', 'Verifikasi ping gagal: %s' % e)
        return reroute_ok  # aksinya sudah jalan, jangan diulang
    t_total = time.monotonic() - mulai
    log('VERIFY', 'Ping h1 ke h2: loss %s%%, latency %s ms. Waktu pemulihan: aksi selesai %.2f detik, '
                  'verifikasi selesai %.2f detik' % (hasil.get('loss'), hasil.get('latency'), t_aksi, t_total))

    if decision.get('support_action') == 'ISOLATE_PORT':
        host = (decision.get('isolate') or {}).get('host')
        try:
            iso = verifikasi_isolasi(net)  # ASUMSI: mengembalikan {'ok', 'loss', ...}
            status = 'terisolasi' if iso.get('ok') else 'GAGAL terisolasi'
            log('VERIFY', 'Ping %s ke h1: loss %s%% (harus 100%%), %s' % (host, iso.get('loss'), status))
        except Exception as e:
            log('ERROR', 'Verifikasi isolasi gagal: %s' % e)

    if reroute_ok and ctx.get('skenario_b') and offset is not None and baca_bitrate is not None:
        lapor_bitrate(offset)
    return reroute_ok


def main(argv=None):
    parser = argparse.ArgumentParser(description='Siklus self-healing network')
    parser.add_argument('--skenario-b', action='store_true',
                        help='Skenario B: nyalakan beban iperf3 setelah ping awal')
    args = parser.parse_args(argv)

    if USE_DUMMY:
        _status_dummy['mode_b'] = args.skenario_b
        log('INFO', 'MODE DUMMY: semua hasil di bawah ini tiruan, bukan pengukuran nyata')
    elif masih_stub:
        log('PERINGATAN', 'MODE CAMPURAN: masih stub untuk %s. Hasil bukan pengukuran penuh.' %
            ', '.join(masih_stub))
    if args.skenario_b and tidak_ada_b:
        log('PERINGATAN', 'Skenario B: belum ada %s' % ', '.join(tidak_ada_b))

    net = siapkan_jaringan()
    ctx = {'skenario_b': args.skenario_b, 't_beban': None}
    if args.skenario_b:
        if mulai_beban is None:
            log('ERROR', 'mulai_beban belum ada, beban iperf3 tidak dinyalakan')
        else:
            try:
                mulai_beban(net)
                ctx['t_beban'] = time.monotonic()
                log('INFO', 'Beban iperf3 dinyalakan')
            except Exception as e:
                log('ERROR', 'Gagal menyalakan beban: %s' % e)

    maks = max(MAX_SIKLUS_DUMMY, 6) if args.skenario_b else MAX_SIKLUS_DUMMY
    sudah_reroute = set()   # (switch, port) yang sudah dialihkan, supaya reroute hanya sekali per insiden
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
            macet_sekarang = set()
            for incident in incidents:
                if incident.get('type') == 'BANDWIDTH_CONGESTION':
                    kunci = (incident.get('affected_switch'), incident.get('affected_port'))
                    macet_sekarang.add(kunci)
                    if kunci in sudah_reroute:
                        log('INFO', 'Reroute %s:%s sudah dijalankan, menunggu counter turun' % kunci)
                        continue
                    if tangani(incident, net, ctx):
                        sudah_reroute.add(kunci)
                else:
                    tangani(incident, net, ctx)
            sudah_reroute &= macet_sekarang  # kemacetan hilang -> boleh reroute lagi bila muncul kembali

            if USE_DUMMY and siklus >= maks:
                break
            time.sleep(config.POLL_INTERVAL)
    except KeyboardInterrupt:
        log('INFO', 'Dihentikan pengguna (Ctrl+C)')
    finally:
        if net is not None:
            net.stop()  # tanpa ini Mininet nyangkut; kalau tetap nyangkut: sudo mn -c


if __name__ == '__main__':
    main()