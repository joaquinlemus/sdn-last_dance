import os
import stat
import auth


def test_login_correcto_e_incorrecto(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS", str(tmp_path / "users.json"))
    auth.crear_usuario("ana", "ClaveLarga123")

    assert auth.verificar_credenciales("ana", "ClaveLarga123")
    assert not auth.verificar_credenciales("ana", "otra-clave")
    assert not auth.verificar_credenciales("no-existe", "ClaveLarga123")


def test_no_guarda_la_contrasena_en_claro(tmp_path, monkeypatch):
    ruta = tmp_path / "users.json"
    monkeypatch.setattr(auth, "USERS", str(ruta))
    auth.crear_usuario("ana", "ClaveLarga123")

    assert "ClaveLarga123" not in ruta.read_text()


def test_la_sal_es_distinta_por_usuario(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS", str(tmp_path / "users.json"))
    auth.crear_usuario("ana", "ClaveLarga123")
    auth.crear_usuario("beto", "ClaveLarga123")
    datos = auth._cargar()

    assert datos["ana"]["hash"] != datos["beto"]["hash"]


def test_users_json_tiene_permisos_600(tmp_path, monkeypatch):
    ruta = tmp_path / "users.json"
    monkeypatch.setattr(auth, "USERS", str(ruta))
    auth.crear_usuario("ana", "ClaveLarga123")

    assert stat.S_IMODE(os.stat(ruta).st_mode) == 0o600