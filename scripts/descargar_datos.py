"""Descarga los datos del proyecto a la carpeta datos/ y descomprime los .zip.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/descargar_datos.py

Si un archivo ya existe en datos/, no se vuelve a descargar.
"""
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlparse

URLS = [
    "https://www.datosabiertos.gob.pe/sites/default/files/Compromisos%20Abiertos%20en%20Espacios%20de%20Dialogo_Jun2026.csv",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_1.json.zip",
    "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_PER_3.json.zip",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2000/PER/per_ppp_2000_1km_Aggregated.tif",
    "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/PER/per_ppp_2020_1km_Aggregated.tif",
]

DATOS = Path(__file__).resolve().parent.parent / "datos"
DATOS.mkdir(exist_ok=True)


def tamano(n_bytes: int) -> str:
    if n_bytes >= 1024**2:
        return f"{n_bytes / 1024**2:,.1f} MB"
    return f"{n_bytes / 1024:,.0f} KB"


def descargar(url: str) -> Path:
    nombre = unquote(Path(urlparse(url).path).name)
    destino = DATOS / nombre
    if destino.exists() and destino.stat().st_size > 0:
        print(f"  Ya existe, no se descarga: {nombre}")
        return destino
    temporal = destino.with_suffix(destino.suffix + ".part")
    peticion = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (mapas-zuniga)"})
    with urllib.request.urlopen(peticion, timeout=120) as respuesta, open(temporal, "wb") as f:
        while bloque := respuesta.read(1024 * 1024):
            f.write(bloque)
    temporal.replace(destino)
    return destino


def main() -> int:
    resumen, fallidos = [], []
    for i, url in enumerate(URLS, start=1):
        nombre = unquote(Path(urlparse(url).path).name)
        print(f"[{i}/{len(URLS)}] {nombre}")
        try:
            archivo = descargar(url)
            resumen.append((archivo.name, archivo.stat().st_size))
            if archivo.suffix == ".zip":
                with zipfile.ZipFile(archivo) as z:
                    z.extractall(DATOS)
                    for miembro in z.namelist():
                        extraido = DATOS / miembro
                        if extraido.is_file():
                            resumen.append((f"  └ {miembro} (descomprimido)", extraido.stat().st_size))
        except urllib.error.HTTPError as e:
            fallidos.append((nombre, f"el servidor respondió con el error HTTP {e.code} ({e.reason})"))
        except urllib.error.URLError as e:
            fallidos.append((nombre, f"no se pudo conectar con el servidor ({e.reason})"))
        except zipfile.BadZipFile:
            fallidos.append((nombre, "se descargó, pero el .zip está dañado o no es un .zip"))
        except Exception as e:  # noqa: BLE001
            fallidos.append((nombre, f"{type(e).__name__}: {e}"))

    print("\nArchivos en datos/:")
    for nombre, n in resumen:
        print(f"  {nombre:<70} {tamano(n):>10}")
    if fallidos:
        print("\nNo se pudieron descargar:")
        for nombre, motivo in fallidos:
            print(f"  {nombre}: {motivo}")
        return 1
    print("\nTodos los archivos se descargaron correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
