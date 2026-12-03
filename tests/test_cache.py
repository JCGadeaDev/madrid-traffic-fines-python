"""Tests de la clase Cache y la excepción CacheError."""

import pytest

from madridFines.cache import Cache, CacheError


# ---- Construcción y propiedades ----

def test_cache_crea_directorio(cache_dir):
    """Al instanciar Cache se crea la subcarpeta de la app."""
    c = Cache("miapp", 7)
    assert (cache_dir / "miapp").is_dir()


def test_propiedades_solo_lectura(cache_instance):
    """app_name, cache_dir y obsolescence son solo lectura."""
    assert cache_instance.app_name == "test_app"
    assert cache_instance.obsolescence == 7
    assert isinstance(cache_instance.cache_dir, str)


def test_propiedades_no_se_pueden_modificar(cache_instance):
    """Intentar escribir las properties lanza AttributeError."""
    with pytest.raises(AttributeError):
        cache_instance.app_name = "otro"
    with pytest.raises(AttributeError):
        cache_instance.obsolescence = 99


# ---- set / exists / load ----

def test_set_y_load(cache_instance):
    cache_instance.set("hola.txt", "mundo")
    assert cache_instance.load("hola.txt") == "mundo"


def test_exists_devuelve_false_si_no_existe(cache_instance):
    assert cache_instance.exists("inexistente.txt") is False


def test_exists_devuelve_true_despues_de_set(cache_instance):
    cache_instance.set("hola.txt", "mundo")
    assert cache_instance.exists("hola.txt") is True


def test_load_lanza_cache_error_si_no_existe(cache_instance):
    with pytest.raises(CacheError):
        cache_instance.load("no-existe.txt")


# ---- how_old ----

def test_how_old_devuelve_milisegundos(cache_instance):
    cache_instance.set("fichero.txt", "datos")
    edad = cache_instance.how_old("fichero.txt")
    assert edad >= 0
    assert edad < 10_000  # recién creado, menos de 10 segundos


def test_how_old_lanza_error_si_no_existe(cache_instance):
    with pytest.raises(CacheError):
        cache_instance.how_old("no-existe.txt")


# ---- delete / clear ----

def test_delete_borra_el_fichero(cache_instance):
    cache_instance.set("borrame.txt", "x")
    assert cache_instance.exists("borrame.txt")
    cache_instance.delete("borrame.txt")
    assert not cache_instance.exists("borrame.txt")


def test_delete_silencioso_si_no_existe(cache_instance):
    # No debe lanzar ninguna excepción
    cache_instance.delete("no-existe.txt")


def test_clear_borra_todo(cache_instance):
    cache_instance.set("a.txt", "1")
    cache_instance.set("b.txt", "2")
    cache_instance.set("c.txt", "3")
    cache_instance.clear()
    assert not cache_instance.exists("a.txt")
    assert not cache_instance.exists("b.txt")
    assert not cache_instance.exists("c.txt")


# ---- CacheError personalizado ----

def test_cache_error_hereda_de_exception():
    assert issubclass(CacheError, Exception)


# ---- Tests de robustez para OSError ----

def test_set_lanza_cache_error_si_falla_escritura(cache_instance, mocker):
    """Si open() falla con OSError, set() lanza CacheError."""
    mocker.patch("builtins.open", side_effect=OSError("disco lleno"))
    with pytest.raises(CacheError):
        cache_instance.set("fichero.txt", "data")


def test_load_lanza_cache_error_si_falla_lectura(cache_instance, mocker):
    """Si open() falla con OSError al leer, load() lanza CacheError."""
    # Primero creamos el fichero normalmente
    cache_instance.set("fichero.txt", "contenido")
    # Luego mockeamos open para que falle solo al leer
    mocker.patch("builtins.open", side_effect=OSError("error de lectura"))
    with pytest.raises(CacheError):
        cache_instance.load("fichero.txt")