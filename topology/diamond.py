#!/usr/bin/env python3
import os
import sys

# agar 'from config import ...' bisa dibaca dari subfolder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.link import TCLink
from mininet.cli import CLI
from mininet.log import setLogLevel, info

from config import PRIMARY_BW, BACKUP_BW, H1_IP, H2_IP, H3_IP, H1_MAC, H2_MAC, H3_MAC


def build(wait=True):
    """Bangun topologi diamond, jalankan, dan (opsional) tunggu switch terhubung ke Ryu."""
    net = Mininet(controller=None, switch=OVSSwitch, link=TCLink,
                  autoSetMacs=False, autoStaticArp=True)
    net.addController('c0', controller=RemoteController, ip='127.0.0.1', port=6653)

    s1, s2, s3, s4 = [net.addSwitch('s%d' % i, protocols='OpenFlow13') for i in range(1, 5)]
    h1 = net.addHost('h1', ip=H1_IP + '/24', mac=H1_MAC)   # Host A (Dewi Sartika)
    h2 = net.addHost('h2', ip=H2_IP + '/24', mac=H2_MAC)   # Host B (Kihajar Dewantara)
    h3 = net.addHost('h3', ip=H3_IP + '/24', mac=H3_MAC)   # perangkat yang dipantau

    # Nomor port dikunci sesuai peta port di README
    net.addLink(h1, s1, port2=1, bw=100)
    net.addLink(s1, s2, port1=2, port2=1, bw=PRIMARY_BW)
    net.addLink(s1, s3, port1=3, port2=1, bw=BACKUP_BW)
    net.addLink(s2, s4, port1=2, port2=1, bw=PRIMARY_BW)
    net.addLink(s3, s4, port1=2, port2=2, bw=BACKUP_BW)
    net.addLink(s4, h2, port1=3, bw=100)
    net.addLink(s2, h3, port1=3, bw=100)

    net.start()
    if wait and not net.waitConnected(timeout=20):
        info('*** PERINGATAN: switch belum terhubung ke Ryu. Pastikan Ryu sudah menyala.\n')
    return net


if __name__ == '__main__':
    setLogLevel('info')
    net = build()
    CLI(net)
    net.stop()
