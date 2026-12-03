"""Prueba que las librerías de mapas cargan y calcula cuánto ocupa el entorno .venv.

Uso (desde la carpeta mapas-zuniga, con el entorno activado):
    python scripts/probar_librerias.py
"""
import importlib
import os
import sys
from pathlib import Path

LIBRERIAS = ["geopandas", "folium", "rasterio", "rasterstats", "mapclassify", "matplotlib"]

print(f"Python {sys.version.split()[0]} en {sys.prefix}\n")

errores = 0
for nombre in LIBRERIAS:
    try:
        modulo = importlib.import_module(nombre)
        version = getattr(modulo, "__version__", "sin versión")
        print(f"  OK     {nombre:<12} {version}")
    except Exception as e:  # noqa: BLE001
        errores += 1
        print(f"  ERROR  {nombre:<12} {type(e).__name__}: {e}")

# Tamaño del entorno virtual
venv = Path(__file__).resolve().parent.parent / ".venv"
if venv.exists():
    total = sum(f.stat().st_size for f in venv.rglob("*") if f.is_file())
    print(f"\nEl entorno .venv ocupa {total / 1024**2:,.0f} MB ({total / 1024**3:.2f} GB).")
else:
    print("\nNo encontré la carpeta .venv junto a scripts/.")

print("\nTodo cargó correctamente." if errores == 0 else f"\n{errores} librería(s) con error.")
