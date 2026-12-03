"""
Fixtures compartidas para los tests del paquete madridFines.

conftest.py es un archivo especial de pytest: las fixtures que
define están disponibles automáticamente en cualquier test_*.py
del mismo directorio o subdirectorios.
"""

from pathlib import Path
import pytest

from madridFines.cache import Cache


DATA_DIR = Path(__file__).parent / "data"


@pytest.fixture
def cache_dir(monkeypatch, tmp_path):
    """
    Redirige Cache.CACHE_DIR a una carpeta temporal dentro de tests/data/
    específica para cada test, de modo que los tests NO escriban nunca
    en ~/.my_cache del usuario.

    monkeypatch deshace el cambio automáticamente al terminar el test.
    """
    # Aseguramos que la carpeta base tests/data existe
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Usamos tmp_path (carpeta única por test) dentro de tests/data
    monkeypatch.setattr(Cache, "CACHE_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def cache_instance(cache_dir):
    """Instancia de Cache limpia, apuntando al cache_dir temporal."""
    return Cache("test_app", obsolescence=7)