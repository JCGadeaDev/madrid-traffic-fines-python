"""
Módulo madridFines: descarga, limpieza y análisis de multas de circulación del Ayuntamiento de Madrid.

Expone:
    - Constante RAIZ con la URL base del portal.
    - Función get_url(year, month) que localiza por scraping la URL del CSV de detalle para un mes/año dado.
    - Clase MadridFines, que encapsula el ciclo completo: descarga con caché, limpieza y análisis.
    - Excepción MadridError para los errores propios del módulo.
"""

from io import StringIO
import re

import pandas as pd
import matplotlib.pyplot as plt
import requests
from bs4 import BeautifulSoup

from madridFines.cache import CacheURL

RAIZ = "https://datos.madrid.es/"
PAGINA_MULTAS = (
    "https://datos.madrid.es/dataset/210104-0-multas-circulacion-detalle/downloads"
    "?vgnextoid=7b1ab8349b240210VgnVCM1000000b205a0aRCRD"
    "&vgnextchannel=374512b9ace9f310VgnVCM100000171f5a0aRCRD"
    "&vgnextfmt=default"
)

MESES = {
    1: "enero", 2: "febrero", 3: "marzo", 4: "abril",
    5: "mayo", 6: "junio", 7: "julio", 8: "agosto",
    9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre",
}

class MadridError(Exception):
    """Excepción base para errores del módulo madridFines."""
    pass

def get_url(year: int, month: int) -> str:
    """
    Localiza la URL del CSV de detalle de multas para un mes y año dados.

    Busca en el portal los bloques con ``data-resourceid`` que contengan
    ``"multas-circulacion-detalle"`` y cuyo ``data-key`` coincida con
    ``"{year}-{Mes capitalizado}"``. Entre los posibles bloques del mes,
    elige el que empieza por ``"Detalle."`` (y no el de "Agrupadas-excluidas").

    :param year: año (ej. 2024).
    :param month: mes (1-12).
    :return: URL completa del fichero CSV de detalle.
    :raises MadridError: si el mes es inválido, falla la petición o no se encuentra.
    """
    if month not in MESES:
        raise MadridError(f"Mes inválido: {month}. Debe ser entre 1 y 12.")

    try:
        respuesta = requests.get(PAGINA_MULTAS)
        respuesta.raise_for_status()
    except requests.RequestException as e:
        raise MadridError(f"No se pudo acceder al portal: {e}") from e

    soup = BeautifulSoup(respuesta.text, "html.parser")

    nombre_mes = MESES[month].capitalize()
    clave_buscada = f"{year}-{nombre_mes}"

    for bloque in soup.find_all(attrs={"data-resourceid": True}):
        resource_id = bloque.get("data-resourceid", "")
        if "multas-circulacion-detalle" not in resource_id:
            continue
        if bloque.get("data-key") != clave_buscada:
            continue

        # Dentro del bloque hay un texto tipo "Detalle. Junio 2026"
        # o "Agrupadas-excluidas. Junio 2026". Solo queremos el primero.
        texto = bloque.get_text(" ", strip=True)
        texto_lower = texto.lower()
        if "detalle" not in texto_lower or "agrupadas" in texto_lower:
            continue

        return (
            RAIZ.rstrip("/")
            + f"/dataset/210104-0-multas-circulacion-detalle/resource/{resource_id}/download"
        )

    raise MadridError(
        f"No se encontró CSV de detalle para {nombre_mes} de {year}."
    )

class MadridFines:
    """
    Gestiona el ciclo completo de análisis de multas: descarga con caché, limpieza y análisis.
    """

    def __init__(self, app_name: str, obsolescence: int = 30):
        """
        :param app_name: nombre de la aplicación para la caché.
        :param obsolescence: días de validez de los ficheros en caché.
        """
        self._cacheurl = CacheURL(app_name, obsolescence)
        self._data = pd.DataFrame()
        self._loaded: list[tuple[int, int]] = []

    # ---- Propiedades de solo lectura ----

    @property
    def cacheurl(self) -> CacheURL:
        return self._cacheurl

    @property
    def data(self) -> pd.DataFrame:
        return self._data

    @property
    def loaded(self) -> list[tuple[int, int]]:
        # Devolvemos copia para evitar modificaciones externas
        return list(self._loaded)

    # ---- Métodos estáticos (helpers) ----

    @staticmethod
    def load(year: int, month: int, cacheurl: CacheURL) -> pd.DataFrame:
        """
        Descarga (o recupera de caché) el CSV de multas de ``year``/``month``.

        :param year: año.
        :param month: mes (1-12).
        :param cacheurl: instancia de CacheURL para gestionar la descarga.
        :return: DataFrame con los datos crudos del CSV.
        :raises MadridError: si no se puede localizar o leer el fichero.
        """
        try:
            url = get_url(year, month)
            contenido = cacheurl.get(url)
            return pd.read_csv(StringIO(contenido), sep=";", encoding="latin1")
        except MadridError:
            raise
        except Exception as e:
            raise MadridError(
                f"Error cargando multas de {month}/{year}: {e}"
            ) from e

    @staticmethod
    def clean(df: pd.DataFrame) -> pd.DataFrame:
        """
        Aplica la limpieza de Etapa 1 al DataFrame.

        - Normaliza nombres de columnas (quita espacios).
        - Unifica COORDENADA_X/Y con COORDENADA-X/Y.
        - Limpia espacios en columnas de texto.
        - Convierte VEL_LIMITE, VEL_CIRCULA, COORDENADA-X/Y a numérico.
        - Crea columna 'fecha' tipo datetime y la pone como índice.
        """
        df = df.copy()

        # 1. Limpiar nombres de columnas: quitar espacios Y bytes nulos
        df = df.rename(columns=lambda c: c.strip().strip("\x00").strip())
        # Algunos meses usan _ en lugar de - para coordenadas
        df = df.rename(
            columns={"COORDENADA_X": "COORDENADA-X", "COORDENADA_Y": "COORDENADA-Y"},
        )

        # 2. Limpiar espacios en columnas de texto
        for col in ["CALIFICACION", "LUGAR", "DESCUENTO", "DENUNCIANTE", "HECHO-BOL"]:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip()

        # 3. Convertir columnas numéricas
        for col in ["VEL_LIMITE", "VEL_CIRCULA", "COORDENADA-X", "COORDENADA-Y"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        # 4. Columna fecha a partir de ANIO, MES, HORA (día = 1)
        if {"ANIO", "MES", "HORA"}.issubset(df.columns):
            hhmm = (df["HORA"] * 100).round().astype(int)
            df["fecha"] = pd.to_datetime({
                "year": df["ANIO"],
                "month": df["MES"],
                "day": 1,
                "hour": hhmm // 100,
                "minute": hhmm % 100,
            })
            df.index = df["fecha"]
            df = df.drop(columns=["fecha"])

        return df

    # ---- Métodos públicos ----

    def clean_cache(self) -> None:
        """Borra todos los ficheros de la caché."""
        self._cacheurl.clear()

    def add(self, year: int, month: int | None = None) -> None:
        """
        Añade al dataset los datos de ``year``/``month``.

        Si ``month`` es None, carga los 12 meses del año.
        Evita duplicar meses ya cargados.
        """
        if month is None:
            for m in range(1, 13):
                try:
                    self.add(year, m)
                except MadridError:
                    # Algún mes puede no estar publicado aún: lo saltamos
                    continue
            return

        if (month, year) in self._loaded:
            return

        df_crudo = MadridFines.load(year, month, self._cacheurl)
        df_limpio = MadridFines.clean(df_crudo)

        self._data = pd.concat([self._data, df_limpio])
        self._loaded.append((month, year))

    def fines_hour(self, fig_name: str) -> None:
        """
        Dibuja la evolución horaria del número de multas y guarda la figura.

        Si hay varios meses cargados, pinta una línea por cada mes.
        """
        if self._data.empty:
            raise MadridError("No hay datos cargados para graficar.")

        fig, ax = plt.subplots(figsize=(10, 5))

        for month, year in self._loaded:
            subset = self._data[
                (self._data["MES"] == month) & (self._data["ANIO"] == year)
            ]
            # HORA es float (10.42 = 10:42), redondeamos a entero para la hora
            horas = subset["HORA"].astype(int)
            conteo = horas.value_counts().sort_index()
            ax.plot(conteo.index, conteo.values, marker="o", label=f"{year}-{month}")

        ax.set_title("Sanciones por hora")
        ax.set_xlabel("Hora")
        ax.set_ylabel("Número de sanciones")
        ax.legend()
        plt.tight_layout()
        plt.savefig(fig_name)
        plt.close(fig)

    def fines_calification(self) -> pd.DataFrame:
        """
        Distribución de multas por (MES, ANIO) × CALIFICACION.

        :return: DataFrame con multiíndice (MES, ANIO) y columnas por calificación.
        """
        if self._data.empty:
            raise MadridError("No hay datos cargados para analizar.")

        resumen = (
            self._data.groupby(["MES", "ANIO", "CALIFICACION"])
            .size()
            .unstack(fill_value=0)
        )
        return resumen

    def total_payment(self) -> pd.DataFrame:
        """
        Resumen de importe recaudado por mes y año.

        - ``total_maximo``: todas las multas se pagan al importe completo.
        - ``total_minimo``: las multas con ``DESCUENTO == 'SI'`` se pagan
          al 50 %; las de ``DESCUENTO == 'NO'`` se pagan completas.
        """
        if self._data.empty:
            raise MadridError("No hay datos cargados para analizar.")

        df = self._data.copy()
        # Vectorizado: multiplicamos por 0.5 solo las que tienen descuento
        factor = df["DESCUENTO"].eq("SI").map({True: 0.5, False: 1.0})
        df["IMP_MIN"] = df["IMP_BOL"] * factor

        resumen = df.groupby(["MES", "ANIO"]).agg(
            total_maximo=("IMP_BOL", "sum"),
            total_minimo=("IMP_MIN", "sum"),
        )
        return resumen


