from config import H3_MAC, ISOLATION_COOKIE, ISOLATION_PRIORITY
from isolation.isolation import isolasi_port
from recovery import rest_client


def test_isolasi_port_dua_aturan_drop(monkeypatch):
    log = []
    monkeypatch.setattr(rest_client, 'kirim',
                        lambda path, body: log.append((path, body)))
    isolasi_port('s2', 3, H3_MAC)
    assert len(log) == 2
    assert log[0][1]['match'] == {'in_port': 3}
    assert log[1][1]['match'] == {'eth_dst': H3_MAC}
    for path, body in log:
        assert path == '/stats/flowentry/add'
        assert body['dpid'] == 2
        assert body['priority'] == ISOLATION_PRIORITY
        assert body['cookie'] == ISOLATION_COOKIE
        assert body['actions'] == []
