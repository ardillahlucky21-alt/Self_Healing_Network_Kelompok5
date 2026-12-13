# SUMBER KEBENARAN TUNGGAL. Jangan ubah tanpa memberi tahu grup.
RYU_URL = 'http://127.0.0.1:8080'

H1_IP, H2_IP, H3_IP = '10.0.0.1', '10.0.0.2', '10.0.0.3'
H1_MAC, H2_MAC, H3_MAC = '00:00:00:00:00:01', '00:00:00:00:00:02', '00:00:00:00:00:03'

DPID = {'s1': 1, 's2': 2, 's3': 3, 's4': 4}

BASELINE_COOKIE = 0xBA5E      # 47710, aturan baseline
RECOVERY_COOKIE = 0xBA5F      # 47711, aturan hasil reroute (Skenario B)
ISOLATION_COOKIE = 0xBA60     # 47712, aturan isolasi
BASELINE_PRIORITY = 10
ISOLATION_PRIORITY = 200
TABLE_MISS_PRIORITY = 0
LLDP_ETH_TYPE = 35020         # 0x88CC, aturan LLDP milik Ryu

# {dpid: [(MAC tujuan, port keluar), ...]} jalur utama s1-s2-s4
BASELINE = {
    1: [(H2_MAC, 2), (H1_MAC, 1), (H3_MAC, 2)],
    2: [(H2_MAC, 2), (H1_MAC, 1), (H3_MAC, 3)],
    4: [(H2_MAC, 3), (H1_MAC, 1), (H3_MAC, 1)],
}

# Port yang menghadap host
EDGE_PORTS = {('s1', 1): 'h1', ('s2', 3): 'h3', ('s4', 3): 'h2'}

# Harus sama dengan topology/diamond.py
PRIMARY_BW = 10    # Mbps
BACKUP_BW = 50     # Mbps

CONGESTION_THRESHOLD = 0.8
POLL_INTERVAL = 3            # detik
ENABLE_ISOLATION = True      # False = lewati isolasi, hanya restore

AUDIT_LOG_FILE = 'audit.log'
SOURCE_NODE = 's1'
TARGET_NODE = 's4'
