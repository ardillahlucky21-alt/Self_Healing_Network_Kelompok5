#!/usr/bin/env bash
# Pemasangan fondasi: Mininet, Open vSwitch, iperf3, dan Ryu (Python 3.9)
# Jalankan dari folder utama repo: bash setup_debian.sh
set -e

echo "== 1. Paket sistem =="
sudo apt update
sudo apt install -y mininet openvswitch-switch iperf3 curl git tcpdump python3-requests python3-networkx
sudo systemctl enable --now openvswitch-switch

echo "== 2. uv dan Python 3.9 untuk Ryu =="
if [ ! -x "$HOME/.local/bin/uv" ] && ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"
[ -d .venv ] || uv venv --seed --python 3.9 .venv
source .venv/bin/activate
pip install ryu
pip uninstall -y eventlet
pip install eventlet==0.30.2

echo "== 3. Pemeriksaan =="
python --version
ryu-manager --version
python3 -c "import mininet; print('mininet OK')"
echo "SELESAI: fondasi terpasang"
