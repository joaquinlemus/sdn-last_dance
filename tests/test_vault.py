import os
import stat
import pytest
from vault import crear, abrir

FRASE = "frase-maestra-de-prueba"
DATOS = {"ROUTER_PASS": "clave-del-router-123", "ANTHROPIC_API_KEY": "sk-ant-falsa-123"}


def test_ida_y_vuelta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crear(FRASE, DATOS)
    assert abrir(FRASE) == DATOS


def test_frase_incorrecta_se_rechaza(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crear(FRASE, DATOS)
    with pytest.raises(PermissionError):
        abrir("otra-frase-distinta")


def test_el_archivo_no_contiene_los_secretos_en_claro(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crear(FRASE, DATOS)
    contenido = (tmp_path / "vault.enc").read_bytes()
    assert b"clave-del-router-123" not in contenido
    assert b"sk-ant-falsa-123" not in contenido


def test_permisos_600(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crear(FRASE, DATOS)
    assert stat.S_IMODE(os.stat(tmp_path / "vault.enc").st_mode) == 0o600