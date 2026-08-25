from unittest.mock import patch
import hive_mcp_server.tools.hive_tools as ht


def _connect_kwargs(env, monkeypatch):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with patch.object(ht, "connect") as mock_connect:
        ht.get_db_connection()
    return mock_connect.call_args.kwargs


def test_plain_local_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "hs2.local", "HIVE_PORT": "10000",
         "HIVE_AUTH_MECHANISM": "PLAIN", "HIVE_DATABASE": "default"},
        monkeypatch,
    )
    assert kwargs["host"] == "hs2.local"
    assert kwargs["port"] == 10000
    assert kwargs["auth_mechanism"] == "PLAIN"
    assert kwargs["database"] == "default"
    assert kwargs["use_http_transport"] is False
    assert kwargs["use_ssl"] is False


def test_cdp_public_cloud_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "knox.cdp", "HIVE_PORT": "443",
         "HIVE_AUTH_MECHANISM": "LDAP", "HIVE_USER": "wl",
         "HIVE_PASSWORD": "pw", "HIVE_USE_HTTP_TRANSPORT": "true",
         "HIVE_USE_SSL": "true", "HIVE_HTTP_PATH": "cliservice"},
        monkeypatch,
    )
    assert kwargs["auth_mechanism"] == "LDAP"
    assert kwargs["port"] == 443
    assert kwargs["use_http_transport"] is True
    assert kwargs["use_ssl"] is True
    assert kwargs["http_path"] == "cliservice"
    assert kwargs["user"] == "wl"
    assert kwargs["password"] == "pw"


def test_kerberos_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "hs2.base", "HIVE_AUTH_MECHANISM": "GSSAPI",
         "HIVE_KERBEROS_SERVICE_NAME": "hive"},
        monkeypatch,
    )
    assert kwargs["auth_mechanism"] == "GSSAPI"
    assert kwargs["kerberos_service_name"] == "hive"
    assert kwargs["use_ssl"] is False
    assert kwargs["use_http_transport"] is False
