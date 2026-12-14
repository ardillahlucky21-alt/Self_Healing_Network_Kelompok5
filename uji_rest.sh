#!/usr/bin/env bash
# Uji body REST Ryu untuk flowentry/add dan delete_strict.
# Syarat: Ryu dan Mininet sudah menyala.
# Jalankan dari folder utama repo: bash uji_rest.sh
URL=http://127.0.0.1:8080/stats/flowentry
MAC=00:00:00:00:00:02

kirim() { curl -s -w " -> HTTP %{http_code}\n" -X POST "$URL/$1" -d "$2"; }
lihat() { sudo ovs-ofctl -O OpenFlow13 dump-flows s2 | grep "priority=$1" || echo "   (tidak ada aturan priority=$1)"; }

for F in eth_dst dl_dst; do
    echo "=== ADD aturan palsu, nama field: $F ==="
    kirim add "{\"dpid\":2,\"cookie\":0,\"priority\":100,\"match\":{\"$F\":\"$MAC\"},\"actions\":[{\"type\":\"OUTPUT\",\"port\":3}]}"
    lihat 100
    echo "=== DELETE_STRICT, nama field: $F ==="
    kirim delete_strict "{\"dpid\":2,\"priority\":100,\"match\":{\"$F\":\"$MAC\"}}"
    lihat 100
done

echo "=== ADD aturan isolasi (drop, cookie 47712) ==="
kirim add '{"dpid":2,"cookie":47712,"priority":200,"match":{"in_port":3},"actions":[]}'
lihat 200
echo "=== DELETE_STRICT aturan isolasi ==="
kirim delete_strict '{"dpid":2,"priority":200,"match":{"in_port":3}}'
lihat 200
echo "Selesai."
