import pytest
from redact import ocultar

CLAVE = "MiClaveSecreta1"

CON_SECRETO = [
    f"enable secret {CLAVE}",
    f"username admin password {CLAVE}",
    f"ip ospf message-digest-key 1 md5 {CLAVE}",
    f"snmp-server community {CLAVE} RO",
    f"key-string {CLAVE}",
]


@pytest.mark.parametrize("texto", CON_SECRETO)
def test_oculta_secretos_de_configuracion(texto):
    salida = ocultar(texto)
    assert CLAVE not in salida
    assert "[OCULTO]" in salida


def test_oculta_hash_de_ios():
    salida = ocultar("username jocasta privilege 15 secret 9 $9$abcdEFGH1234$wxyz")
    assert "abcdEFGH1234" not in salida


def test_oculta_api_key_de_anthropic():
    falsa = "sk-ant-api03-FAKEFAKEFAKEFAKEFAKEFAKE1234567890abcdef"
    assert falsa not in ocultar(f"clave: {falsa}")


def test_oculta_la_clave_real_del_router(monkeypatch):
    monkeypatch.setenv("ROUTER_PASS", "Tr0ub4dor&3xyz")
    assert "Tr0ub4dor&3xyz" not in ocultar("el valor fue Tr0ub4dor&3xyz en la salida")


def test_no_toca_salidas_normales():
    texto = "Ethernet0/1 10.0.12.1 YES manual up up"
    assert ocultar(texto) == texto