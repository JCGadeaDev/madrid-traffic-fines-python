"""Tests de la clase CacheURL (incluyendo mocking de HTTP)."""

import hashlib
import pytest
import requests

from madridFines.cache import CacheURL, CacheError


@pytest.fixture
def cacheurl(cache_dir):
    """Instancia limpia de CacheURL."""
    return CacheURL("test_urls", obsolescence=7)


# ---- Hash y nombres de fichero ----

def test_hash_url_es_md5(cacheurl):
    url = "https://ejemplo.com/data"
    esperado = hashlib.md5(url.encode("utf-8")).hexdigest()
    assert CacheURL._hash_url(url) == esperado


def test_hash_url_cambia_con_kwargs(cacheurl):
    url = "https://ejemplo.com/data"
    h1 = CacheURL._hash_url(url)
    h2 = CacheURL._hash_url(url, params="x")
    assert h1 != h2


# ---- get: descarga y caché ----

def test_get_descarga_y_cachea(cacheurl, mocker):
    """get() hace la petición HTTP solo la primera vez."""
    fake_response = mocker.Mock()
    fake_response.text = "contenido descargado"
    fake_response.raise_for_status = mocker.Mock()

    mock_get = mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    # Primera llamada: descarga
    resultado1 = cacheurl.get("https://ejemplo.com/data")
    assert resultado1 == "contenido descargado"
    assert mock_get.call_count == 1

    # Segunda llamada: debería usar la caché, NO descargar
    resultado2 = cacheurl.get("https://ejemplo.com/data")
    assert resultado2 == "contenido descargado"
    assert mock_get.call_count == 1  # sigue en 1, no se volvió a llamar


def test_get_lanza_cache_error_si_falla_descarga(cacheurl, mocker):
    mocker.patch(
        "madridFines.cache.requests.get",
        side_effect=requests.RequestException("sin red"),
    )
    with pytest.raises(CacheError):
        cacheurl.get("https://ejemplo.com/data")


# ---- Métodos redefinidos: exists, load, how_old, delete ----

def test_exists_por_url(cacheurl, mocker):
    fake_response = mocker.Mock(text="x", raise_for_status=mocker.Mock())
    mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    url = "https://ejemplo.com/a"
    assert cacheurl.exists(url) is False
    cacheurl.get(url)
    assert cacheurl.exists(url) is True


def test_load_por_url(cacheurl, mocker):
    fake_response = mocker.Mock(text="hola", raise_for_status=mocker.Mock())
    mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    url = "https://ejemplo.com/a"
    cacheurl.get(url)
    assert cacheurl.load(url) == "hola"


def test_how_old_por_url(cacheurl, mocker):
    fake_response = mocker.Mock(text="x", raise_for_status=mocker.Mock())
    mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    url = "https://ejemplo.com/a"
    cacheurl.get(url)
    edad = cacheurl.how_old(url)
    assert edad >= 0


def test_delete_por_url(cacheurl, mocker):
    fake_response = mocker.Mock(text="x", raise_for_status=mocker.Mock())
    mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    url = "https://ejemplo.com/a"
    cacheurl.get(url)
    assert cacheurl.exists(url)
    cacheurl.delete(url)
    assert not cacheurl.exists(url)


# ---- clear: heredado del padre ----

def test_clear_heredado(cacheurl, mocker):
    """CacheURL.clear() usa el método del padre Cache.clear()."""
    fake_response = mocker.Mock(text="x", raise_for_status=mocker.Mock())
    mocker.patch("madridFines.cache.requests.get", return_value=fake_response)

    cacheurl.get("https://ejemplo.com/a")
    cacheurl.get("https://ejemplo.com/b")
    cacheurl.clear()
    assert not cacheurl.exists("https://ejemplo.com/a")
    assert not cacheurl.exists("https://ejemplo.com/b")