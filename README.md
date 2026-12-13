# Self-Healing Network berbasis SDN (Mininet, Ryu, OpenFlow 1.3)

Proyek Akhir Jaringan Komputer, Kelompok 5.

## Cara menjalankan (tiga terminal, urutan wajib)

1. Terminal 1 (venv Python 3.9, tanpa sudo):
   `ryu-manager --observe-links ryu.app.rest_topology ryu.app.ofctl_rest controller/baseline_app.py`
2. Terminal 2: `sudo python3 main.py`
3. Terminal 3: tempat menyuntikkan gangguan saat demo.

## Peta port (acuan tunggal seluruh tim)

| Switch | Port | Terhubung ke | Bandwidth |
|---|---|---|---|
| s1 | 1 | h1 | 100 Mbps |
| s1 | 2 | s2 (jalur utama) | 10 Mbps |
| s1 | 3 | s3 (jalur cadangan) | 50 Mbps |
| s2 | 1 | s1 | 10 Mbps |
| s2 | 2 | s4 | 10 Mbps |
| s2 | 3 | h3 | 100 Mbps |
| s3 | 1 | s1 | 50 Mbps |
| s3 | 2 | s4 | 50 Mbps |
| s4 | 1 | s2 | 10 Mbps |
| s4 | 2 | s3 | 50 Mbps |
| s4 | 3 | h2 | 100 Mbps |

Host: h1 = 10.0.0.1, h2 = 10.0.0.2, h3 = 10.0.0.3 (MAC 00:00:00:00:00:01 sampai :03). DPID s1 sampai s4 = 1 sampai 4.

## Pembagian file

- config.py: konstanta bersama (hanya diubah lewat project leader)
- detection/ atau detector.py: Anggota 2
- mre/ atau mre.py, main.py: Anggota 3
- recovery.py, verifier.py: Anggota 4
- topology/diamond.py, controller/baseline_app.py: Anggota 1
