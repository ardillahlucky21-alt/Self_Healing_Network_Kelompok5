# Framework ARION: Self-Healing Network berbasis Software-Defined Networking (SDN)

ARION (Autonomous Routing Isolation & Optimization Network) adalah prototipe jaringan otonom yang mampu mendeteksi gangguan, menganalisis penyebabnya, memilih tindakan mitigasi, memulihkan diri, dan memverifikasi hasilnya secara otomatis. Dibangun menggunakan Mininet, Open vSwitch, Ryu Controller (OpenFlow 1.3), dan pendekatan rule-based Monitoring-Reasoning-Execution (MRE).

Proyek Akhir Mata Kuliah Jaringan Komputer, Kelompok 5, 18 Desember 2026.

---

## 1. Ringkasan

Self-healing network adalah jaringan yang menjalankan siklus **DETECT, ANALYZE, DECIDE, ACT, VERIFY** tanpa campur tangan operator. Proyek ini mengimplementasikan siklus tersebut pada lingkungan simulasi dengan topologi diamond yang memiliki jalur utama dan jalur cadangan. Dua gangguan diuji:

| Gangguan | Deskripsi | Tindakan sistem |
|---|---|---|
| Routing Manipulation | Flow rule di switch diubah atau disisipi tanpa otorisasi | Isolasi port sumber (bila teridentifikasi), penghapusan aturan tidak sah, pemulihan ke baseline |
| Bandwidth Congestion | Jalur utama jenuh sehingga performa menurun | Perhitungan jalur alternatif dengan algoritma Dijkstra dan pengalihan trafik (rerouting) |

Seluruh pengujian dilakukan di simulasi lokal. Proyek ini tidak dijalankan pada infrastruktur produksi.

## 2. Latar Belakang dan Tujuan

Dua masalah jaringan menjadi acuan perancangan:

1. **Routing manipulation**: risiko perubahan konfigurasi atau aturan forwarding tanpa otorisasi.
2. **Bandwidth congestion**: perbedaan performa antara dua titik jaringan, yaitu Dewi Sartika dan Kihajar Dewantara, yang direpresentasikan oleh Host A dan Host B dalam simulasi.

Simulasi digunakan untuk menguji kemungkinan skenario gangguan. Proyek ini tidak mengklaim telah menemukan penyebab aktual masalah pada jaringan kampus.

Tujuan sistem:

1. Memantau kondisi jaringan secara berkala.
2. Mendeteksi perubahan flow rule yang tidak sesuai kebijakan.
3. Mendeteksi indikasi bandwidth congestion.
4. Mengklasifikasikan insiden dan menganalisis penyebabnya melalui MRE.
5. Menentukan dan menjalankan tindakan isolasi atau pemulihan yang sesuai.
6. Memverifikasi kondisi jaringan setelah pemulihan.

## 3. Ruang Lingkup

- Lingkungan: simulasi lokal di Debian Linux.
- Skenario wajib: Routing Manipulation dan Bandwidth Congestion.
- Pengambilan keputusan: rule-based (tanpa machine learning).
- Di luar cakupan: pengujian pada jaringan produksi, dashboard web, dan skenario link failure.

## 4. Cakupan Implementasi

Tabel ini diperbarui sesuai kondisi kode pada repositori.

Tabel ini diperbarui sesuai kondisi akhir kode dan hasil pengujian integrasi pada repositori:

| Komponen | Status |
|---|---|
| Topologi *diamond* dan koneksi ke Ryu | Terimplementasi (`pingall` 0% *packet loss*, `iperf3` jalur utama berfungsi) |
| Monitoring dan deteksi *flow rule* tidak sah | Terimplementasi; teruji pada data asli Ryu (`tests/sample_flow_*.json`) dan *unit test* (`pytest`) |
| MRE dan *audit log* keputusan | Terimplementasi (`mre/mre.py`, `audit.log`); 63 *unit test* lulus 100% |
| Pemulihan *flow rule* ke *baseline* | Terimplementasi (`RESTORE_FLOW_RULES` di `recovery/recovery.py`); teruji pada Skenario A |
| Isolasi *port* (aksi pendukung Skenario A) | Terimplementasi (`isolation/isolation.py`, `priority=200`, `cookie=0xBA60`); teruji pada Skenario A |
| Verifikasi otomatis (`ping` dan `iperf3`) | Terimplementasi (`verification/verifier.py`); memverifikasi `h1→h2` (0% *loss*), isolasi `h3→h1` (100% *loss*), dan perbandingan *bitrate* `iperf3` |
| Deteksi *bandwidth congestion* (Skenario B) | Terimplementasi; teruji otomatis penuh (`--skenario-b`) pada `s1` port 2 (utilisasi 89,75%) |
| *Rerouting* berbasis Dijkstra (Skenario B) | Terimplementasi; perhitungan rute dinamis Dijkstra (`s1 -> s3 -> s4`) dan pemasangan aturan `0xBA5F` (`priority=20`) terbukti pada jaringan nyata |

## 5. Arsitektur Sistem

Sistem terdiri dari dua program yang berkomunikasi lewat REST API lokal:

- **Ryu Controller** berjalan di virtual environment Python 3.9. Ia menyediakan REST API untuk membaca statistik, memasang dan menghapus flow rule, serta data topologi.
- **Koordinator (`main.py`)** berjalan dengan Python sistem. Ia membangun topologi Mininet, menjalankan siklus MRE, dan melakukan verifikasi (ping dan iperf3) melalui objek host Mininet.

```
Ryu Controller (venv Python 3.9)  <-- REST :8080 -->  main.py (Python sistem, sudo)
  ofctl_rest, rest_topology                             Mininet + siklus MRE + verifikasi
        ^
        | OpenFlow 1.3
  Switch s1 - s4 (Open vSwitch di dalam Mininet)
```

Alur data antarmodul:

```mermaid
flowchart LR
    A["Monitoring dan Detection"] -->|incident| B["MRE (Reasoning)"]
    B -->|decision| C["Execution: Isolation dan Recovery"]
    C --> D["Verification"]
    D -->|status jaringan| A
```

Lapisan sistem:

| Lapisan | Fungsi |
|---|---|
| Network | Host, switch, dan link virtual (Mininet, Open vSwitch) dengan jalur utama dan jalur cadangan |
| SDN Controller | Ryu mengelola flow rule, topologi, dan event port melalui OpenFlow 1.3 |
| Monitoring dan Detection | Membaca flow dan port statistics, mengukur latency, packet loss, dan throughput, lalu membentuk incident |
| MRE | Mengklasifikasikan insiden dengan aturan if-elif, menganalisis penyebab, dan memutuskan tindakan |
| Isolation dan Recovery | Membatasi sumber gangguan, memulihkan flow rule ke baseline, atau mengalihkan trafik |
| Verification | Menguji ulang konektivitas dan performa serta mencatat keberhasilan pemulihan |

## 6. Teknologi

| Teknologi | Fungsi |
|---|---|
| Debian GNU/Linux (forky/sid) | Sistem operasi pengembangan dan simulasi (VirtualBox) |
| Mininet | Emulasi topologi jaringan virtual |
| Open vSwitch | Switch virtual pendukung OpenFlow |
| Ryu Controller | SDN controller (OpenFlow 1.3) |
| Python 3 | Bahasa pemrograman utama |
| NetworkX | Graf topologi dan perhitungan jalur terpendek (Dijkstra) |
| iperf3 | Pengujian throughput |
| ping | Pengujian konektivitas, latency, dan packet loss |
| Git dan GitHub | Kontrol versi dan kolaborasi |

## 7. Topologi Jaringan

Topologi diamond dengan dua jalur antara s1 dan s4:

```mermaid
graph TD
    C["Ryu Controller (OpenFlow 1.3)"] -.-> S1[s1]
    C -.-> S2[s2]
    C -.-> S3[s3]
    C -.-> S4[s4]
    H1["h1 (Host A)"] --- S1
    S1 ---|"10 Mbps"| S2
    S1 ---|"50 Mbps"| S3
    S2 ---|"10 Mbps"| S4
    S3 ---|"50 Mbps"| S4
    S4 --- H2["h2 (Host B)"]
    S2 --- H3["h3 (perangkat dipantau)"]
```

- **Jalur utama**: s1, s2, s4 (kapasitas 10 Mbps).
- **Jalur cadangan**: s1, s3, s4 (kapasitas 50 Mbps).

### Peta port

| Switch | Port | Terhubung ke | Bandwidth |
|---|---|---|---|
| s1 | 1 | h1 | 100 Mbps |
| s1 | 2 | s2 | 10 Mbps |
| s1 | 3 | s3 | 50 Mbps |
| s2 | 1 | s1 | 10 Mbps |
| s2 | 2 | s4 | 10 Mbps |
| s2 | 3 | h3 | 100 Mbps |
| s3 | 1 | s1 | 50 Mbps |
| s3 | 2 | s4 | 50 Mbps |
| s4 | 1 | s2 | 10 Mbps |
| s4 | 2 | s3 | 50 Mbps |
| s4 | 3 | h2 | 100 Mbps |

Host: h1 = 10.0.0.1, h2 = 10.0.0.2, h3 = 10.0.0.3 (MAC 00:00:00:00:00:01 sampai 00:00:00:00:00:03). DPID switch s1 sampai s4 adalah 1 sampai 4.

### Baseline flow rule

Flow rule baseline dipasang secara proaktif pada jalur utama dan dicocokkan berdasarkan MAC tujuan. Pendekatan proaktif dipilih karena topologi diamond membentuk loop; tanpa itu, trafik broadcast dapat berputar tanpa henti. Tabel ARP host diisi statis oleh Mininet. Switch s3 tidak memiliki aturan baseline karena berfungsi sebagai jalur cadangan.

## 8. Konfigurasi dan Kontrak Data

### Konfigurasi bersama

Seluruh konstanta (alamat, port, ambang batas, penanda aturan) berada di satu berkas, `config.py`, sehingga semua modul memakai nilai yang sama.

| Konstanta | Fungsi |
|---|---|
| `BASELINE` | Daftar aturan jalur utama per switch |
| `BASELINE_COOKIE` (0xBA5E) | Penanda aturan baseline |
| `RECOVERY_COOKIE` (0xBA5F) | Penanda aturan hasil rerouting |
| `ISOLATION_COOKIE` (0xBA60) | Penanda aturan isolasi |
| `EDGE_PORTS` | Pemetaan port yang menghadap host |
| `CONGESTION_THRESHOLD` | Ambang pemakaian link untuk deteksi kemacetan (80%) |
| `POLL_INTERVAL` | Interval siklus pemantauan (3 detik) |
| `ENABLE_ISOLATION` | Mengaktifkan atau menonaktifkan aksi isolasi |

### Kontrak data antarmodul

Modul bertukar data dalam bentuk dictionary Python dengan struktur setara JSON.

**Detection ke MRE (`incident`)**

```python
incident = {
    'type': 'ROUTING_MANIPULATION',     # atau 'BANDWIDTH_CONGESTION'
    'source': 's1',
    'target': 's4',
    'affected_switch': 's2',
    'affected_port': None,              # nomor port bila relevan
    'latency': None,                    # ms
    'packet_loss': None,                # persen
    'bandwidth_usage': None,            # persen kapasitas link
    'detail': [{'priority': 100, 'match': {'eth_dst': '00:00:00:00:00:02'}}],
    'suspect': {'host': 'h3', 'switch': 's2', 'port': 3},   # None bila tidak teridentifikasi
    'timestamp': '2026-12-14 09:00:00',
}
```

**MRE ke Isolation dan Recovery (`decision`)**

```python
decision = {
    'incident': 'ROUTING_MANIPULATION',
    'action': 'RESTORE_FLOW_RULES',     # RESTORE_FLOW_RULES | REROUTE_TRAFFIC | MONITOR
    'support_action': 'ISOLATE_PORT',   # aksi pendukung, atau None
    'isolate': {'switch': 's2', 'port': 3, 'host': 'h3'},
    'source': 's1',
    'target': 's4',
    'affected_switch': 's2',
    'affected_port': None,
    'detail': [{'priority': 100, 'match': {'eth_dst': '00:00:00:00:00:02'}}],
    'reason': 'Ditemukan flow rule di s2 yang tidak ada pada baseline',
    'status': 'APPROVED',
}
```

Angka pada contoh hanya menggambarkan struktur data, bukan nilai ambang final.

## 9. Konsep MRE

MRE memisahkan tanggung jawab dengan tegas:

- **Monitoring**: menemukan anomali berdasarkan metrik dan baseline.
- **Reasoning**: mengklasifikasikan jenis insiden dan menganalisis penyebab.
- **Execution**: menjalankan keputusan melalui controller (isolasi, pemulihan, atau rerouting).

Aturan penalaran dasar:

```python
if unauthorized_flow_detected:
    incident = 'ROUTING_MANIPULATION'
    action = 'RESTORE_FLOW_RULES'
    support_action = 'ISOLATE_PORT' if suspect_identified else None
elif bandwidth_congestion_detected:
    incident = 'BANDWIDTH_CONGESTION'
    action = 'REROUTE_TRAFFIC' if backup_path_available else 'MONITOR'
else:
    incident = 'NORMAL'
    action = 'MONITOR'
```

Setiap keputusan dicatat pada audit log beserta alasannya. Algoritma Dijkstra (NetworkX) digunakan sebagai alat bantu perhitungan jalur pada modul recovery, bukan pengganti MRE.

## 10. Skenario Pengujian

### Skenario A: Routing Manipulation

**Tujuan**: menguji kemampuan sistem mendeteksi perubahan flow rule yang tidak sesuai kebijakan, mengisolasi sumbernya, dan memulihkan jaringan.

**Prosedur**

1. Sistem memasang flow rule baseline pada jalur utama dan memverifikasi konektivitas h1 ke h2.
2. Gangguan disimulasikan dengan menyisipkan flow rule berprioritas tinggi di s2 yang membelokkan trafik menuju h2 ke port 3 (h3).
3. Detection Engine membandingkan flow table aktual dengan baseline, mengabaikan aturan sistem (table-miss dan LLDP), lalu membentuk incident. Port tujuan belokan dicocokkan dengan `EDGE_PORTS` untuk mengidentifikasi host yang dicurigai.
4. MRE mengklasifikasikan insiden sebagai `ROUTING_MANIPULATION` dan memutuskan `RESTORE_FLOW_RULES` dengan aksi pendukung `ISOLATE_PORT`.
5. Isolation Engine memasang dua aturan drop berprioritas tinggi pada port tersangka (trafik masuk dari port tersebut dan trafik menuju host tersebut).
6. Recovery Engine menghapus aturan tidak sah dan memasang ulang baseline.
7. Verification Layer menguji konektivitas h1 ke h2 dan memastikan host terisolasi tidak dapat berkomunikasi.

**Kriteria keberhasilan**: perubahan tidak sah terdeteksi, insiden terklasifikasi tepat, flow rule kembali ke baseline, konektivitas normal pulih, dan isolasi terbukti.

### Skenario B: Bandwidth Congestion

**Tujuan**: menguji kemampuan sistem mendeteksi kemacetan dan memulihkan performa melalui pengalihan jalur.

**Prosedur**

1. Topologi berjalan normal melalui jalur utama dengan kapasitas dibatasi menggunakan `TCLink`.
2. iperf3 membangkitkan beban trafik hingga jalur utama jenuh.
3. Detection Engine menghitung pemakaian link dari selisih `tx_bytes` pada dua pembacaan port statistics berurutan, lalu membandingkannya dengan kapasitas link. Di atas ambang batas, terbentuk incident `BANDWIDTH_CONGESTION`.
4. MRE memeriksa kelayakan jalur cadangan (pemakaian link cadangan di bawah ambang) dan memutuskan `REROUTE_TRAFFIC`.
5. Recovery Engine membangun graf jaringan dengan NetworkX, memberi bobot besar pada link yang macet, menghitung jalur terpendek dengan Dijkstra (hasil: s1, s3, s4), lalu memasang flow rule jalur baru dengan prioritas lebih tinggi dari baseline.
6. Verification Layer mengukur ulang throughput dan latency untuk membandingkan kondisi sebelum dan sesudah pemulihan.

**Kriteria keberhasilan**: kemacetan terdeteksi, insiden terklasifikasi, trafik dialihkan hanya jika jalur cadangan layak, dan performa pasca-pemulihan meningkat secara terukur.

Catatan: QoS atau traffic shaping hanya mengatur prioritas paket dan tidak menambah kapasitas bandwidth. Rerouting tidak dilakukan bila jalur alternatif penuh atau tidak tersedia.

## 11. Metodologi Pengujian dan Metrik

Metrik yang dicatat pada setiap skenario:

| Metrik | Alat | Keterangan |
| :--- | :--- | :--- |
| Packet loss (%) | `ping` | Konektivitas `h1` ke `h2` dan verifikasi isolasi `h3` ke `h1` |
| Latency rata-rata (ms) | `ping` | Waktu tempuh paket bolak-balik (*RTT*) |
| Throughput (Mbps) | `iperf3` | Perbandingan rata-rata *bitrate* sebelum dan sesudah *rerouting* (Skenario B) |
| Pemakaian link (%) | *Port statistics* | Dihitung dari selisih *counter* `tx_bytes` antar-siklus |
| Waktu pemulihan (detik) | Log sistem | Durasi dari gangguan terdeteksi, eksekusi aksi, hingga verifikasi selesai |

### Tabel Hasil Pengujian

**Skenario A (Routing Manipulation)**

| Metrik | Kondisi normal | Saat gangguan | Setelah pemulihan |
| :--- | :--- | :--- | :--- |
| **Packet loss (%)** | `0%` (`h1–h2`); `0%` (`h3–h1`) | Trafik dibelokkan ke `h3` | `0%` (`h1–h2`); `100%` (`h3–h1` terisolasi) |
| **Latency rata-rata (ms)** | `0,356 ms` (`h1–h2`); `0,183 ms` (`h3–h1`) | Tidak diukur | `0,16–0,206 ms` (`h1–h2`) |
| **Waktu pemulihan (detik)** | - | - | Deteksi: `0,64 s`; Aksi: `0,02 s`; Verifikasi selesai: `2,06–2,07 s` |

**Skenario B (Bandwidth Congestion — `--skenario-b`)**

| Metrik | Kondisi normal | Saat kemacetan | Setelah *rerouting* |
| :--- | :--- | :--- | :--- |
| **Throughput server (`iperf3`)** | Jalur utama 10 Mbps | Rata-rata **16,00 Mbps** (4 interval) | Meningkat menjadi **27,14 Mbps** (8 interval, +69,6%) |
| **Latency rata-rata (ms)** | `0,14 ms` | Tidak diukur | `20,666 ms` |
| **Pemakaian link utama & waktu** | `0%` (*idle*) | `89,75%` (`s1` port 2) | Dialihkan Dijkstra (`s1 -> s3 -> s4` via port 3; aksi `0,02 s`, verifikasi `2,06 s`, `0,0% loss`) |

---

## 12. Struktur Repositori dan Pembagian Peran

```
Self_Healing_Network_Kelompok5/
├── README.md
├── config.py              # konstanta bersama
├── main.py                # koordinator: Mininet + siklus MRE
├── topology/              # topologi diamond
├── controller/            # aplikasi Ryu (baseline flow, topologi)
├── monitoring/            # pengukuran metrik
├── detection/             # deteksi flow rule tidak sah dan kemacetan
├── mre/                   # klasifikasi insiden dan keputusan
├── isolation/             # isolasi port
├── recovery/              # restore baseline dan rerouting
├── verification/          # verifikasi ping dan iperf3
└── tests/                 # pengujian unit dengan data dummy
```

| Peran | Anggota | Tanggung jawab |
|---|---|---|
| Network dan SDN Controller | Lucky Ardillah | Environment, topologi diamond, integrasi Ryu dan Open vSwitch, topology discovery |
| Monitoring dan Detection | Dimah Alika Cahyani | Flow dan port statistics, metrik QoS, deteksi insiden, format incident |
| MRE dan Integrator | Audira Syifa Amalia Rasyid | Klasifikasi insiden, keputusan, audit log, integrasi siklus utama |
| Isolation, Recovery, dan Verification | Dinda Azzahra | Isolasi port, restore baseline, Dijkstra dan rerouting, verifikasi otomatis |

## 13. Panduan Menjalankan

### Prasyarat

Debian GNU/Linux forky/sid (64-bit) dengan hak akses sudo. Python sistem 3.14.8; Ryu dijalankan pada virtual environment Python 3.9 yang terpisah, sehingga Python sistem tidak diubah. Pasang paket sistem:

```bash
sudo apt update
sudo apt install -y mininet openvswitch-switch iperf3 tcpdump git curl \
    python3-requests python3-networkx
```

### Environment Ryu

Ryu 4.34 kompatibel dengan Python 3.9, sehingga Ryu dijalankan pada virtual environment tersendiri:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv venv --seed --python 3.9 .venv
source .venv/bin/activate
pip install "setuptools==67.6.1" wheel pbr
pip install --no-build-isolation ryu
pip uninstall -y eventlet
pip install eventlet==0.30.2
```

Instalasi `pip install ryu` biasa gagal karena setuptools versi terbaru tidak kompatibel dengan installer Ryu. Karena itu setuptools disematkan ke versi 67.6.1 dan Ryu dibangun tanpa isolasi build (`--no-build-isolation`). Versi `eventlet` disematkan ke 0.30.2 agar kompatibel dengan Ryu 4.34.

Skrip `setup_debian.sh` pada repositori ini menjalankan seluruh langkah pemasangan tersebut.

Versi yang digunakan dicatat pada saat instalasi: Debian, Python, Mininet, Open vSwitch, Ryu, dan OpenFlow 1.3.

### Perintah Menjalankan Simulasi (Mode Nyata)

Pastikan `USE_DUMMY = False` pada `main.py`, lalu jalankan terminal secara berurutan:

```bash
# Terminal 1: Ryu Controller (venv aktif, tanpa sudo)
source .venv/bin/activate
ryu-manager --observe-links ryu.app.rest_topology ryu.app.ofctl_rest controller/baseline_app.py

# Terminal 2 (Pilihan 1 - Skenario A): Topologi dan siklus self-healing
sudo /usr/bin/python3 -u main.py

# Terminal 3 (Injeksi gangguan Skenario A saat menjalankan Pilihan 1)
sudo ovs-ofctl -O OpenFlow13 add-flow s2 \
    "priority=100,eth_dst=00:00:00:00:00:02,actions=output:3"

# Terminal 2 (Pilihan 2 - Skenario B Otomatis Penuh):
sudo /usr/bin/python3 -u main.py --skenario-b
```

### Menjalankan pengujian unit

Pengujian detektor dan MRE memakai data tiruan serta contoh respons asli Ryu (`tests/sample_flow_s1.json` sampai `s4.json` dan `sample_flow_s2_rogue.json`):

```bash
python3 -m pytest -v
```

Catatan operasional:

- Bersihkan sisa simulasi dengan `sudo mn -c`.
- Perintah `ovs-ofctl` memerlukan opsi `-O OpenFlow13`.
- Data topologi tersedia di `http://127.0.0.1:8080/v1.0/topology/links` setelah beberapa detik.

## 14. Batasan dan Pengembangan Lanjutan

### Batasan

- **Lingkungan simulasi.** Hasil berasal dari topologi kecil (4 switch dan 3 host) pada simulasi lokal dan belum mewakili jaringan produksi. Proyek tidak membuktikan penyebab masalah jaringan kampus yang sebenarnya.
- **Baseline statis.** Pemulihan mengembalikan jaringan ke baseline yang ditetapkan sebelumnya. Perubahan sah oleh administrator belum dibedakan dari perubahan tidak sah.
- **Deteksi berbasis polling.** Terdapat jeda sebesar interval pemantauan antara terjadinya gangguan dan terdeteksinya gangguan tersebut.
- **Identifikasi sumber gangguan.** Isolasi bergantung pada petunjuk dalam aturan yang tidak sah (port tujuan belokan) dan bekerja pada tingkat port.
- **Penanda aturan.** Cookie OpenFlow dipakai untuk membedakan aturan sistem dan bukan mekanisme keamanan.
- **Controller tunggal.** Kegagalan Ryu menghentikan fungsi pemulihan.
- **Pengambilan keputusan rule-based.** Ambang batas ditetapkan manual dan belum adaptif.

### Pengembangan lanjutan

- Skenario link failure dan pemulihan otomatisnya.
- Baseline dinamis dengan mekanisme otorisasi perubahan.
- Redundansi controller.
- Deteksi anomali berbasis machine learning dan dashboard pemantauan.
- Evaluasi pada jaringan nyata dengan izin dan lingkungan uji terpisah.

## 15. Referensi

- Mininet: https://mininet.org
- Ryu SDN Framework: https://ryu-sdn.org
- Open vSwitch: https://www.openvswitch.org
- NetworkX: https://networkx.org
- iperf3: https://iperf.fr
