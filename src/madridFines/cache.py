"""
Módulo cache: gestión de almacenamiento local de ficheros descargados.

Contiene dos clases:
    - Cache: almacena ficheros genéricos en disco bajo un directorio asociado a una aplicación.
    - CacheURL: especialización de Cache para trabajar con URLs, almacenando el resultado de peticiones HTTP.

Define la excepción CacheError para los errores propios del módulo.
"""

from pathlib import Path
import time
import hashlib
import requests


class CacheError(Exception):
    """Excepcion base para errores del módulo cache."""
    pass

class Cache:
    """
    Gestiona el almacenamiento de ficheros en una carpeta.
    Cada aplicación que usa esta caché tendrá su propia subcarpeta dentro de :attr: 'CACHE_DIR',
    identificada por app_name.

    """

    CACHE_DIR = Path.home() / ".my_cache"

    def __init__(self, app_name:str, obsolescence:int = 7 ):
        """
        Inicializa la caché para una aplicación
        :param app_name: nombre de la aplicación (dentro de CACHE_DIR)
        :param obsolescence: días que los datos son válidos
        """
        self._app_name = app_name
        self._cache_dir = Cache.CACHE_DIR / app_name
        self._obsolescence = obsolescence

        # Creamos la carpeta si no existe.
        self._cache_dir.mkdir(parents=True, exist_ok=True)

    # ---- Propiedades de solo lectura ----
    @property
    def app_name(self) -> str:
        return self._app_name

    @property
    def cache_dir(self) -> str:
        return str(self._cache_dir)

    @property
    def obsolescence(self) -> int:
        return self._obsolescence


    # ---- Métodos públicos ----
    def set(self, name: str, data: str) -> None:
        """
        Guarda data en un fichero con nombre
        :param name: nombre del fichero dentro de la caché.
        :param data: contenido a escribir.
        :raises CacheError: si ocurre un error.
        """
        ruta = self._cache_dir / name
        try:
            with open(ruta, "w", encoding="utf-8") as fichero:
                fichero.write(data)
        except OSError as e:
            raise CacheError(f"No se pudo escribir en caché: {e}") from e

    def exists(self, name: str) -> bool:
        """Devuelve true si existe un  fichero con ese nomnbre en la caché."""
        return(self._cache_dir / name).is_file()

    def load(self, name: str) -> str:
        """
        Lee el contenido del fichero en la caché.

        :raise CacheError: si el fichero no existe
        """
        ruta = self._cache_dir / name
        if not ruta.is_file():
            raise CacheError(f"No existe el fichero '{name}' en la caché")
        try:
            with open(ruta, "r", encoding="utf-8") as fichero:
                return fichero.read()
        except OSError as e:
            raise CacheError(f"No se pudo leer la caché: {e}") from e

    def how_old(self, name: str) -> float:
        """
        Devuelve la edad en milisegundos del fichero name

        :raises
        """
        ruta = self._cache_dir / name
        if not ruta.is_file():
            raise CacheError(f"No existe el fichero '{name}' en la caché ")
        # time.time() devuelve, st_mtime también.
        edad_segundos = time.time() - ruta.stat().st_mtime
        return edad_segundos * 1000 # para que sean milisegundos.

    def delete(self, name: str) -> None:
        """Borra el fichero name de la caché. Si no existe, no hace nada."""
        ruta = self._cache_dir / name
        if ruta.is_file():
            ruta.unlink()

    def clear(self) -> None:
        """Borra todos los ficheros de la caché."""
        for fichero in self._cache_dir.iterdir():
            if fichero.is_file():
                fichero.unlink()

class CacheURL(Cache):
        """
        Especialización de Caché para URLs.

        Los nombres de fichero se calculan como el hash de la URL opcionalmente junto con los parámetros de la petición para evitar
        problemas con caracteres especiales en la URLs
        """

        @staticmethod
        def _hash_url(url: str, **kwargs) -> str:
            """
            Calcula el hash de una URL y sus parametros opcionales
            :param kwargs: permite distinguir en caché peticiones a la misma URL con distintos parametros
            """
            clave = url
            if kwargs:
                # Ordenamos los kwargs para que el hash sea determinista
                partes = sorted(f"{k}={v}" for k, v in kwargs.items())
                clave = url + "?" + "&".join(partes)
            return hashlib.md5(clave.encode("utf-8")).hexdigest()

        def get(self, url: str, **kwargs) -> str:
            """
            Devuelve el contenido de url, descargandolo si no esta en caché

            :param url: URL a consultar
            :param kwargs: parámetros opcionales de la petición
            :return: el contenido de la respuesta como texto.
            :raises CacheError: si la descarga falla
            """
            if self.exists(url, **kwargs):
                return self.load(url, **kwargs)

            try:
                response = requests.get(url, **kwargs)
                response.raise_for_status()
            except requests.RequestException as e:
                raise CacheError(f"Error al descargar {url}: {e} ") from e

            contenido = response.text
            # Guardamos usando el método heredado de Cache (set), pero
            # calculando el nombre como hash para que exists/load lo encuentren.
            nombre = self._hash_url(url, **kwargs)
            super().set(nombre, contenido)
            return contenido

        # ---- Redefinimos los métodos para que reciban URL en lugar de nombre ----

        def exists(self, url: str, **kwargs) -> bool:
            """Comprueba si ya se descargó esta URL."""
            return super().exists(self._hash_url(url, **kwargs))

        def load(self, url: str, **kwargs) -> str:
            """Recupera el contenido cacheado de esta URL."""
            return super().load(self._hash_url(url, **kwargs))

        def how_old(self, url: str, **kwargs) -> float:
            """Edad en milisegundos del contenido cacheado de esta URL."""
            return super().how_old(self._hash_url(url, **kwargs))

        def delete(self, url: str, **kwargs) -> None:
            """Borra el contenido cacheado de esta URL."""
            super().delete(self._hash_url(url, **kwargs))

        # NOTA: no defino clear() porque hace exactamente lo mismo que en la clase padre (borrar TODOS los ficheros de la subcarpeta).
        # Se hereda automáticamente. Aquí se aplica la herencia.

        #OTRAS NOTAS: CACHE_DIR como atributo de clase. Se pone directamente en el cuerpo de la clase, fuera del __init__ a como se indico.
        #hash_url como @staticmethod no necesita self, solo los argumentos. Y lo marcamos como “privado” con _ porque es un helper interno.