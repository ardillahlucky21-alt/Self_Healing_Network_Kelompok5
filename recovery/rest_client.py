"""Satu-satunya pintu keluar REST ke Ryu (milik Anggota 4)."""
import json
import os

from config import RYU_URL


def kirim(path, body):
    """POST body (dict) ke RYU_URL + path.

    Jika variabel lingkungan DRY_RUN=1, hanya mencetak URL dan body
    (tanpa mengirim apa pun), jadi aman dipakai tanpa Ryu.
    """
    url = f"{RYU_URL}{path}"
    if os.environ.get("DRY_RUN") == "1":
        print(f"[DRY_RUN] POST {url} {json.dumps(body)}")
        return None

    import requests

    resp = requests.post(url, json=body, timeout=5)
    resp.raise_for_status()
    return resp

