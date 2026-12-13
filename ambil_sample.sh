#!/usr/bin/env bash
# Ambil contoh respons flow dari Ryu untuk Anggota 2 dan 4.
# Syarat: Ryu dan Mininet sudah menyala (pingall sudah sukses).
# Jalankan dari folder utama repo: bash ambil_sample.sh
mkdir -p tests
for d in 1 2 3 4; do
    curl -s http://127.0.0.1:8080/stats/flow/$d | python3 -m json.tool > tests/sample_flow_s$d.json
done

# suntik aturan palsu, ambil contohnya, lalu cabut lagi
sudo ovs-ofctl -O OpenFlow13 add-flow s2 "priority=100,eth_dst=00:00:00:00:00:02,actions=output:3"
sleep 1
curl -s http://127.0.0.1:8080/stats/flow/2 | python3 -m json.tool > tests/sample_flow_s2_rogue.json
sudo ovs-ofctl -O OpenFlow13 --strict del-flows s2 "priority=100,eth_dst=00:00:00:00:00:02"

echo "Selesai. Isi folder tests:"
ls tests/sample_flow_*
