"""Tests de la clase MadridFines y de get_url."""

from io import StringIO

import pandas as pd
import pytest
import requests

from madridFines.madridFines import MadridFines, MadridError, get_url


CSV_FAKE = (
    "CALIFICACION;LUGAR;MES;ANIO;HORA;IMP_BOL;DESCUENTO; PUNTOS;DENUNCIANTE;"
    "HECHO-BOL;VEL_LIMITE;VEL_CIRCULA ;COORDENADA-X;COORDENADA-Y\n"
    "LEVE   ;CL TEST 1 ;6;2026;10.30;60.0;SI ;0;SER   ;ESTACIONAR MAL;   ;   ;   ;   \n"
    "GRAVE  ;CL TEST 2 ;6;2026;14.45;200.0;SI ;0;POLICIA;ADELANTAR MAL;50;80;440000;4474000\n"
    "LEVE   ;CL TEST 3 ;6;2026;18.15;90.0;SI ;0;SER   ;ESTACIONAR MAL;   ;   ;   ;   \n"
)

HTML_FAKE = """
<html><body>
  <div data-resourceid="210104-100-multas-circulacion-detalle" data-key="2026-Junio">
    <a>Detalle. Junio 2026</a>
  </div>
  <div data-resourceid="210104-101-multas-circulacion-detalle" data-key="2026-Junio">
    <a>Agrupadas-excluidas. Junio 2026</a>
  </div>
</body></html>
"""


def _mock_response(mocker, text):
    """Crea un Mock de respuesta HTTP con el text indicado."""
    resp = mocker.Mock()
    resp.text = text
    resp.raise_for_status = mocker.Mock()
    return resp


def _patch_requests(mocker):
    """Parchea requests.get en ambos módulos."""
    html_resp = _mock_response(mocker, HTML_FAKE)
    csv_resp = _mock_response(mocker, CSV_FAKE)

    def fake_get(url, *args, **kwargs):
        # El portal termina en "/downloads" (plural), el CSV en "/download" (singular)
        if url.endswith("/download"):
            return csv_resp
        return html_resp

    mocker.patch("madridFines.madridFines.requests.get", side_effect=fake_get)
    mocker.patch("madridFines.cache.requests.get", side_effect=fake_get)

# ---------- get_url ----------

def test_get_url_mes_invalido():
    with pytest.raises(MadridError):
        get_url(2026, 13)


def test_get_url_portal_no_accesible(mocker):
    mocker.patch(
        "madridFines.madridFines.requests.get",
        side_effect=requests.RequestException("sin red"),
    )
    with pytest.raises(MadridError):
        get_url(2026, 6)


def test_get_url_mes_no_encontrado(mocker):
    mocker.patch(
        "madridFines.madridFines.requests.get",
        return_value=_mock_response(mocker, HTML_FAKE),
    )
    with pytest.raises(MadridError):
        get_url(2026, 1)


def test_get_url_encuentra_detalle(mocker):
    mocker.patch(
        "madridFines.madridFines.requests.get",
        return_value=_mock_response(mocker, HTML_FAKE),
    )
    url = get_url(2026, 6)
    assert "210104-100-multas-circulacion-detalle" in url
    assert "210104-101" not in url


# ---------- MadridFines: construcción ----------

def test_init_crea_atributos_vacios(cache_dir):
    mf = MadridFines("test_mf", 30)
    assert mf.data.empty
    assert mf.loaded == []
    assert mf.cacheurl.app_name == "test_mf"


def test_propiedades_no_modificables(cache_dir):
    mf = MadridFines("test_mf", 30)
    with pytest.raises(AttributeError):
        mf.data = pd.DataFrame()
    with pytest.raises(AttributeError):
        mf.loaded = []


def test_loaded_devuelve_copia(cache_dir):
    mf = MadridFines("test_mf", 30)
    lista = mf.loaded
    lista.append((99, 9999))
    assert mf.loaded == []


# ---------- clean ----------

def test_clean_normaliza_todo():
    df = pd.read_csv(StringIO(CSV_FAKE), sep=";", encoding="utf-8")
    limpio = MadridFines.clean(df)
    assert "VEL_CIRCULA" in limpio.columns
    assert "COORDENADA-Y" in limpio.columns
    assert limpio["VEL_LIMITE"].dtype.kind in "fi"
    assert limpio["COORDENADA-X"].dtype.kind in "fi"
    assert str(limpio.index.dtype).startswith("datetime")
    assert limpio["CALIFICACION"].iloc[0] == "LEVE"


def test_clean_soporta_coordenada_con_guion_bajo():
    df = pd.DataFrame({
        "CALIFICACION": ["LEVE"],
        "MES": [5], "ANIO": [2019], "HORA": [10.30],
        "COORDENADA_X": ["440000"], "COORDENADA_Y": ["4474000"],
    })
    limpio = MadridFines.clean(df)
    assert "COORDENADA-X" in limpio.columns
    assert "COORDENADA-Y" in limpio.columns


# ---------- add ----------

def test_add_descarga_y_registra(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_add", 30)
    mf.add(2026, 6)
    assert (6, 2026) in mf.loaded
    assert len(mf.data) == 3


def test_add_no_duplica(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_add", 30)
    mf.add(2026, 6)
    mf.add(2026, 6)
    assert mf.loaded == [(6, 2026)]
    assert len(mf.data) == 3


def test_add_mes_none_recorre_anio(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_add", 30)
    mf.add(2026)
    assert mf.loaded == [(6, 2026)]


# ---------- métodos de análisis ----------

def test_fines_hour_genera_fichero(cache_dir, mocker, tmp_path):
    _patch_requests(mocker)
    mf = MadridFines("test_hour", 30)
    mf.add(2026, 6)
    out = tmp_path / "grafico.png"
    mf.fines_hour(str(out))
    assert out.exists()
    assert out.stat().st_size > 0


def test_fines_hour_sin_datos_lanza_error(cache_dir):
    mf = MadridFines("vacio", 30)
    with pytest.raises(MadridError):
        mf.fines_hour("x.png")


def test_fines_calification(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_calif", 30)
    mf.add(2026, 6)
    resumen = mf.fines_calification()
    assert resumen.loc[(6, 2026), "LEVE"] == 2
    assert resumen.loc[(6, 2026), "GRAVE"] == 1


def test_fines_calification_sin_datos(cache_dir):
    mf = MadridFines("vacio", 30)
    with pytest.raises(MadridError):
        mf.fines_calification()


def test_total_payment(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_pay", 30)
    mf.add(2026, 6)
    pago = mf.total_payment()
    # CSV_FAKE tiene 3 multas: 60, 200, 90, todas con DESCUENTO=SI
    # total_maximo = 60 + 200 + 90 = 350
    # total_minimo = 30 + 100 + 45 = 175 (todas 50% porque tienen descuento)
    assert pago.loc[(6, 2026), "total_maximo"] == 350.0
    assert pago.loc[(6, 2026), "total_minimo"] == 175.0


def test_total_payment_sin_datos(cache_dir):
    mf = MadridFines("vacio", 30)
    with pytest.raises(MadridError):
        mf.total_payment()


def test_clean_cache_borra_todo(cache_dir, mocker):
    _patch_requests(mocker)
    mf = MadridFines("test_clean_c", 30)
    mf.add(2026, 6)
    carpeta = mf.cacheurl._cache_dir
    assert any(carpeta.iterdir())
    mf.clean_cache()
    assert not any(carpeta.iterdir())

# ---- Tests adicionales para cubrir ramas de get_url ----

HTML_SIN_DETALLE = """
<html><body>
  <div data-resourceid="otro-dataset-999" data-key="2026-Junio">
    <a>Otro recurso que no es de multas</a>
  </div>
</body></html>
"""


def test_get_url_descarta_bloques_sin_multas_detalle(mocker):
    """Si el resourceid no contiene 'multas-circulacion-detalle', se salta."""
    mocker.patch(
        "madridFines.madridFines.requests.get",
        return_value=_mock_response(mocker, HTML_SIN_DETALLE),
    )
    with pytest.raises(MadridError):
        get_url(2026, 6)


def test_load_lanza_madrid_error_si_falla_parseo(cache_dir, mocker):
    """Si pd.read_csv falla, load() envuelve el error en MadridError."""
    _patch_requests(mocker)
    # Reemplazamos pd.read_csv para que falle
    mocker.patch(
        "madridFines.madridFines.pd.read_csv",
        side_effect=ValueError("CSV corrupto"),
    )
    mf = MadridFines("test_err", 30)
    with pytest.raises(MadridError):
        mf.add(2026, 6)


CSV_FAKE_MIXTO = (
    "CALIFICACION;LUGAR;MES;ANIO;HORA;IMP_BOL;DESCUENTO; PUNTOS;DENUNCIANTE;"
    "HECHO-BOL;VEL_LIMITE;VEL_CIRCULA ;COORDENADA-X;COORDENADA-Y\n"
    "LEVE   ;CL TEST 1 ;7;2026;10.30;60.0;SI ;0;SER   ;ESTACIONAR MAL;   ;   ;   ;   \n"
    "GRAVE  ;CL TEST 2 ;7;2026;14.45;200.0;NO ;0;POLICIA;ADELANTAR MAL;50;80;440000;4474000\n"
    "LEVE   ;CL TEST 3 ;7;2026;18.15;100.0;SI ;0;SER   ;ESTACIONAR MAL;   ;   ;   ;   \n"
)

HTML_FAKE_JULIO = """
<html><body>
  <div data-resourceid="210104-102-multas-circulacion-detalle" data-key="2026-Julio">
    <a>Detalle. Julio 2026</a>
  </div>
</body></html>
"""


def test_total_payment_con_descuento_mixto(cache_dir, mocker):
    """Verifica que solo las multas con DESCUENTO=SI se reducen al 50%."""
    html_resp = _mock_response(mocker, HTML_FAKE_JULIO)
    csv_resp = _mock_response(mocker, CSV_FAKE_MIXTO)

    def fake_get(url, *args, **kwargs):
        if url.endswith("/download"):
            return csv_resp
        return html_resp

    mocker.patch("madridFines.madridFines.requests.get", side_effect=fake_get)
    mocker.patch("madridFines.cache.requests.get", side_effect=fake_get)

    mf = MadridFines("test_pay_mix", 30)
    mf.add(2026, 7)
    pago = mf.total_payment()
    # 60 + 200 + 100 = 360 (todas pagan completo)
    # con descuento: 30 (sí) + 200 (no) + 50 (sí) = 280
    assert pago.loc[(7, 2026), "total_maximo"] == 360.0
    assert pago.loc[(7, 2026), "total_minimo"] == 280.0