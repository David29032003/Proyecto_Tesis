# el manifest detecta cualquier cambio en bronze (H-06). se prueba con un bronze de juguete, no con el real.
import pytest

import bronze_manifest


def preparar(tmp_path, monkeypatch):
    monkeypatch.setattr(bronze_manifest, "RAIZ", str(tmp_path))
    monkeypatch.setattr(bronze_manifest, "BRONZE", str(tmp_path / "data" / "bronze"))
    monkeypatch.setattr(bronze_manifest, "MANIFESTS", str(tmp_path / "data" / "manifests"))
    monkeypatch.setattr(bronze_manifest, "CSV_MANIFEST", str(tmp_path / "data" / "manifests" / "bronze_manifest.csv"))
    carpeta = tmp_path / "data" / "bronze" / "prueba" / "snapshot=2026-01-01"
    carpeta.mkdir(parents=True)
    archivo = carpeta / "datos.csv"
    archivo.write_bytes(b"RUC|NOMBRE\r\n20131369043|ENTIDAD\r\n")
    bronze_manifest.generar()
    return archivo


def test_verificar_sin_cambios(tmp_path, monkeypatch, capsys):
    preparar(tmp_path, monkeypatch)
    bronze_manifest.verificar()
    assert "alterados o faltantes: 0" in capsys.readouterr().out


def test_detecta_un_byte_cambiado(tmp_path, monkeypatch):
    archivo = preparar(tmp_path, monkeypatch)
    datos = bytearray(archivo.read_bytes())
    datos[15] ^= 1
    archivo.write_bytes(bytes(datos))
    with pytest.raises(SystemExit):
        bronze_manifest.verificar()
    # y no deja registrar el archivo cambiado como si fuera nuevo
    with pytest.raises(SystemExit, match="cambio desde que se registro"):
        bronze_manifest.generar()


def test_detecta_archivo_borrado(tmp_path, monkeypatch):
    archivo = preparar(tmp_path, monkeypatch)
    archivo.unlink()
    with pytest.raises(SystemExit):
        bronze_manifest.verificar()
